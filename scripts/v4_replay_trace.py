"""v4 scripted replay of round-1 GPT decisions (skill-layer check, NO GPT call).

Reads the executed skill sequence of a round-1 AG trial (evidence/v3/formal/<S>/AG/<kind>/seed_N/result.json,
'skills': skill + cut_position exactly as GPT chose them) and replays those decisions on a DEVELOPMENT seed of the
same scenario class (S2 kind / S3 instruction) with whatever skill code is on PYTHONPATH (master = v3 skills, or a
v4 branch / v4/integrate). Answers: "with the same decisions, do the (fixed) skills succeed?".

Replay policy (deterministic, no simulator truth; it only sees the executor snapshot like any planner):
  * literal phase: the trace's skills are executed one by one, with the trace's cut_position, as long as the episode
    stays in the same decision context: the skill is allowed AND the previous skill had the same status (OK/FAILED)
    AND every verify gave the same decision (separated / NOT separated) as in the trace. The first mismatch is recorded
    as `diverged_at` and the replay switches to the intent phase. (A legal but out-of-context continuation - e.g. the
    trace re-cuts after NOT separated but now verify says separated - would otherwise start a wrong extra cut.)
  * intent phase: the trace's decisions summarised per cut: cut_position of the first align of cut k (re-cut passes
    and default lines: null), number of cuts, number of extra passes the agent allowed (2, as in the prompt), the
    terminal action after exhausting them (abort/release, from the trace), recover when offered, else abort. Cuts the
    round-1 trace never reached (it ended earlier) are filled from the majority choice of all round-1 traces of the
    same instruction (marked `filled_from_majority`).
Outputs evidence/v4/dev/v4_w5/replay/<label>/<S>/<kind>/src_<seed>__dev_<seed>/ (result.json, replay_trace.json,
console.txt; no video) and a table via --table.

  PYTHONPATH=<worktree>/src .venv/bin/python scripts/v4_replay_trace.py --traces S3/AG/I1_three_pieces/seed_72101 \
      --dev-seeds 48400 48401 --label master --workers 3
  .venv/bin/python scripts/v4_replay_trace.py --table evidence/v4/dev/v4_w5/replay
  --preset key   : the trace set of interest (S3 I1/I3 failures, S2 shape_ood TISSUE_SLIP, METHOD_ABORTED)
Dev seeds: v4_w5 owns 48400-48599 (COMMON.md); seeds outside 40000-49999 are refused (formal 70000-79999 never).
"""
import argparse,contextlib,io,json,os,shutil,sys,time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1]
MAIN=Path.home()/'Documents/chicken_cutting/dual_franka_cutting'
R1=MAIN/'evidence/v3/formal'
OUT=MAIN/'evidence/v4/dev/v4_w5/replay'

PRESET_KEY=[  # round-1 AG trials whose decisions are replayed (failures + one success per class for contrast)
 'S3/AG/I1_three_pieces/seed_72101','S3/AG/I1_three_pieces/seed_72102','S3/AG/I1_three_pieces/seed_72105',
 'S3/AG/I1_three_pieces/seed_72106','S3/AG/I1_three_pieces/seed_72100',
 'S3/AG/I3_trim_tip_then_halve/seed_72300','S3/AG/I3_trim_tip_then_halve/seed_72301',
 'S3/AG/I3_trim_tip_then_halve/seed_72304','S3/AG/I3_trim_tip_then_halve/seed_72302',
 'S2/AG/shape_ood/seed_71400','S2/AG/shape_ood/seed_71401',
 'S2/AG/slip_push_weak/seed_71001','S2/AG/bump_after_cut/seed_71700','S3/AG/I2_cut_at_third/seed_72200',
 'S3/AG/I2_cut_at_third/seed_72205','S2/AG/push_occlusion_sync/seed_71600','S2/AG/stiffness_ood/seed_71500',
]

def load_trace(rel):
    d=R1/rel;r=json.loads((d/'result.json').read_text())
    return {'trial':rel,'suite':r['suite'],'kind':r['scenario_kind'],'instruction_id':r['instruction_id'],'goal':r['goal'],
            'seed':r['seed'],'r1_success':r['success'],'r1_failure':r['failure_reason'],
            'steps':[{'skill':e['skill'],'cut_position':e.get('cut_position'),'status':e['status'],'detail':e['detail']} for e in r['skills']]}

def verify_sep(detail):
    """separated / NOT separated / None from a verify result detail (the text the planner also sees)."""
    if 'NOT separated' in detail or 'still coupled' in detail:return False
    if 'separated' in detail or 'independently' in detail:return True
    return None

def intent_of(steps):
    """Per-cut decisions of the trace: cut positions, terminal action after exhausted passes."""
    cuts=[];k=0;cut_started=False;last_verify=None;passes={}
    for i,s in enumerate(steps):
        if s['skill']=='observe' and i>0 and last_verify is True:k+=1;cut_started=False
        if s['skill']=='align' and not cut_started:
            while len(cuts)<=k:cuts.append(None)
            cuts[k]=s['cut_position'];cut_started=True
        if s['skill']=='verify':last_verify=verify_sep(s['detail']);passes[k]=passes.get(k,0)+1
    while len(cuts)<=k:cuts.append(None)
    # action once the extra passes are used up: the trace's own last action only if the trace ended in that situation
    # (last verify NOT separated); otherwise unknown from this trace -> abort, what every round-1 GPT trace that reached
    # exhaustion chose (72200, 72205, 72304, 71001, 71700). (v3skills run 00:37: 'release' gave RELEASED_UNVERIFIED.)
    term=steps[-1]['skill'] if steps else 'abort'
    exhausted_here=last_verify is False and term in ('abort','release')
    return {'cuts':cuts,'cuts_reached':k+1,'terminal':term if exhausted_here else 'abort',
            'terminal_from':'trace' if exhausted_here else 'round1_majority_on_exhaustion','last_verify':last_verify,'passes':passes}

def majority_cuts(instruction_id):
    """Majority cut_position list of all round-1 AG traces of this instruction (valid trials, non-API_ERROR)."""
    if instruction_id=='halves':return [None]
    seqs=[]
    for f in sorted(R1.glob(f'S3/AG/{instruction_id}/seed_*/result.json')):
        r=json.loads(f.read_text())
        if r['failure_reason']=='API_ERROR':continue
        it=intent_of([{'skill':e['skill'],'cut_position':e.get('cut_position'),'status':e['status'],'detail':e['detail']} for e in r['skills']])
        seqs.append(tuple(None if c is None else round(c,3) for c in it['cuts']))
    longest=max(len(s) for s in seqs);out=[]
    for j in range(longest):
        c=Counter(s[j] for s in seqs if len(s)>j);out.append(c.most_common(1)[0][0])
    return out

class ReplayPlanner:
    """Same interface as GPTPlannerV3 as used by run_skill_episode (choose / last_choice / trace / summary)."""
    provider='replay'
    def __init__(self,trace,goal='',tag='',**_):
        self.src=trace;self.steps=trace['steps'];self.i=0;self.literal=True;self.diverged_at=None
        it=intent_of(self.steps);self.intent=it;self.filled=False
        maj=majority_cuts(trace['instruction_id'])
        if len(it['cuts'])<len(maj):self.filled=True;it['cuts']=it['cuts']+maj[len(it['cuts']):]
        self.n_cuts=len(it['cuts']);self.trace=[];self.last_choice=None;self.prev_status=None;self.extra_passes=0
        self.requests=0;self.illegal=0;self.api_errors=0;self.model='replay'

    def _context_ok(self,snapshot,allowed):
        if self.i>=len(self.steps):return 'trace exhausted'
        s=self.steps[self.i]
        if s['skill'] not in allowed:return f"step {self.i} '{s['skill']}' not allowed in {snapshot['state']}"
        if self.i>0:
            prev=self.steps[self.i-1];rr=snapshot['recent_results'];last=rr[-1] if rr else None
            if last is None or last['skill']!=prev['skill']:return f'step {self.i}: previous executed skill differs'
            if last['status']!=prev['status']:return f"step {self.i-1} '{prev['skill']}' status {last['status']} != trace {prev['status']}"
            if prev['skill']=='verify' and verify_sep(last['detail'])!=verify_sep(prev['detail']):
                return f"step {self.i-1} verify decision {verify_sep(last['detail'])} != trace {verify_sep(prev['detail'])}"
        return None

    def _intent(self,snapshot):
        st=snapshot['state'];allowed=snapshot['allowed_skills'];rr=snapshot['recent_results'];last=rr[-1] if rr else {}
        cp_plan=snapshot.get('cut_plan') or {};k=int(cp_plan.get('cut_number',1))-1
        if st=='READY':return 'observe',None
        if st=='OBSERVED':return 'stabilize',None
        if st=='STABILIZED':
            retry=any(r['skill']=='observe' and 'retry follows' in r['detail'] for r in rr[-3:])
            cp=None if retry or k>=len(self.intent['cuts']) else self.intent['cuts'][k]
            return 'align',cp
        if st=='ALIGNED':return 'cut',None
        if st=='CUT_DONE':return 'retract',None
        if st=='RETRACTED':
            if last.get('skill')!='verify':return 'verify',None
            if self.extra_passes<2:self.extra_passes+=1;return 'observe',None
            return self.intent['terminal'],None
        if st=='VERIFIED':
            self.extra_passes=0
            return ('observe',None) if k+1<self.n_cuts else ('release',None)
        if st=='PAUSED':return ('recover' if 'recover' in allowed else 'abort'),None
        return 'abort',None

    def attach(self,executor):self.executor=executor;self.r2_memory={}

    def choose(self,snapshot,sim_time=None,last_result=None):
        allowed=snapshot['allowed_skills'];self.requests+=1
        pr=None
        if getattr(self,'executor',None) is not None:   # exercise the r2 state summary on a real executor (recorded only)
            try:
                from dualcut.v3.agentic import r2_perception
                t0=time.perf_counter();pr=r2_perception(self.executor,self.r2_memory);pr['_compute_s']=round(time.perf_counter()-t0,3)
            except ImportError:pr=None
            except Exception as e:pr={'error':f'{type(e).__name__}: {e}'}
        if self.literal:
            why=self._context_ok(snapshot,allowed)
            if why is None:
                s=self.steps[self.i];self.i+=1;skill,cp=s['skill'],s['cut_position'];phase='literal'
                # keep the intent phase's pass counter in step with the literal history
                if skill=='observe' and snapshot['state']=='RETRACTED':self.extra_passes+=1
                if skill=='observe' and snapshot['state']=='VERIFIED':self.extra_passes=0
            else:
                self.literal=False;self.diverged_at={'trace_step':self.i,'reason':why,'sim_time':sim_time}
        if not self.literal:
            skill,cp=self._intent(snapshot);phase='intent'
        if skill not in allowed:skill,cp='abort',None
        self.last_choice={'skill':skill,'cut_position':cp}
        self.trace.append({'kind':'decision','sim_time':sim_time,'state':snapshot['state'],'allowed_skills':allowed,
                           'skill':skill,'cut_position':cp,'reason':f'replay/{phase}','response_id':None,'phase':phase,
                           'input_tokens':0,'output_tokens':0,'cached_tokens':0,'latency_s':0.,'illegal':False,
                           **({'perception_r2':pr} if pr is not None else {})})
        return skill

    def summary(self,task_seconds_sim=None):
        return {'calls':0,'replay':True,'source_trial':self.src['trial'],'decisions':len(self.trace),
                'literal_decisions':sum(1 for t in self.trace if t['phase']=='literal'),'diverged_at':self.diverged_at,
                'intent':self.intent,'filled_from_majority':self.filled,'latency_s_total':0.}

def run_one(trace,dev_seed,label,out_root,cfg_over=None):
    if not 40000<=dev_seed<=49999:raise SystemExit(f'refused: {dev_seed} is not a development seed')
    from dualcut.v3 import skill_episode as se
    from dualcut.v3.scenarios import s2_overrides,s3_overrides,train_overrides
    t=trace
    ov={'S1':lambda:train_overrides(dev_seed),'S2':lambda:s2_overrides(t['kind'],dev_seed),
        'S3':lambda:s3_overrides(t['instruction_id'],dev_seed)}[t['suite']]()
    ov={**ov,**(cfg_over or {})}            # dev-only config overrides (e.g. a candidate's parameter), recorded in result
    rel=Path(label)/t['suite']/t['kind']/f"src_{t['seed']}__dev_{dev_seed}";final=out_root/rel;tmp=final.with_name(final.name+'.tmp')
    if (final/'result.json').exists():return {'trial':str(rel),'skipped':True}
    if tmp.exists():shutil.rmtree(tmp)
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        # No GPT: the 'gpt' planner slot of run_skill_episode constructs (and isinstance-checks) se.GPTPlannerV3;
        # in this worker process it is replaced by the replay planner. Nothing writes to the GPT ledger.
        se.GPTPlannerV3=type('GPTPlannerV3',(ReplayPlanner,),{'__init__':lambda self,goal,tag='',**kw:ReplayPlanner.__init__(self,trace)})
        r=se.run_skill_episode(ov,tmp,planner='gpt',suite=f"replay_{t['suite']}",scenario_kind=t['kind'],
                               instruction_id=t['instruction_id'],goal=t['goal'],video=False,gpt_tag='replay',
                               extra={'replay_of':t['trial'],'replay_label':label,'dev_seed':dev_seed,
                                      'cfg_overrides':cfg_over or {},'r1_success':t['r1_success'],'r1_failure':t['r1_failure'],'src_pythonpath':os.environ.get('PYTHONPATH')})
    (tmp/'console.txt').write_text(buf.getvalue())
    res=json.loads((tmp/'result.json').read_text())
    res['method']='REPLAY';res['planner']='replay';res['replay']=res.pop('gpt',None);res.pop('task_seconds',None)
    # gpt_trace.json would carry the GPT instructions; it is a replay record, not a GPT trace
    g=tmp/'gpt_trace.json'
    if g.exists():
        d=json.loads(g.read_text());d={'replay_of':t['trial'],'calls':d['calls'],'summary':d['summary']}
        (tmp/'replay_trace.json').write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n');g.unlink()
    (tmp/'result.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n')
    if final.exists():shutil.rmtree(final)
    tmp.rename(final)
    return {'trial':str(rel),'success':r['success'],'failure_reason':r['failure_reason'],
            'diverged_at':(res['replay'] or {}).get('diverged_at')}

def table(root):
    root=Path(root);rows=[]
    for f in sorted(root.glob('*/S*/*/src_*__dev_*/result.json')):
        r=json.loads(f.read_text());rp=r.get('replay') or {};e=r['eval']
        dv=rp.get('diverged_at');cuts=[c.get('error_m') for c in e.get('cuts',[])] if isinstance(e.get('cuts'),list) else None
        rows.append((r['replay_label'],r['suite'].replace('replay_',''),r['scenario_kind'],r['replay_of'].split('seed_')[-1],
                     str(r['r1_failure'] or 'OK'),r['dev_seed'],'OK' if r['success'] else r['failure_reason'],
                     f"{e.get('valid_pieces')}/{e.get('target_pieces')}",
                     '-' if not dv else f"step {dv['trace_step']}: {dv['reason'][:60]}",
                     ' '.join(f'{1000*abs(c):.1f}' for c in cuts if c is not None) if cuts else '',
                     len(r.get('verify_log',[])),r['recoveries']))
    L=['| label | suite | kind | r1 seed | r1 result | dev seed | replay result | pieces | literal replay diverged | cut err mm | verifies | recov |',
       '|'+'---|'*12]
    L+=['| '+' | '.join(str(x) for x in row)+' |' for row in rows]
    by=Counter();ok=Counter()
    for row in rows:by[(row[0],row[1],row[2])]+=1;ok[(row[0],row[1],row[2])]+=row[6]=='OK'
    L+=['','| label | suite | kind | success |','|---|---|---|---|']+[f'| {k[0]} | {k[1]} | {k[2]} | {ok[k]}/{n} |' for k,n in sorted(by.items())]
    md='\n'.join(L)+'\n';(root/'TABLE.md').write_text(md);print(md)

def main():
    a=argparse.ArgumentParser();a.add_argument('--traces',nargs='*',default=[]);a.add_argument('--preset',choices=['key'])
    a.add_argument('--dev-seeds',nargs='*',type=int,default=[48400],help='every trace on every one of these seeds')
    a.add_argument('--pair',type=int,metavar='BASE',help='instead: trace i on its own dev seed BASE+i (more scene coverage)');a.add_argument('--label',default='master')
    a.add_argument('--workers',type=int,default=3);a.add_argument('--out-root',default=str(OUT))
    a.add_argument('--override',nargs='*',default=[],metavar='KEY=VALUE',help='dev-only Config overrides (numbers parsed as float/int)')
    a.add_argument('--only',nargs='*',help='restrict the preset to these round-1 seeds')
    a.add_argument('--table');a.add_argument('--show-intent',action='store_true');a=a.parse_args()
    if a.table:table(a.table);return
    rels=list(a.traces)+(PRESET_KEY if a.preset=='key' else [])
    if a.only:rels=[r for r in rels if r.split('seed_')[-1] in a.only]
    T=[load_trace(r) for r in rels]
    def num(v):
        for f in (int,float):
            try:return f(v)
            except ValueError:pass
        return v
    over={k:num(v) for k,v in (x.split('=',1) for x in a.override)}
    if a.show_intent:
        for t in T:print(t['trial'],t['r1_failure'],intent_of(t['steps']),'majority',majority_cuts(t['instruction_id']))
        return
    if a.workers>3:sys.exit('v4_w5 limit: <= 3 simulation processes')
    base=list(a.traces)+(PRESET_KEY if a.preset=='key' else [])     # --pair seed = position in the full list (stable under --only)
    jobs=[(t,a.pair+base.index(t['trial'])) for t in T] if a.pair is not None else [(t,s) for s in a.dev_seeds for t in T]
    lo,hi=(int(x) for x in os.environ.get('REPLAY_SEED_RANGE','48400-48599').split('-'))
    for _,s in jobs:
        if not lo<=s<=hi:sys.exit(f'dev seed {s} outside REPLAY_SEED_RANGE {lo}-{hi} (v4_w5 default 48400-48599; set yours, never 70000-79999)')
        if 70000<=s<=79999:sys.exit('formal test seeds are forbidden')
    out_root=Path(a.out_root)
    print(f'{time.strftime("%F %T")} replay {len(jobs)} episodes label={a.label} PYTHONPATH={os.environ.get("PYTHONPATH")}',flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        futs={ex.submit(run_one,t,s,a.label,out_root,over):(t['trial'],s) for t,s in jobs}
        for f in as_completed(futs):
            try:print(time.strftime('%T'),json.dumps(f.result(),ensure_ascii=False),flush=True)
            except Exception as e:print(time.strftime('%T'),'ERROR',futs[f],type(e).__name__,e,flush=True)

if __name__=='__main__':main()
