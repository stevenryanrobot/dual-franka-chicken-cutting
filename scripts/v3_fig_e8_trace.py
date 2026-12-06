"""E8: one page excerpt of a real GPT tool-call record (gpt_trace.json + result.json of one
AG trial). Nothing is edited: every row is one entry of gpt_trace.json 'calls' in order.

  .venv/bin/python scripts/v3_fig_e8_trace.py --trial evidence/v3/formal/S2/AG/<kind>/seed_<s> [--lang en]
        [--tr <translations.json>] [--why "selection rule text"]

The model writes its 'reason' in Chinese (the prompt is Chinese). In English mode the page
shows an English translation from --tr (JSON {"goal": "...", "reasons": {"<row #>": "..."}},
written by cut_w3 and marked as a translation) with the original Chinese under it; rows
without a translation show the original only. Also writes a Markdown version next to the figure.
"""
import argparse,json,sys,textwrap
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import v3_fig_common as FC
from v3_fig_common import setup_font,save,INK,MUTED,GRID,C,L,kname

ROOT=Path(__file__).resolve().parents[1]

def wrap(s,n):return '\n'.join(textwrap.wrap(s,n)) if s else ''
def wrap_cjk(s,n):return '\n'.join(s[i:i+n] for i in range(0,len(s),n)) if s else ''

def rows_of(tr,res):
    ev={(round(e['sim_time_start'],2),e['skill']):e for e in (res.get('skills') or [])};out=[];k=0
    for c in tr['calls']:
        if c.get('kind')!='decision':
            out.append({'k':'','t':c.get('sim_time'),'state':'','skill':L('API 错误 ','API error ')+str(c.get('error_type')),'reason':'','lat':c.get('latency_s') or 0,'outcome':L('重试','retry'),'illegal':False});continue
        k+=1;e=ev.get((round(c['sim_time'] or 0,2),c['skill']))
        cp='' if c.get('cut_position') is None else f" ({c['cut_position']:.3f})"
        oc=(L('被执行器拒绝：','rejected by executor: ')+str(c['rejection'])[:70]) if c.get('illegal') else (f"{e['status']}: "+(('… → '+e['detail'].split('->')[-1].strip()) if '->' in e['detail'] and len(e['detail'])>90 else e['detail']) if e else '')
        out.append({'k':k,'t':c['sim_time'],'state':c['state'],'allowed':c.get('allowed_skills'),'skill':c['skill']+cp,'reason':c.get('reason') or '',
                    'lat':c['latency_s'],'outcome':oc,'illegal':bool(c.get('illegal'))})
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--trial',required=True);ap.add_argument('--lang',default='zh');ap.add_argument('--en',action='store_true')
    ap.add_argument('--tr',default=None);ap.add_argument('--name',default='E8_gpt_trace');ap.add_argument('--tag',default='');ap.add_argument('--why',default='');ap.add_argument('--figdir',default=None);ap.add_argument('--max-rows',type=int,default=22)
    a=ap.parse_args();FC.set_lang();setup_font()
    if a.figdir:FC.FIGS=Path(a.figdir)
    d=Path(a.trial);tr=json.loads((d/'gpt_trace.json').read_text());res=json.loads((d/'result.json').read_text())
    T=json.loads(Path(a.tr).read_text()) if a.tr and FC.LANG=='en' else {}
    rows=rows_of(tr,res);shown=rows if len(rows)<=a.max_rows else rows[:a.max_rows-4]+[None]+rows[-3:]
    g=res.get('gpt') or {};e=res.get('eval') or {}
    try:rel=d.resolve().relative_to(ROOT)
    except ValueError:rel=d
    kind=res.get('scenario_kind') or res.get('instruction_id')
    # ---- figure
    LH=.2         # inches per text line
    def cells(r):
        en=T.get('reasons',{}).get(str(r['k'])) if FC.LANG=='en' else None
        rs=(wrap(en,72),wrap_cjk(r['reason'],52)) if en else (wrap_cjk(r['reason'],40),'')
        oc=(wrap(r['outcome'],34) if FC.LANG=='en' else wrap_cjk(r['outcome'],22)).split('\n')
        oc='\n'.join(oc[:3])+('…' if len(oc)>3 else '')
        n=max(1,rs[0].count('\n')+1+(rs[1].count('\n')+1 if rs[1] else 0),oc.count('\n')+1)
        return rs,oc,n
    rh=[.35 if r is None else cells(r)[2]*LH+.14 for r in shown]
    H=2.75+sum(rh);fig=plt.figure(figsize=(17,H));fig.patch.set_facecolor('white')
    def ty(y):return 1-y/H
    fig.text(.012,ty(.25),L('GPT 工具调用记录节选（真实 API 调用，未改动）','GPT tool-call trace excerpt (real API calls, unedited)')+(f'  —  {a.tag}' if a.tag else ''),fontsize=17,fontweight='bold',color=INK,va='top')
    goal=tr.get('goal','');goal_en=T.get('goal')
    info=[f"{res.get('suite')} / {kname(kind)} / seed {res.get('seed')}   ·   model {tr.get('model')}   ·   "
          +L(f"调用 {g.get('calls')} 次，GPT 等待 {g.get('latency_s_total',0):.1f} s（任务时间的 {100*(g.get('latency_frac_of_task') or 0):.0f}%），费用 ${g.get('cost_usd_est',0):.3f}，非法选择 {g.get('illegal_choices')}",
             f"{g.get('calls')} calls, GPT wait {g.get('latency_s_total',0):.1f} s ({100*(g.get('latency_frac_of_task') or 0):.0f}% of task time), "+(f"cost ${g.get('cost_usd_est',0):.3f}" if g.get('price_verified') else f"tokens in/out {g.get('input_tokens')}/{g.get('output_tokens')} (price not verified)")+f", illegal choices {g.get('illegal_choices')}"),
          L('指令（原文）：','instruction (original): ')+goal+(f'   →   "{goal_en}" (translated)' if goal_en else ''),
          L(f"结果（统一评估器）：{'成功' if res.get('success') else '失败'}；有效块 {e.get('valid_pieces')}/{e.get('target_pieces')}，额外肉条 {e.get('extra_strips')}，失败原因 {res.get('failure_reason')}",
            f"outcome (unified evaluator): {'success' if res.get('success') else 'failure'}; valid pieces {e.get('valid_pieces')}/{e.get('target_pieces')}, extra strips {e.get('extra_strips')}, failure reason {res.get('failure_reason')}")]
    if a.why:info.append(L('为什么选这个 trial：','why this trial: ')+a.why)
    for i,s in enumerate(info):fig.text(.012,ty(.78+.3*i),s,fontsize=10.5,color=INK if i<3 else MUTED,va='top')
    X=[.012,.035,.09,.2,.33,.735,.78];hdr=['#',L('仿真 t (s)','sim t (s)'),L('状态','state'),L('选择的技能 (cut_position)','chosen skill (cut_position)'),
                                         L('模型给出的理由','model\'s stated reason'+(' (translated; original below)' if T else '')),L('延迟 s','latency s'),L('技能执行结果','skill outcome')]
    y=.78+.3*len(info)+.15
    for x,h in zip(X,hdr):fig.text(x,ty(y),h,fontsize=10.5,fontweight='bold',color=INK,va='top')
    y+=.3;fig.add_artist(plt.Line2D([.01,.99],[ty(y-.05)]*2,color=INK,lw=1))
    for r,h in zip(shown,rh):
        if r is None:
            fig.text(.33,ty(y+.05),L(f'…（中间 {len(rows)-len(shown)+1} 行省略，见源文件）…',f'… ({len(rows)-len(shown)+1} rows omitted here; see the source file) …'),fontsize=10,color=MUTED,va='top',style='italic');y+=h;continue
        col=C['AG'] if not r['illegal'] else '#c0392b'
        fig.text(X[0],ty(y),str(r['k']),fontsize=10,color=MUTED,va='top')
        fig.text(X[1],ty(y),'' if r['t'] is None else f"{r['t']:.1f}",fontsize=10,color=INK,va='top')
        fig.text(X[2],ty(y),r['state'],fontsize=9,color=MUTED,va='top')
        fig.text(X[3],ty(y),r['skill'],fontsize=10.5,color=col,fontweight='bold',va='top')
        (r1,r2),oc,n=cells(r)
        fig.text(X[4],ty(y),r1,fontsize=9.6,color=INK,va='top',linespacing=1.25)
        if r2:fig.text(X[4],ty(y+LH*(r1.count('\n')+1)),r2,fontsize=8.3,color=MUTED,va='top',linespacing=1.25)
        fig.text(X[5],ty(y),f"{r['lat']:.2f}",fontsize=10,color=INK,va='top')
        fig.text(X[6],ty(y),oc,fontsize=8.8,color=MUTED,va='top',linespacing=1.25)
        y+=h;fig.add_artist(plt.Line2D([.01,.99],[ty(y-.07)]*2,color=GRID,lw=.8))
    fig.text(.995,ty(H-.08),L('源文件：','source: ')+f'{rel}/gpt_trace.json, result.json'+
             (('; English reasons are TRANSLATED from the model\'s Chinese text by cut_w3 (original Chinese in grey)') if T else L('；理由为模型原话','; reasons are the model\'s original text')),ha='right',fontsize=8.5,color=MUTED,va='bottom')
    print([str(p) for p in save(fig,a.name)][0])
    # ---- markdown version (same rows)
    md=[f"# {L('GPT 工具调用记录节选','GPT tool-call trace excerpt')} — {res.get('suite')} / {kind} / seed {res.get('seed')}",'']+[f'- {s}' for s in info]+[f'- source: `{rel}/gpt_trace.json` (unedited)','',
        '| # | sim t (s) | state | skill | reason | latency s | outcome |','|---|---|---|---|---|---|---|']
    for r in rows:
        en=T.get('reasons',{}).get(str(r['k']))
        rs=(f"{en} (translated) <br>*{r['reason']}*" if en else r['reason']).replace('|','/')
        md.append(f"| {r['k']} | {'' if r['t'] is None else f'{r[chr(116)]:.2f}'} | {r['state']} | {r['skill']} | {rs} | {r['lat']:.2f} | {r['outcome'].replace('|','/')} |")
    out=(FC.FIGS/'en' if FC.LANG=='en' else FC.FIGS)/f'{a.name}.md';out.write_text('\n'.join(md)+'\n');print(out)

if __name__=='__main__':main()
