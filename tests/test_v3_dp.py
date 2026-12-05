"""v3 DP baselines: observation contains no privileged state, actions are
executed through Arm.servo (never by writing qpos), normalisation is
invertible."""
import inspect,re
import numpy as np
import pytest

from dualcut.v3.dp import common,dataset

def test_obs_keys_not_privileged():
    for k in common.OBS_KEYS:
        assert not any(p in k for p in common.PRIVILEGED),k
    assert common.OBS_DIM==7+7+4+4+3+3+4+4 and common.ACT_DIM==9

def test_normalizer_invertible():
    rng=np.random.default_rng(0);x=rng.normal(size=(500,9))*[1,10,.01,3,1,1,1,1,0]+[0,5,.3,0,0,0,0,0,1]
    n=dataset.Normalizer.fit(x);y=n.norm(x)
    assert y.min()>=-1-1e-5 and y.max()<=1+1e-5
    np.testing.assert_allclose(n.unnorm(y),x,atol=1e-5*np.maximum(1,np.abs(x)).max())
    m=dataset.Normalizer.load(n.dump());np.testing.assert_allclose(m.unnorm(m.norm(x)),x,atol=1e-4)

@pytest.mark.integration
def test_obs_independent_of_tissue_state():
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    with Simulation(Config.load(seed=3)) as sim:
        probe=common.PoseProbe(sim);a=common.proprio(sim,probe)
        assert not any(p in k for k in a for p in common.PRIVILEGED)
        # perturb only simulator-internal tissue state: observation must not change
        sim.tissue.damage[:]=.7;j=sim.model.jnt_qposadr[sim.model.joint('node_0_0').id];sim.data.qpos[j:j+3]+=.01
        b=common.proprio(sim,probe)
        for k in a:np.testing.assert_array_equal(a[k],b[k])
        v=common.obs_vector(b,b['cmd_left'],b['cmd_right']);assert v.shape==(common.OBS_DIM,)

def test_rollout_has_no_qpos_writes():
    from dualcut.v3.dp import rollout
    src=inspect.getsource(rollout)
    assert not re.search(r'qpos\s*\[[^\]]*\]\s*=',src) and 'qpos[:]' not in src
    assert '.servo(' in src and 'ex.tick(' in src

@pytest.mark.integration
def test_rollout_executes_via_servo(tmp_path,monkeypatch):
    torch=pytest.importorskip('torch')
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    from dualcut.control import Arm
    from dualcut.v3.dp.model import DPPolicy
    from dualcut.v3.dp import rollout
    pol=DPPolicy(common.OBS_DIM,common.ACT_DIM,2,16,use_image=False,down_dims=(16,32,64))
    lo=np.full(common.OBS_DIM,-1.);hi=np.full(common.OBS_DIM,1.)
    meta={'obs_horizon':2,'pred_horizon':16,'action_horizon':8,'obs_dim':common.OBS_DIM,'act_dim':common.ACT_DIM,
          'obs_norm':{'lo':lo.tolist(),'hi':hi.tolist()},'act_norm':{'lo':[-1.]*9,'hi':[1.]*9},'image':None,'down_dims':[16,32,64]}
    torch.save({'model':pol.state_dict(),'meta':meta},tmp_path/'p.pt')
    calls=[];orig=Arm.servo
    def spy(self,pos,rotation=None):
        calls.append(self.prefix);return orig(self,pos,rotation)
    monkeypatch.setattr(Arm,'servo',spy)
    with Simulation(Config.load(seed=3)) as sim:
        r=rollout.DPRunner(sim,str(tmp_path/'p.pt'),dev='cpu')
        cmd=np.r_[r.probe.commanded(sim.left),r.probe.commanded(sim.right)]
        # hold-still policy (current command, end flag 0): only servo moves the arms
        monkeypatch.setattr(r,'infer',lambda:np.tile(np.r_[cmd,0.],(16,1)))
        q0=sim.data.qpos[np.r_[sim.left.qidx,sim.right.qidx]].copy()
        out=r.run(max_time=.3)
        assert out['watchdog'] is None and out['policy_steps']==2
        assert calls.count('right_')==20 and calls.count('left_')==20
        assert np.abs(sim.data.qpos[np.r_[sim.left.qidx,sim.right.qidx]]-q0).max()<.01
