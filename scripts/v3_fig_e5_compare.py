"""E5: method comparison from the formal results (V3_DESIGN §3; cut_w3 brief item 4).

Reads evidence/v3/aggregate/summary.json (scripts/v3_aggregate.py) for rates and the formal
tree (evidence/v3/formal) for per-trial distributions. Four figures, one statement each:
  E5a_S1_success        S1 success rate per method, Wilson 95% interval, k/n (and "n of E" while in progress)
  E5b_S2_by_category    S2 success k/n per disturbance class x method (grid), plus pooled S2 with interval
  E5c_S3_capability     S3 capability table (new natural-language instructions), not averaged
  E5d_efficiency        task time (sim + GPT wait), peak knife force, decision overhead per method

  .venv/bin/python scripts/v3_fig_e5_compare.py [--lang en] [--agg DIR] [--root DIR] [--figdir DIR]

Every number is read from those files. The headline under each title is either the text in
<agg>/e5_conclusions.json (written by a person after reading the numbers, key = figure name,
value = {"zh":..,"en":..}) or, if absent, a mechanical statement of the numbers. Cells without
trials are drawn as "not run"; incomplete cells show n of expected.
"""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.transforms import blended_transform_factory
import v3_fig_common as FC
from v3_fig_common import setup_font,save,check_text_overlap,INK,MUTED,GRID,C,L,mname,kname,METHODS
import v3_aggregate as AGG

ROOT=Path(__file__).resolve().parents[1]
S2K=('slip_push_weak','slip_push_strong','lens_occlusion','lateral_offset','shape_ood','stiffness_ood','push_occlusion_sync','bump_after_cut')
S3K=('I1_three_pieces','I2_cut_at_third','I3_trim_tip_then_halve')
GOAL_EN={'I1_three_pieces':'"Cut the chicken breast into three pieces (two cuts)"',
         'I2_cut_at_third':'"Make one cut at 1/3 of the length from the left end"',
         'I3_trim_tip_then_halve':'"First trim off the thin end (about 1/5 at the tip), then cut it in half"'}

def api(g):return (g or {}).get('failure_reasons',{}).get('API_ERROR',0)
API_NOTE=('成功率按"有效 trial"口径（DEVIATIONS D1）：AG 的 API_ERROR trial（OpenAI 账户额度用完，02:21 起所有请求 429，GPT 未作任何决策）不进分母，单列为 +N；\n按预注册计为失败的口径：AG 格中"全部 k/n"，及 summary.md。',
          'Success rates use valid trials only (DEVIATIONS D1): AG trials that ended in API_ERROR (OpenAI account out of credits, every request 429 from 02:21 EST;\nGPT made no decision) are left out of n and listed as +N. All-trials basis (API_ERROR = failure, as preregistered): "all trials k/n" in the AG cells and summary.md.')
def V(g):
    """valid-trial basis (DEVIATIONS D1): k, n_valid, (lo, hi), n_api"""
    na=g.get('api_error_trials',api(g));nv=g.get('valid_n',g['n']-na);kv=g.get('valid_successes',g['successes'])
    lo,hi=g.get('valid_wilson95') or (None,None)
    if lo is None and nv:lo,hi=AGG.wilson(kv,nv)
    return kv,nv,(lo,hi),na
HOLD=Path.home()/'Documents/chicken_cutting/v3_jobs/state'
def stopped(g):
    """cell incomplete because its runner job is on hold after the credit outage (D1), i.e. not running"""
    k=g.get('_key','').split('/')
    return g.get('complete') is False and len(k)==3 and k[1]=='AG' and (HOLD/f'w1_{k[0]}_AG.hold').exists()
def prog_txt(g):
    return L(f'已停（额度）{g["n"]}/{g["expected"]}',f'stopped (credit) {g["n"]}/{g["expected"]}') if stopped(g) else L('进行中 ','in progress ')+f"{g['n']}/{g['expected']}"
def pct(x):return f'{100*x:.0f}%'
def rate_txt(g):
    lo,hi=g['wilson95'];return f"{g['successes']}/{g['n']} ({pct(g['success_rate'])}; 95% CI {pct(lo)}–{pct(hi)})"
def n_txt(g):
    e=g.get('expected')
    if e is None or g['n']>=e:return f"n={V(g)[1]}"
    return L(f'已停：API 额度耗尽（已跑 {g["n"]}/{e}）',f'stopped: API credit exhausted ({g["n"]} of {e} run)') if stopped(g) else L(f'进行中：{g["n"]}/{e}',f'in progress: {g["n"]} of {e}')

def header(fig,title,sub,concl):
    fig.text(.012,.975,title,fontsize=16,fontweight='bold',color=INK,va='top')
    if concl:fig.text(.012,.915,concl,fontsize=12.5,color='#9b2c2c',va='top')
    fig.text(.012,.865 if concl else .915,sub,fontsize=10.5,color=MUTED,va='top')

def footer(fig,agg,summary):
    fig.text(.995,.008,L('数据：','data: ')+f"{Path(agg).name}/summary.json ({summary['trials_found']} "+L('个已完成 trial；','completed trials; ')
             +f"{len(summary['in_progress_or_unreadable'])} "+L('个中断运行无结果，.tmp）','interrupted runs without result, .tmp)'),ha='right',va='bottom',fontsize=8.5,color=MUTED)

def conclusion(cfile,name,auto):
    if cfile.exists():
        c=json.loads(cfile.read_text()).get(name)
        if c:return c['en' if FC.LANG=='en' else 'zh']
    return auto

# ----------------------------------------------------------------------------- E5a
def fig_s1(S,agg,cfile):
    G=S['groups'];rows=[m for m in METHODS]
    fig=plt.figure(figsize=(11,5.4));fig.patch.set_facecolor('white')
    ax=fig.add_axes([.22,.22,.45,.53])
    auto=[]
    for i,m in enumerate(rows):
        g=G.get(f'S1/{m}/normal');y=len(rows)-1-i
        if not g or not g['n']:
            ax.text(.02,y,L('尚未运行','not run yet'),va='center',fontsize=11,color=MUTED,style='italic');continue
        k,nv,(lo,hi),na=V(g)
        if not nv:
            ax.text(.02,y,L(f'没有有效 trial（N=0）：已跑的 {na} 个全是 API_ERROR；全部 trial 口径 0/{g["n"]}；之后停止（API 额度耗尽）',f'no valid trial (N = 0): all {na} trials run ended in API_ERROR; all trials: 0/{g["n"]}; then stopped (API credit exhausted)'),va='center',fontsize=10.5,color='#b03a2e',style='italic')
            auto.append(f"{m} no valid trial");continue
        r=k/nv
        ax.barh(y,r,height=.56,color=C[m],alpha=.85,zorder=2)
        ax.plot([lo,hi],[y,y],color=INK,lw=1.8,zorder=3);ax.plot([lo,lo],[y-.12,y+.12],color=INK,lw=1.8);ax.plot([hi,hi],[y-.12,y+.12],color=INK,lw=1.8)
        tr=blended_transform_factory(ax.transAxes,ax.transData)
        ax.text(1.03,y+.12,f"{k}/{nv}  ({pct(r)})",transform=tr,va='center',fontsize=12,fontweight='bold',color=INK,clip_on=False)
        ax.text(1.03,y-.22,f"CI {pct(lo)}–{pct(hi)} · {n_txt(g)}",transform=tr,va='center',fontsize=9.5,color=MUTED,clip_on=False)
        if na:ax.text(1.03,y-.48,L(f'+{na} 个 API_ERROR 未计入；全部 trial 口径 {g["successes"]}/{g["n"]}',f'+{na} API_ERROR not counted; all trials: {g["successes"]}/{g["n"]}'),transform=tr,va='center',fontsize=9,color='#b03a2e',clip_on=False)
        auto.append(f"{m} {k}/{nv}")
    ax.set_yticks(range(len(rows)));ax.set_yticklabels([mname(m) for m in rows[::-1]],fontsize=12)
    for t,m in zip(ax.get_yticklabels(),rows[::-1]):t.set_color(C[m])
    ax.set_xlim(0,1);ax.set_ylim(-.6,len(rows)-.4);ax.set_xticks(np.linspace(0,1,6));ax.set_xticklabels([pct(x) for x in np.linspace(0,1,6)])
    ax.grid(axis='x',color=GRID,zorder=0);ax.set_xlabel(L('成功率（统一评估器；误差线 = Wilson 95% 区间）','success rate (unified evaluator; bars = Wilson 95% interval)'),fontsize=10.5)
    header(fig,L('S1 标准场景：两半切割成功率','S1 nominal scenes: halving success rate'),
           L('成功 = 断裂图 2 块各 ≥15% 质量、无额外肉条、切线误差 ≤8 mm，且方法没有失败/看门狗。','success = link graph gives 2 pieces ≥15% mass each, no extra strip, cut-line error ≤8 mm, and no method failure / watchdog stop.'),
           conclusion(cfile,'E5a_S1_success',L('结果：','Result: ')+', '.join(auto)))
    if any(api(v) for v in S['groups'].values()):fig.text(.012,.04,L(*API_NOTE),fontsize=9,color='#b03a2e')
    footer(fig,agg,S);return fig

# ----------------------------------------------------------------------------- grid helper (E5b / E5c)
def grid(ax,rows,cols,cell,row_labels,col_labels,note_rows=()):
    nr,nc=len(rows),len(cols);cmap=plt.cm.Greens
    for i,r in enumerate(rows):
        for j,c in enumerate(cols):
            k,n,sub=cell(r,c);y=nr-1-i
            if n:
                fc=cmap(.15+.65*k/n)
                ax.add_patch(Rectangle((j,y),1,1,fc=fc,ec='white',lw=2))
                two=bool(sub) and '\n' in sub
                ax.text(j+.5,y+(.7 if two else .6),f'{k}/{n}',ha='center',va='center',fontsize=14,fontweight='bold',color='white' if k/n>.6 else INK)
                if sub:ax.text(j+.5,y+(.3 if two else .24),sub,linespacing=1.15,ha='center',va='center',fontsize=8.2 if two else 8.6,color='white' if k/n>.6 else MUTED)
            else:
                ax.add_patch(Rectangle((j,y),1,1,fc='#f4f5f7',ec='white',lw=2))
                ax.text(j+.5,y+.5,sub or L('未运行','not run'),ha='center',va='center',fontsize=9.5,color=MUTED,style='italic')
    ax.set_xlim(0,nc);ax.set_ylim(0,nr);ax.set_xticks(np.arange(nc)+.5);ax.set_yticks(np.arange(nr)+.5)
    ax.set_xticklabels(col_labels,fontsize=11.5);ax.set_yticklabels(row_labels[::-1],fontsize=11)
    for t,c in zip(ax.get_xticklabels(),cols):t.set_color(C.get(c,INK));t.set_fontweight('bold')
    ax.xaxis.tick_top();ax.tick_params(length=0)
    for s in ax.spines.values():s.set_visible(False)

# ----------------------------------------------------------------------------- E5b
def fig_s2(S,agg,cfile):
    G=S['groups']
    def cell(r,m):
        if r=='ALL':
            g=G.get(f'S2/{m}/ALL')
            if not g or not g['n']:return 0,0,None
            k,nv,(lo,hi),na=V(g)
            if not nv:return 0,0,f"{na} API_ERROR"
            if na:return k,nv,f"CI {pct(lo)}–{pct(hi)} · +{na} API_ERROR\n"+L('全部 trial ','all trials ')+f"{g['successes']}/{g['n']}"
            return k,nv,f"CI {pct(lo)}–{pct(hi)}"+('' if g.get('complete') in (None,True) else '\n'+prog_txt(g))
        g=G.get(f'S2/{m}/{r}')
        if not g or not g['n']:return 0,0,None
        k,nv,_,na=V(g)
        sub=[] if g.get('complete') in (None,True) else [prog_txt(g)]
        if na:sub.append(f"+{na} API_ERROR")
        return k,nv,'\n'.join(sub) or None
    rows=list(S2K)+['ALL']
    fig=plt.figure(figsize=(11,8.2));fig.patch.set_facecolor('white')
    ax=fig.add_axes([.27,.1,.62,.66])
    grid(ax,rows,METHODS,cell,[kname(k) for k in S2K]+[L('S2 合计','all S2 pooled')],[mname(m) for m in METHODS])
    ax.axhline(1,color=INK,lw=1.2)
    auto=[]
    for m in METHODS:
        g=G.get(f'S2/{m}/ALL')
        if g and g['n']:k,nv,_,na=V(g);auto.append(f"{m} {k}/{nv}"+(f" (+{na} API_ERROR)" if na else ''))
    header(fig,L('S2 扰动 / 分布外场景：按类别的成功次数','S2 disturbed / out-of-distribution scenes: successes per class'),
           L('"已停（额度）r/5"：AG 跑了 r 个种子后因 API 额度耗尽停止。每格 = 成功次数 / 有效 trial（每类预注册 5 个种子）；颜色深浅 = 成功比例；最后一行合并 8 类并给 Wilson 95% 区间。n=5 的单格区间很宽，只看大的差别。',
             'cell = successes / valid trials (5 preregistered seeds per class); shade = success fraction; last row pools the 8 classes with a Wilson 95% interval.\nWith n = 5 per cell only large differences are meaningful. "stopped (credit) r/5": AG runs stopped after r of 5 seeds (API credit exhausted).'),
           conclusion(cfile,'E5b_S2_by_category',L('合计：','Pooled: ')+', '.join(auto)))
    if any(api(v) for v in S['groups'].values()):fig.text(.012,.04,L(*API_NOTE),fontsize=9,color='#b03a2e')
    footer(fig,agg,S);return fig

# ----------------------------------------------------------------------------- E5c
def fig_s3(S,agg,cfile):
    s3=S.get('s3_capability',{})
    def cell(r,m):
        d=s3.get(r,{}).get(m)
        if not d:return 0,0,None
        note=d.get('note');note={'需改规则':'needs new rules','需重录演示':'needs new demonstrations'}.get(note,note) if FC.LANG=='en' else note
        sub=[];g_=S['groups'].get(f'S3/{m}/{r}') or {}
        if g_.get('complete') is False:sub.append(prog_txt(g_))
        if d['successes']==0 and note:sub.append(note)
        a_=(S['groups'].get(f'S3/{m}/{r}') or {}).get('failure_reasons',{}).get('API_ERROR',0)
        if a_:sub.append(f'+{a_} API_ERROR · '+L('全部 ','all ')+f"{d['successes']}/{d['n']}")
        return d['successes'],d['n']-a_,'\n'.join(sub) or None
    fig=plt.figure(figsize=(12.5,5.6));fig.patch.set_facecolor('white')
    ax=fig.add_axes([.42,.13,.52,.55])
    labels=[kname(k)+'\n'+(GOAL_EN[k] if FC.LANG=='en' else '') for k in S3K]
    grid(ax,list(S3K),METHODS,cell,labels,[mname(m) for m in METHODS])
    for t in ax.get_yticklabels():t.set_fontsize(10.5)
    auto=[]
    for m in METHODS:
        k=sum(s3.get(i,{}).get(m,{}).get('successes',0) for i in S3K);n=sum(s3.get(i,{}).get(m,{}).get('n',0)-s3.get(i,{}).get(m,{}).get('api_error_trials',0) for i in S3K)
        na=sum(s3.get(i,{}).get(m,{}).get('api_error_trials',0) for i in S3K)
        if n:auto.append(f'{m} {k}/{n}'+(f' (+{na} API_ERROR)' if na else ''))
    header(fig,L('S3 新自然语言指令：能力覆盖（不并入成功率均值）','S3 new natural-language instructions: capability coverage (not averaged)'),
           L('指令原文（中文）原样交给规划器；状态机与 DP 没有为这些指令改规则或重录演示。AG 每条指令 10 个种子，SM/DP 各 3 个。',
             'Instruction text (given to the planner verbatim in Chinese; English translation shown). SM and DP were not given new rules or demonstrations.\nAG: 10 seeds per instruction; SM / DP: 3 seeds each.'),
           conclusion(cfile,'E5c_S3_capability',L('合计：','Totals: ')+', '.join(auto)))
    if any(api(v) for v in S['groups'].values()):fig.text(.012,.04,L(*API_NOTE),fontsize=9,color='#b03a2e')
    footer(fig,agg,S);return fig

# ----------------------------------------------------------------------------- E5d
def fig_eff(S,rows,agg,cfile):
    fig=plt.figure(figsize=(15,6.2));fig.patch.set_facecolor('white')
    a1=fig.add_axes([.14,.2,.3,.53]);a2=fig.add_axes([.48,.2,.2,.53]);a3=fig.add_axes([.72,.2,.27,.53]);a3.axis('off')
    rng=np.random.default_rng(0);present=[m for m in METHODS if any(r['_method']==m and r['_suite'] in ('S1','S2') for r in rows)]
    auto=[]
    for i,m in enumerate(present):
        y=len(present)-1-i;rs=[r for r in rows if r['_method']==m and r['_suite'] in ('S1','S2') and r.get('success')]
        if not rs:
            a1.text(2,y,L('无成功 trial','no successful trial'),va='center',fontsize=10,color=MUTED,style='italic');continue
        sim=np.array([r['sim_seconds'] for r in rs]);task=np.array([r.get('task_seconds',r['sim_seconds']) for r in rs])
        a1.barh(y,np.median(sim),height=.55,color=C[m],alpha=.85,zorder=2)
        if m=='AG':
            a1.barh(y,np.median(task)-np.median(sim),left=np.median(sim),height=.55,color=C[m],alpha=.35,hatch='//',ec='white',zorder=2)
        a1.scatter(task,y+rng.uniform(-.22,.22,len(task)),s=10,color=INK,alpha=.45,zorder=4,lw=0)
        a1.text(max(task.max(),np.median(task))+3,y,f'{np.median(task):.0f} s',va='center',fontsize=10.5,color=INK)
        auto.append(f'{m} {np.median(task):.0f} s')
    a1.set_yticks(range(len(present)));a1.set_yticklabels([mname(m) for m in present[::-1]],fontsize=11.5)
    for t,m in zip(a1.get_yticklabels(),present[::-1]):t.set_color(C[m])
    a1.set_xlabel(L('任务时间 s（成功 trial，S1+S2；柱 = 中位数，点 = 每个 trial）','task time s (successful S1+S2 trials; bar = median, dots = trials)'),fontsize=10)
    a1.set_xlim(left=0);a1.grid(axis='x',color=GRID,zorder=0);a1.set_ylim(-.6,len(present)-.4)
    if 'AG' in present:
        from matplotlib.patches import Patch
        a1.legend(handles=[Patch(fc=C['AG'],alpha=.85,label=L('仿真时间','simulated time')),Patch(fc=C['AG'],alpha=.35,hatch='//',ec='white',label=L('GPT 等待（仿真暂停）','GPT wait (simulation paused)'))],
                  loc='upper center',bbox_to_anchor=(.5,-.17),ncol=2,fontsize=9,frameon=False)
    a1.set_title(L('完成时间','Time to complete'),fontsize=12.5,loc='left',color=INK)
    # peak knife force, all S1+S2 trials
    for i,m in enumerate(present):
        y=len(present)-1-i;v=np.array([AGG.peak_force(r) for r in rows if r['_method']==m and r['_suite'] in ('S1','S2') and AGG.peak_force(r) is not None],float)
        if not len(v):continue
        a2.scatter(v,y+rng.uniform(-.22,.22,len(v)),s=10,color=C[m],alpha=.6,lw=0,zorder=3)
        a2.plot([np.median(v)]*2,[y-.3,y+.3],color=INK,lw=2.2,zorder=4)
    a2.set_yticks(range(len(present)));a2.set_yticklabels([]);a2.set_ylim(-.6,len(present)-.4);a2.set_xlim(left=0);a2.grid(axis='x',color=GRID,zorder=0)
    a2.set_xlabel(L('峰值刀力 N（全部 S1+S2 trial；竖线 = 中位数）','peak knife force N (all S1+S2 trials; line = median)'),fontsize=10)
    a2.set_title(L('刀力','Knife force'),fontsize=12.5,loc='left',color=INK)
    # decision overhead table
    G=S['groups'];lines=[(L('决策开销（S1+S2）','Decision overhead (S1+S2)'),INK,'bold')]
    for suite in ('S1','S2'):
        g=G.get(f'{suite}/AG/ALL',{}).get('gpt')
        if g and not g['trials']:
            lines.append((f'AG {suite}: '+L(f"无有效 trial（{g['api_error_trials']} 个 API_ERROR）",f"no valid trial ({g['api_error_trials']} API_ERROR)"),C['AG'],'normal'));continue
        if g:
            lines+=[(f'AG {suite}: '+L(f"GPT 调用 {g['calls']['median']:.0f} 次/任务（中位）",f"{g['calls']['median']:.0f} GPT calls/task (median)"),C['AG'],'normal'),
                    ('   '+L(f"等待 {g['latency_s_total']['median']:.1f} s/任务 = 任务时间 {pct(g['latency_frac_of_task']['median'])}",f"wait {g['latency_s_total']['median']:.1f} s/task = {pct(g['latency_frac_of_task']['median'])} of task time"),C['AG'],'normal'),
                    ('   '+L(f"费用 ${g['cost_usd_per_task']['median']:.3f}/任务；非法选择 {g['illegal_choices_total']}；有效 {g['trials']} 个（另 {g['api_error_trials']} 个 API_ERROR）",f"cost ${g['cost_usd_per_task']['median']:.3f}/task; illegal choices {g['illegal_choices_total']}; {g['trials']} valid (+{g['api_error_trials']} API_ERROR)"),C['AG'],'normal')]
    lines.append(('SM: '+L('规则决策，耗时可忽略','rule decisions, negligible time'),C['SM'],'normal'))
    for m in ('DPstate','DPimage'):
        ds=[G[k]['dp'] for k in (f'S1/{m}/ALL',f'S2/{m}/ALL') if k in G and 'dp' in G[k]]
        if ds:
            d=ds[0];lines.append((f'{m}: '+L(f"推理 {d['latency_ms_mean']['median']:.0f} ms/次（p95 最大 {d['latency_ms_p95']['max']:.0f} ms），10 Hz 运行",
                                             f"inference {d['latency_ms_mean']['median']:.0f} ms (p95 max {d['latency_ms_p95']['max']:.0f} ms); runs at 10 Hz"),C[m],'normal'))
    for k,(t,c,w) in enumerate(lines):a3.text(0,1-k*.085,t,transform=a3.transAxes,fontsize=10.5,color=c,fontweight=w,va='top')
    header(fig,L('效率：完成时间、刀力与决策开销','Efficiency: time to complete, knife force and decision overhead'),
           L('AG 的任务时间 = 仿真时间 + GPT 等待（等待时仿真暂停，计入任务时间）。','AG task time = simulated time + GPT wait (the simulation pauses during the wait; the wait counts as task time).'),
           conclusion(cfile,'E5d_efficiency',L('任务时间中位数：','Median task time: ')+', '.join(auto)))
    pass   # E5d shows no success rates; the overhead table states valid / API_ERROR counts
    footer(fig,agg,S);return fig

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--lang',default='zh');ap.add_argument('--en',action='store_true')
    ap.add_argument('--agg',default=str(ROOT/'evidence/v3/aggregate'));ap.add_argument('--root',default=str(ROOT/'evidence/v3/formal'))
    ap.add_argument('--figdir',default=None,help='override output dir (testing)');a=ap.parse_args()
    FC.set_lang();setup_font()
    if a.figdir:FC.FIGS=Path(a.figdir)
    S=json.loads((Path(a.agg)/'summary.json').read_text())
    for k_,g_ in S['groups'].items():g_['_key']=k_
    rows,_=AGG.load(a.root);cfile=Path(a.agg)/'e5_conclusions.json'
    for name,fig in (('E5a_S1_success',fig_s1(S,a.agg,cfile)),('E5b_S2_by_category',fig_s2(S,a.agg,cfile)),
                     ('E5c_S3_capability',fig_s3(S,a.agg,cfile)),('E5d_efficiency',fig_eff(S,rows,a.agg,cfile))):
        print(name,'overlaps:',check_text_overlap(fig));print(' ',[str(p) for p in save(fig,name)][0])

if __name__=='__main__':main()
