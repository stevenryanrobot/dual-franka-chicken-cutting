"""v4 agent-side switch (AG_PROMPT_VARIANT, default off) and round-2 ledger accounting.

Proves that with the switch off the planner sends exactly the same requests as the v3 frozen agent (the file at tag
v3-prereg-r1, which produced every round-1 trace), and that the r2 variant only adds perception / robot-state fields
(no simulator truth). No real API call: a scripted stand-in client records the request kwargs."""
import hashlib,importlib.util,json,subprocess,sys,types
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from dualcut.v3 import agentic
from dualcut.v3.agentic import GPTPlannerV3,PlannerFailure,ledger_append,ledger_count,r2_perception

REPO=Path(__file__).resolve().parents[1]
R1_INSTRUCTIONS_SHA='299b837a1c56d5849e0a33c62c6585c6f6a8f71aef8d58282a5e6778ce2f7f82'   # all 75 round-1 gpt_trace.json files

def frozen_v3():
    """dualcut.v3.agentic as committed at tag v3-prereg-r1 (the round-1 AG code), loaded as a sibling module."""
    src=subprocess.run(['git','show','v3-prereg-r1:src/dualcut/v3/agentic.py'],cwd=REPO,capture_output=True,text=True,check=True).stdout
    m=types.ModuleType('dualcut.v3._agentic_v3_frozen');m.__package__='dualcut.v3'
    exec(compile(src,'agentic@v3-prereg-r1','exec'),m.__dict__);return m

def resp(i,skill,cp=None):
    call=NS(type='function_call',name='execute_skill',call_id=f'call_{i}',
            arguments=json.dumps({'skill':skill,'cut_position':cp,'reason':'r'}))
    return NS(id=f'resp_{i}',model='gpt-6-astra',output=[call],usage=NS(input_tokens=10,output_tokens=2,input_tokens_details=NS(cached_tokens=0)))

class Client:
    def __init__(self,script):self.script=list(script);self.requests=[];self.responses=NS(create=self.create)
    def create(self,**kw):
        self.requests.append(json.loads(json.dumps(kw)));return self.script.pop(0)

SNAPS=[{'state':'READY','allowed_skills':['abort','observe'],'fault':None,'observation':None,'force_z_N':0.,'hold_force_z_N':0.,
        'recent_results':[],'verification_mode':'vision_probe','meat_geometry':None,'cut_plan':{'cut_number':1}},
       {'state':'OBSERVED','allowed_skills':['abort','observe','stabilize'],'fault':None,'observation':{'center':[0,0]},'force_z_N':0.,
        'hold_force_z_N':0.,'recent_results':[{'skill':'observe','status':'OK'}],'verification_mode':'vision_probe',
        'meat_geometry':{'meat_length_m':.15},'cut_plan':{'cut_number':1}},
       {'state':'STABILIZED','allowed_skills':['abort','align','observe','release'],'fault':None,'observation':None,'force_z_N':0.,
        'hold_force_z_N':1.,'recent_results':[],'verification_mode':'vision_probe','meat_geometry':None,'cut_plan':{'cut_number':1}}]
SCRIPT=[('observe',None),('cut',None),('stabilize',None),('align',.8)]   # includes one illegal choice (cut in OBSERVED)

def run(cls,tmp,tag='formal/S3/AG/x/seed_1',**kw):
    c=Client([resp(i,s,cp) for i,(s,cp) in enumerate(SCRIPT)])
    p=cls('goal text',model='gpt-6-astra',client=c,ledger_path=tmp/'ledger.jsonl',sleep=lambda s:None,tag=tag,**kw)
    out=[p.choose(s,sim_time=.1*i,last_result={'skill':'x','status':'OK'}) for i,s in enumerate(SNAPS)]
    return out,c.requests,[json.loads(l) for l in (tmp/'ledger.jsonl').read_text().splitlines()]

def _strip_time(ledger):return [{k:v for k,v in r.items() if k not in ('time','latency_s')} for r in ledger]

@pytest.mark.parametrize('env',[None,'v3'])
def test_switch_off_is_byte_identical_to_v3_frozen(tmp_path,monkeypatch,env):
    for k in ('AG_PROMPT_VARIANT','AG_BUDGET_TAG_PREFIX','AG_BUDGET_LIMIT'):monkeypatch.delenv(k,raising=False)
    if env:monkeypatch.setenv('AG_PROMPT_VARIANT',env)
    F=frozen_v3();(tmp_path/'a').mkdir();(tmp_path/'b').mkdir()
    oa,ra,la=run(F.GPTPlannerV3,tmp_path/'a');ob,rb,lb=run(GPTPlannerV3,tmp_path/'b')
    assert oa==ob==['observe','stabilize','align']
    assert json.dumps(ra,sort_keys=True)==json.dumps(rb,sort_keys=True)        # every request kwarg, incl. instructions/tools/input
    assert _strip_time(la)==_strip_time(lb)                                    # same ledger records (tags included)
    assert agentic.INSTRUCTIONS==F.INSTRUCTIONS and agentic.TOOL==F.TOOL and all(r['tools']==[F.TOOL] for r in rb)
    assert hashlib.sha256(agentic.INSTRUCTIONS.encode()).hexdigest()==R1_INSTRUCTIONS_SHA
    assert all(r['instructions']==F.INSTRUCTIONS for r in rb)

def test_attach_without_r2_changes_nothing(tmp_path,monkeypatch):
    monkeypatch.delenv('AG_PROMPT_VARIANT',raising=False)
    F=frozen_v3();(tmp_path/'a').mkdir();(tmp_path/'b').mkdir()
    _,ra,_=run(F.GPTPlannerV3,tmp_path/'a')
    c=Client([resp(i,s,cp) for i,(s,cp) in enumerate(SCRIPT)])
    p=GPTPlannerV3('goal text',model='gpt-6-astra',client=c,ledger_path=tmp_path/'b/ledger.jsonl',sleep=lambda s:None,tag='formal/S3/AG/x/seed_1')
    p.attach(fake_executor())
    for i,s in enumerate(SNAPS):p.choose(s,sim_time=.1*i,last_result={'skill':'x','status':'OK'})
    assert json.dumps(ra,sort_keys=True)==json.dumps(c.requests,sort_keys=True)

def fake_executor():
    import numpy as np
    rng=np.random.default_rng(0)
    # 150 mm long slab along n=(0,1) (u), 60 mm wide, 20 mm thick at the left -> 8 mm at the right, 5 mm gap at u=+0.045
    u=rng.uniform(-.075,.075,6000);v=rng.uniform(-.03,.03,6000);keep=~((u>.045)&(u<.050));u,v=u[keep],v[keep]
    z=.02-(u+.075)/.15*.012
    pts=np.c_[v,u,z]
    g={'c':np.zeros(2),'d':np.array([1.,0.]),'n':np.array([0.,1.]),'lo':-.075,'hi':.075,'u':u,'pts':pts,'gaps_u':[(.045,.050)],
       'meat_len':.145,'summary':{'visible_gaps':[{'at_frac':.828,'width_m':.005}]}}
    vl=[{'t':1.,'mode':'vision_probe','decision':False,'pad_dy_m':.0099,'marker_dy_m':0.,'follow_ratio':.001,
         'segment_follow_ratios':[0,.001,0],'segment_shift_m':[0,0,0],'segment_kerf_m':[.004,.0021,.005],'min_kerf_m':.0021,
         'graph_truth_separated':True,'graph_truth_broken_fraction':.97,'some_new_truth_field':1}]
    return NS(geometry=g,c=NS(table_z=0.,verify_follow_ratio=.03,fl_verify_min_kerf=.0025),cut_index=0,cut_position=.8,verified=False,
              executed_line=NS(center=[0.,.047]),cuts_log=[],verify_log=vl)

def test_r2_adds_perception_only(tmp_path,monkeypatch):
    monkeypatch.setenv('AG_PROMPT_VARIANT','r2')
    c=Client([resp(0,'observe')])
    p=GPTPlannerV3('goal',model='gpt-6-astra',client=c,ledger_path=tmp_path/'l.jsonl',sleep=lambda s:None)
    p.attach(fake_executor());p.choose(SNAPS[0])
    req=c.requests[0];assert req['instructions'].startswith(agentic.INSTRUCTIONS) and req['instructions']!=agentic.INSTRUCTIONS
    assert req['tools']==[agentic.TOOL_R2] and agentic.TOOL_R2['name']==agentic.TOOL['name']
    assert agentic.TOOL_R2['parameters']['properties']['skill']==agentic.TOOL['parameters']['properties']['skill']
    assert 'WHOLE meat' in agentic.TOOL_R2['parameters']['properties']['cut_position']['description']
    snap=json.loads(req['input'][0]['content'].split('Current snapshot (JSON):\n',1)[1])
    pr=snap.pop('perception_r2');assert snap==SNAPS[0]                    # v3 fields untouched
    txt=json.dumps(pr);assert 'truth' not in txt and 'broken_fraction' not in txt and 'some_new' not in txt
    assert [x['index'] for x in pr['pieces']]==[0,1]
    lf=[x['length_frac'] for x in pr['pieces']];vf=[x['volume_frac_est'] for x in pr['pieces']]
    assert abs(sum(lf)-1)<.02 and abs(sum(vf)-1)<.01 and vf[1]<lf[1]          # thin right tip: less volume than length
    lv=pr['last_verify'];assert lv['margin_min_kerf_m']==pytest.approx(-.0004,abs=1e-6) and lv['near_threshold'] is True
    assert pr['cuts'][-1]['executed_frac']==pytest.approx(.828,abs=.002) and pr['cuts'][-1]['observed_gap_frac']==.828
    d=[r for r in p.trace if r['kind']=='decision'][0];assert 'perception_r2' in d
    assert p.summary()['prompt_variant']=='r2'

def test_bad_variant_refused(monkeypatch):
    monkeypatch.setenv('AG_PROMPT_VARIANT','r3')
    with pytest.raises(PlannerFailure) as e:GPTPlannerV3('g',client=Client([]))
    assert e.value.reason=='CONFIG_ERROR'

def test_round2_tag_prefix_and_prefixed_budget(tmp_path,monkeypatch):
    led=tmp_path/'l.jsonl'
    for i in range(7):ledger_append({'time':0,'model':'m','ok':True,'tag':'formal/S1/AG/normal/seed_1'},led)
    ledger_append({'time':0,'model':'m','ok':True,'tag':'formal_r2/S3/AG/x/seed_2'},led)
    ledger_append({'time':0,'model':'m','ok':True,'tag':'formal_r2_validate/S3/I1/seed_48590'},led)
    assert ledger_count(led)==9 and ledger_count(led,'formal_r2')==2
    monkeypatch.setenv('AG_BUDGET_TAG_PREFIX','formal_r2');monkeypatch.setenv('AG_BUDGET_LIMIT','3')
    c=Client([resp(0,'observe'),resp(1,'stabilize')])
    p=GPTPlannerV3('g',model='gpt-6-astra',client=c,ledger_path=led,sleep=lambda s:None,tag='formal_r2/S3/AG/x/seed_2')
    assert p.choose(SNAPS[0])=='observe'                                     # r2 count 2 < 3: allowed
    assert json.loads(led.read_text().splitlines()[-1])['tag']=='formal_r2/S3/AG/x/seed_2'
    with pytest.raises(PlannerFailure) as e:p.choose(SNAPS[1])                # r2 count 3 >= 3: refused before the request
    assert e.value.reason=='BUDGET_EXHAUSTED' and len(c.requests)==1

def test_r2_numbers_are_json_safe():
    from dualcut.v3.agentic import _rnd
    assert _rnd(float('nan')) is None and _rnd(float('inf')) is None and _rnd([1.23456,float('nan')])==[1.2346,None]
    import numpy as np
    assert isinstance(_rnd(np.float32(.5)),float)
