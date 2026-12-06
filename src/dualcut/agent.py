"""Task-level providers. API failures never silently switch to offline mode."""
import json,math,os

SKILLS=['observe','stabilize','align','cut','retract','verify','release','recover','abort']
TOOL={
    'type':'function','name':'execute_skill','description':'Choose one permitted robot skill from the supplied current state.',
    'strict':True,'parameters':{'type':'object','properties':{'skill':{'type':'string','enum':SKILLS}},
                              'required':['skill'],'additionalProperties':False}}

def validate_choice(payload,allowed):
    """Check a planner choice {skill[, cut_position]}; returns the skill.

    cut_position (v3 S3 parameterised line) is optional: null/absent = the
    default line; otherwise a finite number in [0,1], valid for align only."""
    if not isinstance(payload,dict) or 'skill' not in payload or not set(payload)<={'skill','cut_position'}:raise ValueError('Invalid tool arguments')
    if payload['skill'] not in SKILLS or payload['skill'] not in allowed:raise ValueError('Skill not allowed in current state')
    cp=payload.get('cut_position')
    if cp is not None:
        if payload['skill']!='align':raise ValueError('cut_position is only valid for align (use null otherwise)')
        if isinstance(cp,bool) or not isinstance(cp,(int,float)) or not math.isfinite(cp) or not 0<=cp<=1:
            raise ValueError('cut_position must be null or a number in [0,1]')
    return payload['skill']

class RulePlanner:
    provider='rule'
    def __init__(self,max_recoveries=2):self.retries=0;self.max_recoveries=max_recoveries
    def choose(self,snapshot):
        state=snapshot['state']
        table={'READY':'observe','OBSERVED':'stabilize','STABILIZED':'align','ALIGNED':'cut',
               'CUT_DONE':'retract','VERIFIED':'release'}
        if state=='PAUSED':
            # recover is only offered for perception/slip faults and within
            # the executor's recovery budget; otherwise stay stopped.
            return 'recover' if 'recover' in snapshot.get('allowed_skills',[]) else 'abort'
        if state=='RETRACTED':
            last=snapshot['recent_results'][-1] if snapshot['recent_results'] else {}
            if last.get('skill')!='verify':return 'verify'
            if self.retries<self.max_recoveries:self.retries+=1;return 'observe'
            return 'release'
        return table.get(state,'abort')

class GPTPlanner:
    provider='gpt'
    def __init__(self,goal):
        if not os.environ.get('OPENAI_API_KEY'):raise RuntimeError('OPENAI_API_KEY is missing; GPT tests are BLOCKED')
        self.model=os.environ.get('OPENAI_MODEL')
        if not self.model:raise RuntimeError('Set OPENAI_MODEL to a vision/tool-capable model available to your account')
        from openai import OpenAI
        self.client=OpenAI(timeout=30,max_retries=1);self.goal=goal;self.trace=[]

    def choose(self,snapshot):
        prompt=('You supervise a SIMULATED dual-arm food-cutting task. Choose exactly one skill from allowed_skills. '
                'Sequence: observe, stabilize, align, cut, retract, verify, release. '
                'After an incomplete verification, you may observe and repeat at most twice. '
                'If PAUSED and recover is allowed (vision loss or slip), you may recover, then align and cut again. After a collision or overload only abort is allowed. Never bypass the allowed list. '
                'verify uses the verification_mode in the snapshot: vision_probe (RGB-D drag probe, no simulator truth) or oracle_graph (development mode). '
                'Do not output code or coordinates. Goal: '+self.goal)
        response=self.client.responses.create(model=self.model,instructions=prompt,
                     input=json.dumps(snapshot),tools=[TOOL],tool_choice={'type':'function','name':'execute_skill'},
                     parallel_tool_calls=False)
        calls=[o for o in response.output if getattr(o,'type',None)=='function_call']
        if len(calls)!=1 or calls[0].name!='execute_skill':raise ValueError('Expected exactly one execute_skill call')
        payload=json.loads(calls[0].arguments)
        choice=validate_choice(payload,snapshot['allowed_skills'])
        self.trace.append({'model':self.model,'response_id':response.id,'choice':choice})
        return choice
