"""v4_w7: round-2 support in the formal runners keeps round 1 unchanged (seed lists) and uses PREREGISTRATION §1b, k=2."""
import importlib.util,sys
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]

def _dp():
    s=importlib.util.spec_from_file_location('v3_dp_formal',REPO/'scripts/v3_dp_formal.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def test_g_round1_unchanged_and_round2():
    from dualcut.v3.ablation import g_trials,G_SCENES,G_GROUPS
    old=[{'group':g,'scene':sc,'seed':73000+100*k+i,'index':i} for i in range(10) for k,sc in enumerate(G_SCENES) for g in G_GROUPS]
    assert g_trials()==old
    assert sorted({t['seed'] for t in g_trials(2)})==[73000+100*k+10+i for k in range(4) for i in range(10)]

def test_dp_round1_unchanged_and_round2():
    m=_dp()
    assert [t[1] for t in m.trials('S1')]==list(range(70000,70030))
    assert sorted(t[1] for t in m.trials('S2'))==sorted(71000+100*k+i for k in range(8) for i in range(5))
    assert sorted(t[1] for t in m.trials('S3'))==sorted(72000+100*j+i for j in (1,2,3) for i in range(3))
    assert [t[1] for t in m.trials('S1',False,2)]==list(range(70100,70130))
    assert sorted(t[1] for t in m.trials('S2',False,2))==sorted(71010+100*k+i for k in range(8) for i in range(5))
    assert sorted(t[1] for t in m.trials('S3',False,2))==sorted(72010+100*j+i for j in (1,2,3) for i in range(3))

def test_skill_round2_same_scenes_as_dp():
    from dualcut.v3.scenarios import formal_trials
    m=_dp()
    for su in ('S1','S2','S3'):
        a=[(t['kind'],t['seed']) for t in formal_trials(su,'SM',2)];b=[t[:2] for t in m.trials(su,False,2)]
        assert sorted(a)==sorted(b)

def test_round_registry():
    from dualcut.v3.rounds import info,excluded
    assert info(1)['formal']=='evidence/v3/formal' and excluded(REPO,1)==set()
    assert info(2)['prereg']=='evidence/v4/PREREGISTRATION_r2.md' and info(2)['tag']=='v4-prereg-r2'
