"""E6: failure gallery from the formal results - for each method, its most common failure
category, shown with one representative trial: final overview frame, knife / hold force
curve with skill bands, and the failure reason copied from result.json.

Selection rule (fixed, no picking): category = failure_reason up to the first ':' or ';'
(as in scripts/v3_aggregate.py), most common among the method's failed S1+S2 trials
(S3 if it has no S1/S2 failure); ties -> alphabetical. Representative = first trial of that
category in path order (suite, class, seed). The text says "k of m failures".

  .venv/bin/python scripts/v3_fig_e6_failures.py [--lang en] [--root DIR] [--figdir DIR]
"""
import argparse,csv,gzip,json,subprocess,sys,textwrap
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image
import io
import v3_fig_common as FC
from v3_fig_common import setup_font,save,check_text_overlap,INK,MUTED,GRID,C,L,mname,kname,METHODS,PHASE_COLORS,phase_label
import v3_aggregate as AGG

ROOT=Path(__file__).resolve().parents[1]
EXPLAIN={  # plain-language gloss of the category (the exact reason string is printed below it)
 'END_FLAG':('策略发出结束标志，但肉没有切开','the policy raised its end flag before the meat was separated'),
 'TIMEOUT':('120 s 内没有结束','did not finish within the 120 s limit'),
 'EPISODE_TIMEOUT':('超过回合时间上限','episode time limit reached'),
 'TISSUE_SLIP':('切割中鸡胸滑移超过 12 mm，看门狗停止','the meat slipped >12 mm during the cut; the watchdog stopped the task'),
 'EVAL_FAILED_AFTER_METHOD_COMPLETE':('方法认为完成，但统一评估器判失败','the method reported completion but the unified evaluator did not count it as a success'),
 'RELEASED_UNVERIFIED':('未验证分离就释放','released without a positive separation check'),
 'METHOD_ABORTED':('方法主动中止','the method aborted'),
 'MAX_AGENT_STEPS':('技能步数用完','ran out of skill steps'),
 'KNIFE_OVERLOAD':('刀力超限，看门狗停止','knife force limit exceeded (watchdog stop)'),
 'HOLD_OVERLOAD':('压持力超限，看门狗停止','hold force limit exceeded (watchdog stop)'),
 'LATERAL_DEVIATION':('刀横向偏离过大，看门狗停止','knife deviated laterally too far (watchdog stop)'),
 'JOINT_LIMIT':('关节限位，看门狗停止','joint limit reached (watchdog stop)'),
 'API_ERROR':('GPT API 调用失败（计为失败，不重跑）','GPT API call failed (counted as a failure, not re-run)'),
 'ILLEGAL_CHOICES':('非法技能选择过多','too many illegal skill choices'),
 'BUDGET_EXHAUSTED':('GPT 调用预算用完','GPT call budget exhausted'),
 'DP_IK_FAILED':('DP 目标无 IK 解','no IK solution for the DP target'),
 'CUT_IK_FAILED':('切割路径无 IK 解','no IK solution along the cut path'),
 'CUT_PLAN_FAILED':('切割路径规划失败','cut path planning failed'),
 'HOLD_IK_FAILED':('压持位姿无 IK 解','no IK solution for the hold pose'),
 'TRACKING_ERROR':('跟踪误差过大','tracking error too large'),
 'OBSERVATION_UNCERTAIN':('视觉定位不确定','vision could not localise the meat reliably'),
}

def video_of(trial_dir,r):
    f=(r.get('video') or {}).get('file')
    for p in ([Path(f)] if f else [])+[trial_dir/'overview.mp4']:
        if p.exists():return p
    return None

def last_frame(v):
    b=subprocess.run(['ffmpeg','-v','error','-sseof','-0.3','-i',str(v),'-frames:v','1','-f','image2pipe','-vcodec','png','-'],capture_output=True).stdout
    return np.asarray(Image.open(io.BytesIO(b)).convert('RGB')) if b else None

def series(trial_dir):
    p=trial_dir/'timeseries.csv.gz';q=trial_dir/'timeseries.csv'
    f=gzip.open(p,'rt') if p.exists() else (q.open() if q.exists() else None)
    if f is None:return None
    with f:rows=list(csv.DictReader(f))
    col=lambda k:np.array([float(x[k]) for x in rows])
    return col('t'),col('force_norm'),col('hold_force_norm')

def pick(rows,m):
    f=[r for r in rows if r['_method']==m and not r.get('success') and AGG.reason_key(r.get('failure_reason'))!='API_ERROR']   # account/infrastructure failures are not shown (counted in the text)
    pool=[r for r in f if r['_suite'] in ('S1','S2')] or f
    if not pool:return None,0,0,len([r for r in rows if r['_method']==m])
    cnt=Counter(AGG.reason_key(r.get('failure_reason')) for r in pool)
    cat=sorted(cnt.items(),key=lambda kv:(-kv[1],kv[0]))[0][0]
    rep=sorted([r for r in pool if AGG.reason_key(r.get('failure_reason'))==cat],key=lambda r:r['_path'])[0]
    return rep,cnt[cat],len(pool),len([r for r in rows if r['_method']==m])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--lang',default='zh');ap.add_argument('--en',action='store_true')
    ap.add_argument('--root',default=str(ROOT/'evidence/v3/formal'));ap.add_argument('--figdir',default=None);a=ap.parse_args()
    FC.set_lang();setup_font()
    if a.figdir:FC.FIGS=Path(a.figdir)
    root=Path(a.root);rows,tmp=AGG.load(root)
    ms=[m for m in METHODS if any(r['_method']==m for r in rows)]
    fig=plt.figure(figsize=(17,3.3*len(ms)+1.6));fig.patch.set_facecolor('white')
    H=len(ms);top=1-1.25/fig.get_size_inches()[1];rh=(top-.03)/H
    fig.text(.01,1-.25/fig.get_size_inches()[1],L('失败案例：每种方法最常见的失败','Failure gallery: the most common failure of each method'),fontsize=17,fontweight='bold',color=INK,va='top')
    fig.text(.01,1-.68/fig.get_size_inches()[1],L('选法固定：该方法 S1+S2 失败 trial 中最常见的失败类别，取按路径排序的第一个 trial（不挑选）；左：回合最后一帧（overview 相机），中：刀力/压持力，背景 = 技能；右：result.json 原因。',
             'Fixed selection: most common failure category among the method\'s failed S1+S2 trials (API_ERROR = account out of credits, excluded); representative = first such trial in path order (no picking).\nLeft: last overview frame of the episode; middle: knife / hold force with skill bands; right: failure reason from result.json.'),fontsize=10.5,color=MUTED,va='top')
    for i,m in enumerate(ms):
        y0=top-(i+1)*rh;rep,k,nf,nt=pick(rows,m)
        fig.text(.01,y0+rh*.93,mname(m),fontsize=14,fontweight='bold',color=C[m],va='top')
        if rep is None:
            fig.text(.01,y0+rh*.6,L(f'{nt} 个 trial 中没有失败',f'no failure in {nt} trials'),fontsize=12,color=MUTED);continue
        d=root/rep['_path'];axi=fig.add_axes([.01,y0+.02*rh,.2,rh*.72]);axi.axis('off')
        v=video_of(d,rep);im=last_frame(v) if v else None
        if im is not None:
            h,w=im.shape[:2];axi.imshow(im[int(.3*h):int(.9*h),int(.18*w):int(.78*w)])
            axi.set_title(L(f'最后一帧 t = {rep.get("sim_seconds",0):.1f} s',f'last frame, t = {rep.get("sim_seconds",0):.1f} s'),fontsize=10,color=MUTED)
        else:axi.text(.5,.5,L('无视频','no video'),ha='center',color=MUTED)
        axf=fig.add_axes([.25,y0+.2*rh,.42,rh*.62]);s=series(d)
        if s is not None:
            t,kf,hf=s
            for e in rep.get('skills') or []:
                t0,t1=e.get('sim_time_start'),e.get('sim_time')
                if t0 is not None and t1 is not None and t1>t0:axf.axvspan(t0,t1,color=PHASE_COLORS.get(e['skill'],'#f4f4f4'),lw=0,zorder=0)
            axf.plot(t,kf,color='#c0392b',lw=1.1,label=L('刀力','knife force'));axf.plot(t,hf,color='#2563a8',lw=1.1,label=L('压持力','hold force'))
            axf.set_xlim(0,t[-1]);axf.set_ylim(0,max(3.,np.nanmax(kf)*1.1,np.nanmax(hf)*1.1));axf.grid(axis='y',color=GRID)
            axf.set_ylabel('N',fontsize=10);axf.tick_params(labelsize=9);axf.set_xlabel(L('仿真时间 (s)','simulated time (s)'),fontsize=9.5,labelpad=1)
            if not rep.get('skills') and m.startswith('DP'):axf.text(.99,.92,L('DP 没有技能（背景无分段）','DP has no skills (no bands)'),transform=axf.transAxes,ha='right',fontsize=8.5,color=MUTED)
        else:axf.axis('off');axf.text(.5,.5,L('无时间序列','no timeseries'),ha='center',color=MUTED,transform=axf.transAxes)
        cat=AGG.reason_key(rep.get('failure_reason'));ex=EXPLAIN.get(cat)
        na=sum(1 for r in rows if r['_method']==m and AGG.reason_key(r.get('failure_reason'))=='API_ERROR')
        lines=[(cat,INK,'bold',11.5),(L(f'{k} / {nf} 个失败（共 {nt} 个 trial）',f'{k} of {nf} failures ({nt} trials)'),INK,'normal',10.5)]
        if ex:lines+=[(x,INK,'normal',10.5) for x in (textwrap.wrap(ex[1],50) if FC.LANG=='en' else textwrap.wrap(ex[0],26))]
        lines.append((L('trial：','trial: ')+rep['_path'],MUTED,'normal',9))
        lines+= [(x,MUTED,'normal',9) for x in textwrap.wrap('result.json: '+str(rep.get('failure_reason')),58)[:4]]
        if na:lines.append((L(f'另有 {na} 个 API_ERROR（OpenAI 账户额度用完）不在图中','not shown: ')+(f'{na} API_ERROR trials (OpenAI account out of credits)' if FC.LANG=='en' else ''),'#b03a2e','normal',9))
        orc=(rep.get('eval') or {}).get('graph_separated_2x15');vl=rep.get('verify_log') or []
        vl=[v for v in vl if v.get('decision') is False]
        if orc and vl and not rep.get('method_verified'):
            lines.append((L(f'断裂图真值：已分离；方法自己的视觉验证 {len(vl)} 次都判"未分离"（假阴性）',f'link-graph truth: separated; the method\'s own vision check said "not separated" ({len(vl)}×, false negative)'),'#7a4b00','normal',9))
        e=rep.get('eval',{});lines.append((L(f'评估器：有效块 {e.get("valid_pieces")}/{e.get("target_pieces")}，断链 {e.get("broken_links_total")}，额外肉条 {e.get("extra_strips")}',
                                              f'evaluator: valid pieces {e.get("valid_pieces")}/{e.get("target_pieces")}, broken links {e.get("broken_links_total")}, extra strips {e.get("extra_strips")}'),MUTED,'normal',9))
        yy=y0+rh*.8
        for txt,c,w,fs in lines:
            fig.text(.70,yy,txt,fontsize=fs,color=c,fontweight=w,va='top');yy-=rh*(.12 if fs>11 else (.095 if fs>10 else .085))
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([],[],color='#c0392b',lw=1.6,label=L('刀力（右腕力范数）','knife force (right wrist |F|)')),Line2D([],[],color='#2563a8',lw=1.6,label=L('压持力（左腕力范数）','hold force (left wrist |F|)'))],
               loc='upper right',bbox_to_anchor=(.99,1-.2/fig.get_size_inches()[1]),fontsize=10,frameon=False,ncol=2)
    try:rs=root.resolve().relative_to(ROOT)
    except ValueError:rs=root
    fig.text(.995,.005,L('数据：','data: ')+f'{rs} ({len(rows)} '+L('个已完成 trial）','completed trials)'),ha='right',va='bottom',fontsize=8.5,color=MUTED)
    print('overlaps:',check_text_overlap(fig));print([str(p) for p in save(fig,'E6_failure_gallery')][0])

if __name__=='__main__':main()
