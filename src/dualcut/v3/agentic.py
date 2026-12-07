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

# ---------------------------------------------------------------- v4 r2 prompt variant (switch, default OFF)
# AG_PROMPT_VARIANT=r2 (or GPTPlannerV3(variant='r2')): INSTRUCTIONS + R2_ADDENDUM and every snapshot sent to the model
# gets one extra field 'perception_r2' (camera / robot-state estimates only, built by r2_perception()). Unset or 'v3':
# the requests are exactly the v3 frozen ones (tests/test_v4_prompt_variant.py proves it against the v3-prereg-r1 file).
PROMPT_VARIANTS=('v3','r2')
R2_ADDENDUM="""

Additional snapshot field perception_r2 (estimates from the camera and the robot's own joint/force state only; they
can be wrong, no simulator truth):
- pieces: the meat split at the visible gaps of the latest observe, left to right: length_frac (share of meat_length_m)
  and volume_frac_est (share of a top-view height-map volume; thin ends weigh less than their length suggests).
- cuts: for every cut so far: cut_number, requested cut_position (null = centre line), executed_frac (where the knife
  actually cut, as a fraction of the meat length from the left end, measured on the observe before that cut), the
  verify outcome, and observed_gap_frac (the visible gap of the latest observe nearest to that cut, if any).
- last_verify: the raw probe numbers of the last verify (follow_ratio and its threshold, per-segment follow ratios,
  min_kerf_m and its threshold, per-segment kerf widths, pad drag) and margin_* = how far each number is from its
  threshold in the passing direction (negative = failed that check); near_threshold is true when a margin is small
  compared with the threshold.
How to use it: the thresholds and allowed_skills are unchanged and release still requires the last cut to be verified
separated. When verify says NOT separated only because a number is just below its threshold while the kerf is open
along most of the line, verifying once more (verify is allowed again in RETRACTED) can be better than a re-cut pass,
which may cut a thin strip off a nearly separated face. When choosing the next cut_position, compare where earlier
cuts actually went (executed_frac / observed_gap_frac) and the piece sizes with the instruction, and place the next line
so that the resulting pieces match what the instruction asks for. Note on align with cut_position=null: the default line
goes through the centre of ALL meat visible at the latest observe, including pieces already cut off by earlier cuts; it
is the middle of the whole piece only before any cut. For a line in the middle of a remaining piece (or anywhere else),
give cut_position as a fraction of the whole meat length (e.g. the middle of the part left of a cut at fraction f is
f/2). If the estimates are missing or inconsistent, fall back to the plain rules above."""

# r2 only: the same tool, with the cut_position description made consistent with the null-line note above (the v3 text
# "use it whenever the cut is meant to be in the middle" is wrong once a piece has been cut off; v4_w2 I3 = 0.75, 0.375).
import copy as _copy
TOOL_R2=_copy.deepcopy(TOOL)
TOOL_R2['parameters']['properties']['cut_position']['description']=(
    'Only for align: position of the cut line across the observed long axis, as a fraction 0..1 of the WHOLE meat length '
    'measured from the LEFT end (world -y end); open gaps of earlier cuts are not counted. null = default line through the '
    'centre of ALL meat visible at the latest observe (pieces already cut off included): use null only for a cut through '
    'the middle of the whole meat; for the middle of a remaining piece or any other place give the fraction. '
    'Must be null for every other skill.')

R2_VERIFY_KEYS=('follow_ratio','segment_follow_ratios','min_kerf_m','segment_kerf_m','pad_dy_m','marker_dy_m','segment_shift_m')

def _rnd(x,n=4):
    if isinstance(x,(list,tuple)):return [_rnd(v,n) for v in x]
    try:v=float(x)
    except (TypeError,ValueError):return None
    return round(v,n) if v==v and abs(v)!=float('inf') else None      # NaN/inf -> null (result files use allow_nan=False)

def r2_perception(executor,memory):
    """The extra 'perception_r2' snapshot field. Only perception / robot state: executor.geometry (RGB-D point cloud of
    the latest observe), executor.executed_line (knife pose during the cut), executor.verify_log entries restricted to
    the probe's own measurements (R2_VERIFY_KEYS; graph_truth_* and every other key are never copied), executor.cuts_log
    (requested positions + verify outcomes). `memory` (planner-owned dict) keeps the executed fraction of every cut."""
    import numpy as np
    g=getattr(executor,'geometry',None);out={'pieces':None,'cuts':[],'last_verify':None}
    k=int(getattr(executor,'cut_index',0))
    if g is not None:
        try:
            lo,hi,u,pts=g['lo'],g['hi'],np.asarray(g['u']),np.asarray(g['pts']);gaps=list(g.get('gaps_u',[]))
            Lm=float(g['meat_len']);d=np.asarray(g['d']);c=np.asarray(g['c'])
            v=(pts[:,:2]-c)@d;h=np.clip(pts[:,2]-float(executor.c.table_z),0.,None)
            iu=np.floor((u-lo)/.002).astype(int);iv=np.floor((v-v.min())/.002).astype(int)
            cell={}
            for a,b,z in zip(iu,iv,h):
                if z>cell.get((a,b),-1.):cell[(a,b)]=z
            bounds=[lo]+[x for ab in gaps for x in ab]+[hi];segs=[(bounds[2*i],bounds[2*i+1]) for i in range(len(gaps)+1)]
            vol=[0.]*len(segs)
            for (a,b),z in cell.items():
                uc=lo+(a+.5)*.002
                for j,(s0,s1) in enumerate(segs):
                    if s0<=uc<=s1 or (j==len(segs)-1 and uc>s1) or (j==0 and uc<s0):vol[j]+=z;break
            tv=sum(vol) or 1.
            out['pieces']=[{'index':j,'length_frac':_rnd((s1-s0)/Lm,3),'volume_frac_est':_rnd(vol[j]/tv,3)} for j,(s0,s1) in enumerate(segs)]
            L=getattr(executor,'executed_line',None)
            if L is not None and k not in memory:
                x=float((np.asarray(L.center)[:2]-c)@np.asarray(g['n']))
                ms=(x-lo)-sum(min(b,x)-a for a,b in gaps if x>a)
                memory[k]=_rnd(ms/Lm,3)
        except Exception as e:
            out['pieces']=None;out['error']=f'{type(e).__name__}'
    gap_fracs=[x['at_frac'] for x in (g['summary'].get('visible_gaps') or [])] if g is not None else []
    log=list(getattr(executor,'cuts_log',[]))
    rows=[{'cut_number':c_['cut_number'],'cut_position':c_.get('cut_position'),'verified':bool(c_.get('verified'))} for c_ in log]
    rows.append({'cut_number':k+1,'cut_position':getattr(executor,'cut_position',None),'verified':bool(getattr(executor,'verified',False))})
    for r in rows:
        ef=memory.get(r['cut_number']-1);r['executed_frac']=ef
        r['observed_gap_frac']=min(gap_fracs,key=lambda z:abs(z-ef)) if (gap_fracs and ef is not None) else None
    out['cuts']=rows
    vl=[e for e in getattr(executor,'verify_log',[]) if e.get('mode')=='vision_probe']
    if vl:
        e=vl[-1];cfg=executor.c;lv={k_:_rnd(e[k_]) for k_ in R2_VERIFY_KEYS if k_ in e}
        lv['decision_separated']=bool(e.get('decision'))
        lv['follow_ratio_threshold']=float(cfg.verify_follow_ratio)
        if 'follow_ratio' in lv and lv['follow_ratio'] is not None:lv['margin_follow_ratio']=_rnd(cfg.verify_follow_ratio-lv['follow_ratio'])
        if 'min_kerf_m' in lv and lv['min_kerf_m'] is not None:
            thr=float(getattr(cfg,'fl_verify_min_kerf',0.));lv['min_kerf_threshold_m']=thr;lv['margin_min_kerf_m']=_rnd(lv['min_kerf_m']-thr)
        m=[abs(lv[x]) for x in ('margin_follow_ratio',) if lv.get(x) is not None]
        nk=lv.get('margin_min_kerf_m');thr_k=lv.get('min_kerf_threshold_m') or 0.
        lv['near_threshold']=bool((m and m[0]<.5*cfg.verify_follow_ratio) or (nk is not None and thr_k>0 and abs(nk)<.5*thr_k))
        out['last_verify']=lv
    return out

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

def ledger_count(path=None,tag_prefix=None):
    def n(f):
        f.seek(0)
        if not tag_prefix:return sum(1 for line in f if line.strip())
        return sum(1 for line in f if line.strip() and (json.loads(line).get('tag') or '').startswith(tag_prefix))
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
                 max_illegal=MAX_ILLEGAL,attempts=API_ATTEMPTS,backoff=BACKOFF_S,tag='',sleep=time.sleep,variant=None):
        self.model=model or os.environ.get('OPENAI_MODEL') or DEFAULT_MODEL
        self.variant=variant or os.environ.get('AG_PROMPT_VARIANT') or 'v3'
        if self.variant not in PROMPT_VARIANTS:raise PlannerFailure('CONFIG_ERROR',f'AG_PROMPT_VARIANT={self.variant!r} not in {PROMPT_VARIANTS}')
        self.instructions=INSTRUCTIONS if self.variant=='v3' else INSTRUCTIONS+R2_ADDENDUM
        self.tool=TOOL if self.variant=='v3' else TOOL_R2
        self.executor=None;self.r2_memory={}
        # v4 round-2 accounting (env, default off = v3): cap counted over ledger lines whose tag starts with the prefix
        # (round 2: 'formal_r2' = formal_r2/... formal trials + formal_r2_validate/... agent-freeze episodes)
        self.budget_prefix=os.environ.get('AG_BUDGET_TAG_PREFIX') or None
        if self.budget_prefix:budget_limit=int(os.environ.get('AG_BUDGET_LIMIT',budget_limit))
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
            n=ledger_count(self.ledger_path,self.budget_prefix)
            if n>=self.budget_limit:
                raise PlannerFailure('BUDGET_EXHAUSTED',f"ledger has {n} requests{' tagged '+self.budget_prefix if self.budget_prefix else ''} >= limit {self.budget_limit}")
            if n>=BUDGET_WARN:self.budget_warning=True
            kw=dict(model=self.model,instructions=self.instructions,input=input_items,tools=[self.tool],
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

    def attach(self,executor):
        """Give the planner read access to the executor (used only by the r2 variant for perception_r2)."""
        self.executor=executor

    def choose(self,snapshot,sim_time=None,last_result=None):
        """Return the chosen legal skill for this snapshot (may take several requests)."""
        if self.variant=='r2' and self.executor is not None:
            snapshot={**snapshot,'perception_r2':r2_perception(self.executor,self.r2_memory)}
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
            if 'perception_r2' in snapshot:rec['perception_r2']=snapshot['perception_r2']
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
             'price_verified':bool(PRICES.get(self.model,{}).get('verified',False)),'budget_warning_ge_3000':self.budget_warning,
             'prompt_variant':self.variant}
        if task_seconds_sim is not None:
            out['latency_frac_of_task']=lat/(task_seconds_sim+lat) if task_seconds_sim+lat>0 else None
        return out
