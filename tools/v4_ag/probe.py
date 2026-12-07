"""One OpenAI credit probe (tiny request to gpt-6-astra), as workers/v3/full/w1_work/probe_credit.sh.

Prints exactly one line:  OK | 429 <code> | ERR <ExceptionType>   (never the key, never request headers).
The key must already be in the environment (credit_watchdog.sh / run_ag_r2.sh source ~/.config/openai.env in a subshell).
Mock (dry run): AG_MOCK_PROBE=<file> -> pops and prints the first line of that file; openai is not imported, no request.
Probes are NOT written to the GPT ledger (the round-2 cap counts trial requests only).
"""
import os,sys

def mock(path):
    lines=open(path).read().splitlines()
    out=lines[0] if lines else 'ERR MockEmpty'
    open(path,'w').write('\n'.join(lines[1:])+('\n' if lines[1:] else ''))
    return out

def real():
    try:import openai
    except Exception as e:return f'ERR {type(e).__name__}'
    if not os.environ.get('OPENAI_API_KEY'):return 'ERR NoKeyInEnv'
    try:
        openai.OpenAI(max_retries=0,timeout=60).responses.create(model='gpt-6-astra',input='Reply with OK.',max_output_tokens=16)
        return 'OK'
    except openai.RateLimitError as e:
        b=getattr(e,'body',None) or {}
        code=b.get('code') if isinstance(b,dict) else None
        if code is None and isinstance(b,dict) and isinstance(b.get('error'),dict):code=b['error'].get('code')
        return f'429 {code}'
    except Exception as e:return f'ERR {type(e).__name__}'

if __name__=='__main__':
    m=os.environ.get('AG_MOCK_PROBE')
    print(mock(m) if m else real(),flush=True)
