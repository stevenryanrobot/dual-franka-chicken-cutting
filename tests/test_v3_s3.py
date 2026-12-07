"""v3 S3 parameterised skill interface: align(cut_position) + several cuts.

No real API calls (the GPT transport is a scripted stand-in, never used for
results). The default-path test runs the real simulation for the first three
skills of the preview scene and compares the timeseries rows byte-for-byte
with the committed preview reference.
"""
import csv,io,json,os
from types import SimpleNamespace as NS
import numpy as np
import pytest
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut import skills
from dualcut.skills import SkillExecutor,meat_axis_geometry,line_at_fraction
from dualcut.vision import Observation
from dualcut.agent import validate_choice,RulePlanner
from dualcut.v3 import agentic
from dualcut.v3.agentic import GPTPlannerV3,TOOL
from dualcut.v3.scenarios import S3_INSTRUCTIONS,s3_overrides,train_overrides
from dualcut.v3.evaluator import TASKS

TABLE=.12

def slab(lo=-.08,hi=.10,width=.06,thick_left=.03,thick_right=.008,gap=None,step=.001):
    """Synthetic top-surface points of a wedge-shaped meat along world y
    (thick at -y), optional empty gap (y0,y1)."""
    ys=np.arange(lo,hi+1e-9,step);xs=np.arange(-width/2,width/2+1e-9,step);P=[]
    for y in ys:
        if gap and gap[0]<y<gap[1]:continue
        z=TABLE+thick_left+(thick_right-thick_left)*(y-lo)/(hi-lo)
        for x in xs:P.append([.45+x,y,z])
    return np.array(P)

def obs_for(pts):
    c=pts[:,:2].mean(0)
    return Observation([float(c[0]),float(c[1])],float(np.percentile(pts[:,2],90)),[1.,0.,0.],1.,'rgbd',0.,.040,None)

# ---------------------------------------------------------------- mapping
def test_cut_position_maps_along_observed_long_axis_from_left_end():
    pts=slab();o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)
    assert g['summary']['long_axis_length_m']==pytest.approx(.18,abs=.0015)
    assert g['summary']['long_axis_left_end_xy_m'][1]==pytest.approx(-.08,abs=.0015)
    assert g['summary']['left_end_thickness_m']>g['summary']['right_end_thickness_m']
    for f in (0.,1/3,.5,2/3,.8,1.):
        if f in (0.,1.):continue
        L,info=line_at_fraction(g,f,.040,TABLE)
        assert L.center[1]==pytest.approx(-.08+f*.18,abs=.0015)
        assert L.center[0]==pytest.approx(.45,abs=.002)          # chord-centred across the meat
        assert L.direction==o.direction                          # same observed frame
        assert info['cut_position']==f

def test_support_side_left_unless_left_part_too_short():
    pts=slab();o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)
    L,info=line_at_fraction(g,.8,.040,TABLE)                     # tip trim: big piece on the left
    assert info['support_side']=='left' and L.support_offset==pytest.approx(.040)
    L,info=line_at_fraction(g,1/3,.040,TABLE)                    # 60 mm on the left: pad stays on the left-arm side
    assert info['support_side']=='left' and info['piece_volume_right']>info['piece_volume_left']
    assert L.support_offset==pytest.approx(.030,abs=1e-3)                  # 60 mm piece: pad on its middle (60/2 = 30 mm)
    L,info=line_at_fraction(g,.6,.040,TABLE)                     # 108 mm piece: default 40 mm
    assert info['support_side']=='left' and L.support_offset==pytest.approx(.040)
    L,info=line_at_fraction(g,.5,.040,TABLE);assert L.support_offset==pytest.approx(.040)   # long piece: default distance
    L,info=line_at_fraction(g,.15,.040,TABLE)                    # 27 mm left end: too short, pad on the right
    assert info['support_side']=='right' and L.support_offset==pytest.approx(-.040)

def test_visible_gap_limits_the_piece_being_cut():
    # first cut already made at ~1/3 (gap); second cut at 2/3 crosses only the right piece
    pts=slab(gap=(-.022,-.016));o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)
    gaps=g['summary']['visible_gaps'];assert len(gaps)==1
    w=gaps[0]['width_m'];assert .004<w<.008
    Lm=g['summary']['meat_length_m'];assert Lm==pytest.approx(.18-w,abs=.0015)
    assert gaps[0]['at_frac']==pytest.approx((-.022+.08)/Lm,abs=.01)          # fractions along the meat, gap excluded
    L,_=line_at_fraction(g,.75,.040,TABLE)                        # right of the gap: shifted by the gap width
    assert L.center[1]==pytest.approx(-.08+.75*Lm+w,abs=.002)
    L,info=line_at_fraction(g,2/3,.040,TABLE)
    # left part of the crossed piece = gap..line (~0.06 m of thick meat), right = line..end (~0.06 m thin) -> left
    assert info['support_side']=='left'

def test_line_not_visible_is_observation_uncertain():
    pts=slab();keep=~((pts[:,1]>0)&(pts[:,1]<.04))|((np.round(pts[:,1]*1000)%2==0)&(np.abs(pts[:,0]-.45)<1e-6))
    pts=pts[keep];o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)       # sparse (not empty) region: no gap
    assert g['summary']['visible_gaps']==[]
    with pytest.raises(skills.ObservationError):line_at_fraction(g,(.02+.08)/.18,.040,TABLE)

# ---------------------------------------------------------------- executor state machine (no physics)
def fake_executor(monkeypatch,state):
    from dualcut.config import Config
    cfg=Config.load(**train_overrides(40100))
    sim=NS(cfg=cfg,data=NS(time=1.),contact_force=lambda arm,noise=True:np.zeros(3),left=None,right=None,cut_enabled=False)
    ex=SkillExecutor.__new__(SkillExecutor)
    SkillExecutor.__init__(ex,sim,'rgbd','force')
    pts=slab();o=obs_for(pts)
    monkeypatch.setattr(skills,'observe',lambda s,m:o)
    monkeypatch.setattr(skills,'observe_meat_points',lambda s:pts)
    ex.state=state;ex.verified=state=='VERIFIED';return ex

def test_verified_allows_observe_to_start_next_cut(monkeypatch):
    ex=fake_executor(monkeypatch,'VERIFIED')
    assert 'observe' in ex.allowed() and 'release' in ex.allowed()
    ex.cut_position=1/3
    r=ex.execute('observe')
    assert r.status=='OK' and ex.state=='OBSERVED'
    assert ex.cut_index==1 and ex.verified is False and ex.executed_line is None and ex.cut_position is None
    assert ex.cuts_log==[{'cut_number':1,'cut_position':1/3,'verified':True,'t':1.}]
    snap=ex.snapshot()
    assert snap['cut_plan']['cut_number']==2 and snap['cut_plan']['cuts_verified_separated']==1
    assert snap['meat_geometry']['long_axis_length_m']==pytest.approx(.18,abs=.0015)

def test_next_cut_observe_clears_the_view_first(monkeypatch):
    """v4 A2: only the observe that starts the NEXT cut (state VERIFIED) moves both tools back to their start
    poses before observing; the first observe and a re-cut observe do not."""
    calls=[]
    ex=fake_executor(monkeypatch,'VERIFIED');monkeypatch.setattr(ex,'clear_view',lambda:calls.append(ex.state))
    ex.execute('observe');assert calls==['VERIFIED'] and ex.state=='OBSERVED'
    ex=fake_executor(monkeypatch,'READY');monkeypatch.setattr(ex,'clear_view',lambda:calls.append(ex.state))
    ex.execute('observe');assert calls==['VERIFIED']
    ex=fake_executor(monkeypatch,'VERIFIED');monkeypatch.setattr(ex,'clear_view',lambda:calls.append(ex.state))
    monkeypatch.setattr(SkillExecutor,'CLEAR_VIEW',False);ex.execute('observe');assert calls==['VERIFIED']

def test_new_line_from_an_occluded_view_clears_the_view_first(monkeypatch):
    """v4 A2 v2: align(cut_position) for a NEW line re-observes from a clear view unless the last geometry was
    clear (first observe of the episode / after clear_view); a re-cut follows the executed line without clearing."""
    calls=[]
    ex=fake_executor(monkeypatch,'READY');ex.execute('observe');assert ex.geometry_clear
    ex.geometry_clear=False          # e.g. geometry from a re-cut observe or a recover
    def cv():calls.append(1);ex._view_clear=True
    monkeypatch.setattr(ex,'clear_view',cv)
    monkeypatch.setattr(ex,'_place_support',lambda o:1.)
    monkeypatch.setattr(ex,'move',lambda *a,**k:None)
    monkeypatch.setattr(ex,'refresh_param_line',lambda:None)
    ex.sim.right=NS(pose=lambda:(np.array([.45,.16,.25]),None));ex.state='STABILIZED'
    r=ex.execute('align',cut_position=2/3)
    assert r.status=='OK',r.detail
    assert calls==[1] and ex.geometry_clear and ex.cut_plan.get('view_cleared_before_new_line')

def test_i3_targets_are_explicit_length_fractions():
    """v4 A3: I3 = trim the last quarter, then halve the remaining 3/4 by length; thresholds unchanged."""
    assert TASKS['I3_trim_tip_then_halve']=={'cuts':[.75,.375],'pieces':3,'piece_min':.03}
    assert '1/4' in S3_INSTRUCTIONS['I3_trim_tip_then_halve'] and '1/5' not in S3_INSTRUCTIONS['I3_trim_tip_then_halve']

def test_illegal_parameters_rejected_by_executor(monkeypatch):
    ex=fake_executor(monkeypatch,'ALIGNED')
    for skill,cp in (('cut',.3),('retract',0.)):
        r=ex.execute(skill,cut_position=cp);assert r.status=='REJECTED' and ex.state=='ALIGNED'
    ex.state='STABILIZED'
    for cp in (1.5,-.1,float('nan'),True):
        r=ex.execute('align',cut_position=cp);assert r.status=='REJECTED' and 'Illegal parameter' in r.detail and ex.state=='STABILIZED'

def test_rule_planner_unchanged_in_verified():
    snap={'state':'VERIFIED','allowed_skills':['abort','observe','release'],'recent_results':[]}
    assert RulePlanner().choose(snap)=='release'

# ---------------------------------------------------------------- tool schema / validation
def test_tool_schema_strict_with_nullable_cut_position():
    P=TOOL['parameters']
    assert TOOL['strict'] is True and P['additionalProperties'] is False
    assert P['required']==['skill','cut_position','reason']
    assert P['properties']['cut_position']['type']==['number','null']
    assert 'cut_position' in agentic.INSTRUCTIONS and 'LEFT end' in agentic.INSTRUCTIONS

def test_validate_choice_parameters():
    A=['align','observe','abort']
    assert validate_choice({'skill':'align','cut_position':.5},A)=='align'
    assert validate_choice({'skill':'align','cut_position':None},A)=='align'
    assert validate_choice({'skill':'observe'},A)=='observe'
    for bad in ({'skill':'observe','cut_position':.3},{'skill':'align','cut_position':1.2},{'skill':'align','cut_position':'0.3'},
                {'skill':'align','cut_position':True},{'skill':'align','extra':1}):
        with pytest.raises(ValueError):validate_choice(bad,A)

def resp(i,skill,cp=None):
    call=NS(type='function_call',name='execute_skill',call_id=f'call_{i}',
            arguments=json.dumps({'skill':skill,'cut_position':cp,'reason':'r'}))
    return NS(id=f'resp_{i}',model='gpt-6.2-sol',output=[call],usage=NS(input_tokens=10,output_tokens=5,input_tokens_details=NS(cached_tokens=0)))

class Client:
    def __init__(self,script):self.script=list(script);self.requests=[];self.responses=NS(create=self.create)
    def create(self,**kw):self.requests.append(kw);return self.script.pop(0)

def test_planner_rejects_invalid_cut_position_and_reselects(tmp_path):
    c=Client([resp(1,'align',1.4),resp(2,'cut',.3),resp(3,'align',.333)])
    p=GPTPlannerV3('在离左端 1/3 处切一刀',model='gpt-6.2-sol',client=c,ledger_path=tmp_path/'l.jsonl',sleep=lambda s:None)
    snap={'state':'STABILIZED','allowed_skills':['abort','align','observe','release']}
    assert p.choose(snap,sim_time=1.)=='align' and p.last_choice=={'skill':'align','cut_position':.333}
    assert p.illegal==2 and len(c.requests)==3
    rej=[json.loads(r['input'][0]['output'])['rejected'] for r in c.requests[1:]]
    assert 'invalid parameter' in rej[0] and 'not in allowed_skills' in rej[1]
    assert c.requests[0]['tools'][0]['parameters']['required']==['skill','cut_position','reason']

# ---------------------------------------------------------------- S3 scenario definitions
def test_s3_instructions_and_limits():
    assert set(S3_INSTRUCTIONS)<=set(TASKS)
    o=s3_overrides('I1_three_pieces',40300)
    assert o['max_agent_steps']==48 and o['max_episode_time']==240.
    assert {k:v for k,v in o.items() if k not in ('max_agent_steps','max_episode_time')}==train_overrides(40300)

# ---------------------------------------------------------------- default path, real physics
REF=os.path.join(os.path.dirname(__file__),'..','evidence','v3','preview','SM_P1_normal','timeseries.csv')

@pytest.mark.slow
def test_default_path_rows_identical_to_preview_prefix():
    """SM default (cut_position=None) on the preview scene: observe, stabilize,
    align rows are byte-identical to the preview reference (the full episode is
    checked by scripts/v3_calib_default_check.py)."""
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    sim=Simulation(Config.load(**train_overrides(40100)))
    try:
        ex=SkillExecutor(sim,'rgbd','force');pl=RulePlanner(sim.cfg.max_recoveries)
        for want in ('observe','stabilize','align'):
            ch=pl.choose(ex.snapshot());assert ch==want;assert ex.execute(ch).status=='OK'
        buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(sim.rows[0]),lineterminator='\r\n');w.writeheader();w.writerows(sim.rows)
        got=buf.getvalue()
    finally:sim.close()
    ref=open(REF,newline='').read()
    assert len(sim.rows)>900 and ref.startswith(got)

def test_formal_trial_lists_match_preregistered_ranges():
    from dualcut.v3.scenarios import formal_trials,S2_KINDS,STRONG_PUSH
    s1=formal_trials('S1','SM');assert [t['seed'] for t in s1]==list(range(70000,70030))
    s3a=formal_trials('S3','AG');s3s=formal_trials('S3','SM')
    assert len(s3a)==30 and len(s3s)==9
    assert sorted(t['seed'] for t in s3s)==[72100,72101,72102,72200,72201,72202,72300,72301,72302]
    assert [t['seed'] for t in s3s][:3]==[72100,72200,72300]                        # rotation
    assert sorted(t['seed'] for t in formal_trials('S3','SM',2))==[72110,72111,72112,72210,72211,72212,72310,72311,72312]
    assert [t['seed'] for t in formal_trials('S1','SM',2)][:2]==[70100,70101]
    assert all(t['overrides']['max_agent_steps']==48 for t in s3a)
    if STRONG_PUSH['dist_push_force'] is not None:
        s2=formal_trials('S2','AG');assert len(s2)==40
        assert [t['seed'] for t in s2 if t['kind']==S2_KINDS[7]]==list(range(71700,71705))
        assert [t['seed'] for t in formal_trials('S2','AG',3) if t['kind']==S2_KINDS[1]]==list(range(71120,71125))

def test_tracking_ignores_only_a_small_cut_off_piece():
    """Slip tracking on a parameterised line: all visible meat, except a small (<25 %) piece being cut off, which is
    dropped together with the +-8 mm kerf band (dev seed 40300, I3 tip trim)."""
    ex=SkillExecutor.__new__(SkillExecutor);ex.c=NS(align_yaw=0.)
    pts=slab();o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)
    L,info=line_at_fraction(g,.8,.040,TABLE);ex.cut_plan=info                 # thin right tip: excluded
    k=ex._support_points(pts,L);assert ex._excluded_side()==-1. and k[:,1].max()<L.center[1]-.0079
    L,info=line_at_fraction(g,1/3,.040,TABLE);ex.cut_plan=info               # comparable pieces: everything
    assert ex._excluded_side()==0. and len(ex._support_points(pts,L))==len(pts)

def test_tracking_uses_only_the_crossed_piece():
    ex=SkillExecutor.__new__(SkillExecutor);ex.c=NS(align_yaw=0.)
    pts=slab(gap=(.05,.06));o=obs_for(pts);g=meat_axis_geometry(pts,o,TABLE)   # tip already cut off at y=.05-.06
    L,info=line_at_fraction(g,.4,.040,TABLE);ex.cut_plan=info
    k=ex._support_points(pts,L);assert k[:,1].max()<.0551 and k[:,1].min()<-.079
