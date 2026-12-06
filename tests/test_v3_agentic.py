"""GPTPlannerV3 protocol tests. No real API call: a scripted stand-in client
object is injected (test double for the transport only; never used for results)."""
import json
from types import SimpleNamespace as NS
import pytest
from dualcut.v3 import agentic
from dualcut.v3.agentic import GPTPlannerV3,PlannerFailure,ledger_count,ledger_append

SNAP={'state':'READY','allowed_skills':['abort','observe'],'fault':None,'observation':None,'force_z_N':0.,
      'hold_force_z_N':0.,'recent_results':[],'verification_mode':'vision_probe'}

def resp(i,skill,reason='because'):
    call=NS(type='function_call',name='execute_skill',call_id=f'call_{i}',arguments=json.dumps({'skill':skill,'reason':reason}))
    return NS(id=f'resp_{i}',model='gpt-6.2-sol',output=[call],
              usage=NS(input_tokens=100,output_tokens=20,input_tokens_details=NS(cached_tokens=40)))

class Client:
    def __init__(self,script):self.script=list(script);self.requests=[];self.responses=NS(create=self.create)
    def create(self,**kw):
        self.requests.append(kw);x=self.script.pop(0)
        if isinstance(x,Exception):raise x
        return x

def planner(tmp_path,script,**kw):
    c=Client(script);p=GPTPlannerV3('cut in half',model='gpt-6.2-sol',client=c,ledger_path=tmp_path/'ledger.jsonl',sleep=lambda s:None,**kw)
    return p,c

def test_illegal_choice_rejected_and_reselected(tmp_path):
    p,c=planner(tmp_path,[resp(1,'cut'),resp(2,'observe')])
    assert p.choose(SNAP,sim_time=.4)=='observe'
    assert p.illegal==1 and len(c.requests)==2
    second=c.requests[1]
    assert second['previous_response_id']=='resp_1'
    item=second['input'][0];assert item['type']=='function_call_output' and item['call_id']=='call_1'
    assert 'REJECTED' in json.loads(item['output'])['rejected']
    d=[r for r in p.trace if r['kind']=='decision'];assert [r['illegal'] for r in d]==[True,False]

def test_illegal_limit_fails_trial(tmp_path):
    p,_=planner(tmp_path,[resp(i,'cut') for i in range(10)],max_illegal=3)
    with pytest.raises(PlannerFailure) as e:p.choose(SNAP,sim_time=0.)
    assert e.value.reason=='ILLEGAL_CHOICES' and p.illegal==4

def test_budget_exhausted_refuses_request(tmp_path):
    led=tmp_path/'ledger.jsonl'
    for _ in range(5):ledger_append({'time':0,'model':'m','ok':True},led)
    p,c=planner(tmp_path,[resp(1,'observe')],budget_limit=5)
    with pytest.raises(PlannerFailure) as e:p.choose(SNAP)
    assert e.value.reason=='BUDGET_EXHAUSTED' and c.requests==[] and ledger_count(led)==5

def test_api_error_retries_then_fails(tmp_path):
    import openai,httpx2 as httpx
    err=openai.APIConnectionError(request=httpx.Request('POST','https://api.openai.com/v1/responses'))
    p,c=planner(tmp_path,[err,err,err])
    with pytest.raises(PlannerFailure) as e:p.choose(SNAP)
    assert e.value.reason=='API_ERROR' and len(c.requests)==3 and p.api_errors==3
    assert ledger_count(tmp_path/'ledger.jsonl')==3        # every attempt is in the budget ledger

def test_api_error_then_success(tmp_path):
    import openai,httpx2 as httpx
    err=openai.APIConnectionError(request=httpx.Request('POST','https://api.openai.com/v1/responses'))
    p,c=planner(tmp_path,[err,resp(1,'observe')])
    assert p.choose(SNAP)=='observe' and p.api_errors==1 and ledger_count(tmp_path/'ledger.jsonl')==2

def test_ledger_has_no_key_and_only_whitelisted_fields(tmp_path,monkeypatch):
    fake='sk-test'+'X'*40
    monkeypatch.setenv('OPENAI_API_KEY',fake)
    p,_=planner(tmp_path,[resp(1,'observe')])
    p.choose(SNAP)
    ledger_append({'time':0,'model':'m','ok':True,'api_key':fake,'headers':{'Authorization':'Bearer '+fake}},tmp_path/'ledger.jsonl')
    text=(tmp_path/'ledger.jsonl').read_text()
    assert fake not in text and 'sk-' not in text and 'Authorization' not in text
    for line in text.splitlines():assert set(json.loads(line))==set(agentic.LEDGER_FIELDS)
    assert fake not in json.dumps(p.trace)

def test_trace_fields_and_followup_protocol(tmp_path):
    p,c=planner(tmp_path,[resp(1,'observe','need a pose estimate'),resp(2,'stabilize')])
    assert p.choose(SNAP,sim_time=.4)=='observe'
    snap2=dict(SNAP,state='OBSERVED',allowed_skills=['abort','observe','stabilize'])
    assert p.choose(snap2,sim_time=7.,last_result={'skill':'observe','status':'OK'})=='stabilize'
    follow=c.requests[1]['input'][0];assert follow['call_id']=='call_1'
    assert json.loads(follow['output'])['snapshot']['state']=='OBSERVED'
    need={'sim_time','state','allowed_skills','model','response_id','input_tokens','output_tokens','cached_tokens',
          'latency_s','attempts','skill','reason','illegal','rejection'}
    for r in p.trace:assert need<=set(r)
    assert p.trace[0]['reason']=='need a pose estimate' and p.trace[1]['sim_time']==7.
    s=p.summary(30.)
    assert s['calls']==2 and s['input_tokens']==200 and s['output_tokens']==40 and s['illegal_choices']==0
    assert s['cost_usd_est']==pytest.approx(((200-80)*2+80*.1+40*10)/1e6)
    assert 0<s['latency_frac_of_task']<1

def test_strict_tool_schema():
    t=agentic.TOOL;assert t['strict'] and t['parameters']['additionalProperties'] is False
    assert set(t['parameters']['required'])==set(t['parameters']['properties'])=={'skill','cut_position','reason'}
