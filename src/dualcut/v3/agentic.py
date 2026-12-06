"""v3 agentic task planner: real OpenAI Responses API, chosen at skill boundaries.

GPT only picks the next skill (+ a one-sentence reason); every skill runs the
local closed-loop force/IK controller in SkillExecutor. The model sees the
natural-language goal and a structured snapshot (state, allowed_skills, fault,
RGB-D line estimate, wrist forces, recent skill results). No simulator truth.

Protocol (one Responses conversation per episode, chained with
previous_response_id):
  call 1   input = goal + snapshot                      -> execute_skill{skill, reason}
  call k+1 input = function_call_output(result of call k: executed result +
                   new snapshot, or a REJECTED message if the choice was not in
                   allowed_skills)                       -> execute_skill{...}
An illegal choice is never executed: the rejection is returned to the model to
choose again; more than MAX_ILLEGAL per episode -> PlannerFailure('ILLEGAL_CHOICES').
Transport / 5xx / rate-limit errors: up to API_ATTEMPTS attempts with
exponential back-off, then PlannerFailure('API_ERROR').

Global budget ledger: every request attempt (including retries and failures)
appends one JSON line to LEDGER_PATH under an fcntl lock. Before a request the
number of lines is counted; >= BUDGET_LIMIT -> PlannerFailure('BUDGET_EXHAUSTED').
The ledger, the trace and every file written here never contain the API key or
request headers.
"""
import fcntl,json,os,time
from pathlib import Path
from ..agent import SKILLS,validate_choice

LEDGER_PATH=Path(os.environ.get('DUALCUT_GPT_LEDGER',Path.home()/'Documents/chicken_cutting/data_v3/gpt_ledger.jsonl'))
BUDGET_LIMIT=4000
BUDGET_WARN=3000
MAX_ILLEGAL=3
API_ATTEMPTS=3
BACKOFF_S=(1.,2.,4.)
DEFAULT_MODEL='gpt-6-astra'      # user, 12-05 late addition 2: formal model (preview used gpt-6.2-sol)

# USD per 1M tokens, standard tier, short context (<=272K input).
# Source: https://developers.openai.com/api/docs/pricing (row "gpt-6.2-sol":
# input $2.00, output $10.00, cached input $0.10), read 2026-12-05.
PRICES={'gpt-6.2-sol':{'input':2.00,'cached_input':0.10,'output':10.00,
                       'source':'developers.openai.com/api/docs/pricing, read 2026-12-05','verified':True},
        # gpt-6-astra standard tier: input $10.00, cached input $1.00, output $50.00 per 1M tokens (pricing page and
        # developers.openai.com/api/docs/models/gpt-6-astra, read 2026-12-05). Cache writes ($12.50/M) are not
        # reported separately in usage and are not included in the estimate.
        'gpt-6-astra':{'input':10.00,'cached_input':1.00,'output':50.00,
                       'source':'developers.openai.com/api/docs/pricing + /models/gpt-6-astra, read 2026-12-05 (cache writes not included)','verified':True}}

GOAL_HALVES='把鸡胸横着切成两半'

TOOL={'type':'function','name':'execute_skill','strict':True,
      'description':'Execute exactly one robot skill now. Must be one of allowed_skills in the latest snapshot.',
      'parameters':{'type':'object','additionalProperties':False,'required':['skill','cut_position','reason'],
                    'properties':{'skill':{'type':'string','enum':list(SKILLS)},
                                  'cut_position':{'type':['number','null'],
                                                  'description':('Only for align: position of the cut line across the observed long axis, '
                                                                 'as a fraction 0..1 of the meat length measured from the LEFT end (world -y end); open gaps of earlier cuts are not counted. '
                                                                 'null = default line through the centre of the visible meat (use it whenever the cut is meant to be in the middle). Must be null for every other skill.')},
                                  'reason':{'type':'string','description':'One short sentence: why this skill now.'}}}}

INSTRUCTIONS="""You are the task-level supervisor of a SIMULATED dual-arm robot cutting a raw chicken breast lying on a board.
Left arm holds a support pad, right arm holds a knife. You never move the robot directly: at each skill boundary you call
execute_skill with exactly one skill from allowed_skills in the latest snapshot, an optional cut_position (align only),
and a one-sentence reason. Low-level motion, force control and safety watchdogs run locally; you only choose skills.

Skills:
- observe: RGB-D estimate of the meat pose, its long axis and the default cut line (sets OBSERVED).
  After verify reported NOT separated, observe starts a re-cut pass on the line that was just cut.
  In state VERIFIED (the current cut was verified separated), observe starts the NEXT cut (a new line); that cut must
  itself be verified before release.
- stabilize: press the support pad on the meat next to the planned cut line (closed-loop hold force).
- align: place the knife above a cut line. cut_position=null: default line across the long axis through the centre of the
  visible meat; this is the line to use whenever the cut is meant to go through the middle, it needs no number. Give a
  number only when the instruction asks for a cut somewhere else. cut_position=f in [0,1]: line across the observed long axis at fraction f of the meat length (visible gaps
  of earlier cuts are not counted, so fractions keep referring to the whole piece of meat), measured
  from the LEFT end (world -y end, snapshot meat_geometry.long_axis_left_end_xy_m) toward the right end, using the latest
  observe; the support pad is re-placed automatically next to that line on its left side (on the right only if less than
  45 mm of the piece lies left of the line). On a re-cut pass, null or the
  same position (within 0.05) follows the executed cut exactly.
- cut: bounded force-controlled sawing stroke along the aligned line; ending a stroke does not mean the meat is separated.
- retract: lift the knife clear.
- verify: RGB-D drag probe across the current cut line (verification_mode); says separated or NOT separated. No simulator truth.
- release: lift the support pad and finish. The task only counts as complete if the last cut was verified separated before release.
- recover: only offered when PAUSED after a perception loss or tissue slip: withdraws the knife on a checked path,
  re-observes and re-grasps at the default line; afterwards align (choose the line again) and cut again.
- abort: stop everything. Use when nothing else is safe or allowed (e.g. after a collision or overload only abort is offered).

Snapshot fields: state, allowed_skills, fault (last fault code or null), observation (camera estimate of the current line:
center, direction, surface_z, confidence, support_offset (>0: pad on the left side of the line, <0: right side)),
meat_geometry (from the last observe, camera only: long-axis end points, length, top-surface thickness near each end,
meat_length_m without the gaps, visible gaps (open cuts) as at_frac along the meat and width_m), cut_plan (cut number, cuts verified separated so far,
cut_position of the current line or null, support side), force_z_N (knife wrist force z, N), hold_force_z_N (support pad
force z, N), recent_results (last skill results with status/detail), verification_mode.
If verify reports NOT separated you may observe again and repeat stabilize/align/cut/retract/verify (at most two extra passes).
A choice outside allowed_skills, or cut_position not null for a skill other than align, or outside [0,1], is rejected and you
must choose again. Do not output code or coordinates."""

class PlannerFailure(RuntimeError):
    def __init__(self,reason,detail=''):
        super().__init__(f'{reason}: {detail}' if detail else reason);self.reason=reason;self.detail=detail

# ---------------------------------------------------------------- ledger
def _locked(path,fn):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with open(path,'a+') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try:return fn(f)
        finally:fcntl.flock(f,fcntl.LOCK_UN)

def ledger_count(path=None):
    def n(f):
        f.seek(0);return sum(1 for line in f if line.strip())
    return _locked(path or LEDGER_PATH,n)

LEDGER_FIELDS=('time','model','response_id','input_tokens','output_tokens','cached_tokens','latency_s','ok','error_type','tag')

def ledger_append(record,path=None):
    rec={k:record.get(k) for k in LEDGER_FIELDS}   # whitelist: nothing else (no key, no headers) can be written
    line=json.dumps(rec,ensure_ascii=False)+'\n'
    def w(f):
        f.seek(0,2);f.write(line);f.flush();os.fsync(f.fileno())
    _locked(path or LEDGER_PATH,w)

def cost_usd(model,input_tokens,output_tokens,cached_tokens=0):
    p=PRICES.get(model)
    if p is None:return None
    return ((input_tokens-cached_tokens)*p['input']+cached_tokens*p['cached_input']+output_tokens*p['output'])/1e6

def _retryable(exc):
    try:import openai
    except Exception:return False
    if isinstance(exc,(openai.APIConnectionError,openai.APITimeoutError,openai.RateLimitError,openai.InternalServerError)):return True
    return isinstance(exc,openai.APIStatusError) and getattr(exc,'status_code',0)>=500

def _usage(resp):
    u=getattr(resp,'usage',None)
    if u is None:return 0,0,0
    det=getattr(u,'input_tokens_details',None)
    return int(getattr(u,'input_tokens',0) or 0),int(getattr(u,'output_tokens',0) or 0),int(getattr(det,'cached_tokens',0) or 0) if det else 0

# ---------------------------------------------------------------- planner
class GPTPlannerV3:
    provider='gpt'
    def __init__(self,goal=GOAL_HALVES,model=None,client=None,ledger_path=None,budget_limit=BUDGET_LIMIT,
                 max_illegal=MAX_ILLEGAL,attempts=API_ATTEMPTS,backoff=BACKOFF_S,tag='',sleep=time.sleep):
        self.model=model or os.environ.get('OPENAI_MODEL') or DEFAULT_MODEL
        if client is None:
            if not os.environ.get('OPENAI_API_KEY'):raise PlannerFailure('API_ERROR','OPENAI_API_KEY is not set (source ~/.config/openai.env)')
            from openai import OpenAI
            client=OpenAI(timeout=60,max_retries=0)   # retries are ours, so every attempt is in the ledger
        self.client=client;self.goal=goal;self.ledger_path=ledger_path;self.budget_limit=budget_limit
        self.max_illegal=max_illegal;self.attempts=attempts;self.backoff=backoff;self.tag=tag;self.sleep=sleep
        self.trace=[];self.illegal=0;self.api_errors=0;self.requests=0;self.prev_id=None;self.pending_call=None
        self.budget_warning=False;self.last_choice=None

    # one Responses request with bounded retries; returns (response, latency of the successful attempt)
    def _request(self,input_items,sim_time):
        last=None;tried=0
        for k in range(self.attempts):
            tried=k+1
            n=ledger_count(self.ledger_path)
            if n>=self.budget_limit:
                raise PlannerFailure('BUDGET_EXHAUSTED',f'ledger has {n} requests >= limit {self.budget_limit}')
            if n>=BUDGET_WARN:self.budget_warning=True
            kw=dict(model=self.model,instructions=INSTRUCTIONS,input=input_items,tools=[TOOL],
                    tool_choice={'type':'function','name':'execute_skill'},parallel_tool_calls=False)
            if self.prev_id:kw['previous_response_id']=self.prev_id
            t=time.perf_counter();self.requests+=1
            try:
                resp=self.client.responses.create(**kw)
            except Exception as e:
                dt=time.perf_counter()-t;self.api_errors+=1;last=e
                ledger_append({'time':time.time(),'model':self.model,'latency_s':dt,'ok':False,'error_type':type(e).__name__,'tag':self.tag},self.ledger_path)
                self.trace.append({'kind':'api_error','sim_time':sim_time,'attempt':k+1,'error_type':type(e).__name__,
                                   'status_code':getattr(e,'status_code',None),'latency_s':dt})
                if not _retryable(e) or k==self.attempts-1:break
                self.sleep(self.backoff[min(k,len(self.backoff)-1)]);continue
            dt=time.perf_counter()-t;i,o,c=_usage(resp)
            ledger_append({'time':time.time(),'model':getattr(resp,'model',self.model),'response_id':resp.id,'input_tokens':i,
                           'output_tokens':o,'cached_tokens':c,'latency_s':dt,'ok':True,'tag':self.tag},self.ledger_path)
            return resp,dt,k+1
        raise PlannerFailure('API_ERROR',f'{type(last).__name__} after {tried} attempt(s)')

    def choose(self,snapshot,sim_time=None,last_result=None):
        """Return the chosen legal skill for this snapshot (may take several requests)."""
        state=snapshot['state'];allowed=list(snapshot['allowed_skills'])
        if self.pending_call is None:
            items=[{'role':'user','content':'Goal: '+self.goal+'\nCurrent snapshot (JSON):\n'+json.dumps(snapshot,ensure_ascii=False)}]
        else:
            out={'executed':last_result,'snapshot':snapshot}
            items=[{'type':'function_call_output','call_id':self.pending_call,'output':json.dumps(out,ensure_ascii=False)}]
        while True:
            resp,lat,att=self._request(items,sim_time)
            self.prev_id=resp.id;i,o,c=_usage(resp)
            calls=[x for x in resp.output if getattr(x,'type',None)=='function_call']
            rec={'kind':'decision','sim_time':sim_time,'state':state,'allowed_skills':allowed,'model':getattr(resp,'model',self.model),
                 'response_id':resp.id,'input_tokens':i,'output_tokens':o,'cached_tokens':c,'latency_s':lat,'attempts':att,
                 'skill':None,'reason':None,'illegal':False,'rejection':None}
            if len(calls)!=1 or calls[0].name!='execute_skill':
                # protocol violation: counts as an illegal choice; there is no call to answer, restart from the snapshot
                rec.update(illegal=True,rejection='expected exactly one execute_skill call');self.trace.append(rec)
                self.illegal+=1;self.pending_call=None
                if self.illegal>self.max_illegal:raise PlannerFailure('ILLEGAL_CHOICES',f'{self.illegal} illegal/invalid choices')
                items=[{'role':'user','content':'You must call execute_skill exactly once. Current snapshot (JSON):\n'+json.dumps(snapshot,ensure_ascii=False)}]
                continue
            call=calls[0];self.pending_call=call.call_id
            try:
                args=json.loads(call.arguments);skill=args.get('skill');reason=args.get('reason');cp=args.get('cut_position')
            except Exception:
                args=None;skill=None;reason=None;cp=None
            rec.update(skill=skill,cut_position=cp,reason=reason)
            try:
                if not isinstance(args,dict):raise ValueError('arguments are not a JSON object')
                validate_choice({'skill':skill,'cut_position':cp},allowed);problem=None
            except ValueError as e:problem=str(e)
            if problem is None:
                self.trace.append(rec);self.last_choice={'skill':skill,'cut_position':cp};return skill
            if skill in allowed:
                why=f"REJECTED: invalid parameter for '{skill}' ({problem}); nothing was executed. Choose again."
            else:
                why=f"REJECTED: '{skill}' is not in allowed_skills {allowed} for state {state}; nothing was executed. Choose again."
            rec.update(illegal=True,rejection=why);self.trace.append(rec);self.illegal+=1
            if self.illegal>self.max_illegal:raise PlannerFailure('ILLEGAL_CHOICES',f'{self.illegal} illegal choices (limit {self.max_illegal})')
            items=[{'type':'function_call_output','call_id':call.call_id,'output':json.dumps({'rejected':why,'snapshot':snapshot},ensure_ascii=False)}]

    def summary(self,task_seconds_sim=None):
        d=[r for r in self.trace if r['kind']=='decision']
        i=sum(r['input_tokens'] for r in d);o=sum(r['output_tokens'] for r in d);c=sum(r['cached_tokens'] for r in d)
        lat=sum(r['latency_s'] for r in self.trace if 'latency_s' in r)
        out={'calls':self.requests,'decisions_with_response':len(d),'input_tokens':i,'output_tokens':o,'cached_tokens':c,
             'latency_s_total':lat,'illegal_choices':self.illegal,'api_errors':self.api_errors,'model':self.model,
             'cost_usd_est':cost_usd(self.model,i,o,c),'price_source':PRICES.get(self.model,{}).get('source','UNVERIFIED: no price configured'),
             'price_verified':bool(PRICES.get(self.model,{}).get('verified',False)),'budget_warning_ge_3000':self.budget_warning}
        if task_seconds_sim is not None:
            out['latency_frac_of_task']=lat/(task_seconds_sim+lat) if task_seconds_sim+lat>0 else None
        return out
