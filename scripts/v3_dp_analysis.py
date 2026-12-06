"""Quantitative analysis of the SM demonstrations vs the preview DP rollouts
(why the preview DPs lifted the knife / ended early).

  .venv/bin/python scripts/v3_dp_analysis.py
Writes evidence/v3/dp/analysis/{demo_stats.csv, summary.json, *.png}.
Per demo: number of cut passes, cut time (first pass / total), re-cut,
recover, minimum knife command z (per pass), time of the first retract,
time of the end label (release start), episode length.
Preview rollouts (evidence/v3/preview/DP*_P*/dp_log.json): same quantities
from the executed knife commands.
"""
import csv,json,os,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp'))
OUT=ROOT/'evidence/v3/dp/analysis'

def segments(mask):
    """(start, end_exclusive) runs of True."""
    m=np.r_[False,mask,False].astype(int);d=np.diff(m)
    return list(zip(np.where(d==1)[0],np.where(d==-1)[0]))

def demo_stats(npz):
    d=np.load(npz);j=json.loads(Path(npz).with_suffix('.json').read_text())
    t=d['t'];sk=d['skill'];z=d['cmd_right'][:,2];za=d['tcp_right'][:,2]
    cuts=segments(sk=='cut');passes=[]
    for a,b in cuts:
        zz=z[a:b];below=np.where(zz<=.140)[0];bot=np.where(zz<=zz.min()+.0005)[0]
        slow=float(t[a+bot[0]]-t[a+below[0]]) if len(below) else None
        passes.append({'slow_140_to_bottom_s':slow,'t_to_140_s':float(t[a+below[0]]-t[a]) if len(below) else None,'t_start':float(t[a]),'duration_s':float(t[b-1]-t[a]+.1),'z_min_cmd':float(zz.min()),
                                 'z_min_actual':float(za[a:b].min()),'t_to_zmin_s':float(t[a+int(np.argmin(zz))]-t[a])})
    ret=segments(sk=='retract');end=np.where(d['end']>0)[0]
    return {'seed':j['seed'],'frames':len(t),'episode_s':float(t[-1]),'n_cut_passes':len(passes),
            'recut':len(passes)>1,'recover':bool(j['recoveries']>0 or 'recover' in j['skills']),'recoveries':int(j['recoveries']),
            'cut_first_s':passes[0]['duration_s'] if passes else None,'cut_total_s':float(sum(p['duration_s'] for p in passes)),
            'z_min_cmd':float(z.min()),'z_min_first_pass':passes[0]['z_min_cmd'] if passes else None,
            'z_min_actual':float(za.min()),
            't_cut_start':passes[0]['t_start'] if passes else None,
            't_first_retract':float(t[ret[0][0]]) if ret else None,
            't_end_label':float(t[end[0]]) if len(end) else None,
            'passes':passes,'skills':j['skills']}

def rollout_stats(dirp):
    log=json.loads((dirp/'dp_log.json').read_text());res=json.loads((dirp/'result.json').read_text())
    t=np.array([r['t'] for r in log]);z=np.array([r['cmd'][6] for r in log]);fl=np.array([r['end_flag'] for r in log])
    zmin_i=int(np.argmin(z))
    # first lift: after the minimum, the command rises 30 mm above it
    up=np.where((np.arange(len(z))>zmin_i)&(z>z[zmin_i]+.03))[0]
    # knife "in cut": below the align height (demos: align ends at about z = 0.17 m)
    incut=z<.165
    return {'run':dirp.name,'success':res['success'],'ended_by':res['ended_by'],'episode_s':float(res['sim_seconds']),
            'z_min_cmd':float(z.min()),'t_zmin':float(t[zmin_i]),'t_first_lift':float(t[up[0]]) if len(up) else None,
            't_end_flag_first':float(t[np.argmax(fl>.5)]) if (fl>.5).any() else None,
            'time_below_165mm_s':float(incut.sum()*.1),'broken_links':res['eval']['broken_links_total'],
            't':t.tolist(),'z':z.tolist()}

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    files=sorted((DATA/'demos').glob('seed_*.npz'));demos=[demo_stats(f) for f in files]
    att=[json.loads(p.read_text()) for p in sorted((DATA/'demos').glob('seed_*.json'))]
    roll=[rollout_stats(p) for p in sorted((ROOT/'evidence/v3/preview').glob('DP*_P*')) if (p/'dp_log.json').exists()]
    keys=['seed','frames','episode_s','n_cut_passes','recut','recover','recoveries','cut_first_s','cut_total_s','z_min_cmd',
          'z_min_first_pass','z_min_actual','t_cut_start','t_first_retract','t_end_label']
    with (OUT/'demo_stats.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();[w.writerow({k:d[k] for k in keys}) for d in demos]
    A=lambda k:np.array([d[k] for d in demos if d[k] is not None],float)
    def q(x):return {'n':int(len(x)),'mean':float(x.mean()),'std':float(x.std()),'min':float(x.min()),'p10':float(np.percentile(x,10)),
                     'median':float(np.median(x)),'p90':float(np.percentile(x,90)),'max':float(x.max())}
    allp=[p for d in demos for p in d['passes']]
    pass_by_n={}
    for d in demos:pass_by_n.setdefault(d['n_cut_passes'],0);pass_by_n[d['n_cut_passes']]+=1
    summary={'n_demos':len(demos),'n_attempts':len(att),'n_failed_attempts':sum(not a['kept'] for a in att),
             'failed':[{'seed':a['seed'],'reason':a['failure_reason']} for a in att if not a['kept']],
             'cut_passes_histogram':{str(k):v for k,v in sorted(pass_by_n.items())},
             'recut_fraction':float(np.mean([d['recut'] for d in demos])),'recover_fraction':float(np.mean([d['recover'] for d in demos])),
             'cut_first_s':q(A('cut_first_s')),'cut_total_s':q(A('cut_total_s')),'z_min_cmd_m':q(A('z_min_cmd')),
             'z_min_first_pass_m':q(A('z_min_first_pass')),'z_min_actual_m':q(A('z_min_actual')),
             'first_pass_t_to_140mm_s':q(np.array([d['passes'][0]['t_to_140_s'] for d in demos if d['passes'] and d['passes'][0]['t_to_140_s'] is not None])),
             'first_pass_140mm_to_bottom_s':q(np.array([d['passes'][0]['slow_140_to_bottom_s'] for d in demos if d['passes'] and d['passes'][0]['slow_140_to_bottom_s'] is not None])),
             'pass_duration_s_all_passes':q(np.array([p['duration_s'] for p in allp])),
             'pass_z_min_cmd_all_passes':q(np.array([p['z_min_cmd'] for p in allp])),
             't_cut_start_s':q(A('t_cut_start')),'t_first_retract_s':q(A('t_first_retract')),'t_end_label_s':q(A('t_end_label')),'episode_s':q(A('episode_s')),
             'preview_rollouts':[{k:v for k,v in r.items() if k not in ('t','z')} for r in roll]}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=1,default=float)+'\n')
    plots(demos,roll,summary);print(json.dumps({k:summary[k] for k in ('n_demos','n_attempts','n_failed_attempts','cut_passes_histogram','recut_fraction','recover_fraction')}))

def plots(demos,roll,summary):
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif']=['Noto Sans CJK SC'];plt.rcParams['axes.unicode_minus']=False
    col={'DPstate':'tab:red','DPimage':'tab:purple'}
    rl=lambda r:('DP-state' if r['run'].startswith('DPstate') else 'DP-image')+(' P1' if 'P1' in r['run'] else ' P2')
    # 1) knife command z over time: demos (grey) + preview rollouts
    fig,ax=plt.subplots(figsize=(10,4.2))
    for f in sorted((DATA/'demos').glob('seed_*.npz'))[:60]:
        d=np.load(f);ax.plot(d['t'],d['cmd_right'][:,2]*1000,color='0.6',lw=.5,alpha=.5)
    ax.plot([],[],color='0.6',lw=.8,label='SM 演示（前 60 条）')
    for r in roll:
        ax.plot(r['t'],np.array(r['z'])*1000,color=col[r['run'][:7]],lw=1.6,ls='-' if 'P1' in r['run'] else '--',label=f'预览 {rl(r)}')
    ax.set_xlabel('仿真时间 (s)');ax.set_ylabel('刀 TCP 指令高度 z (mm)');ax.set_title('刀的指令高度：SM 演示 vs 预览 DP 回合')
    ax.legend(fontsize=8,ncol=2,loc='upper right');ax.set_xlim(0,90);fig.tight_layout();fig.savefig(OUT/'knife_z_vs_time.png',dpi=130);plt.close(fig)
    # 2) histograms
    fig,ax=plt.subplots(1,3,figsize=(13,3.8))
    ax[0].hist([d['cut_total_s'] for d in demos],bins=25,color='tab:blue',alpha=.8);ax[0].set_xlabel('切割段总时长 (s)');ax[0].set_ylabel('演示条数')
    ax[0].set_title('切割段总时长（含重切）\n竖线 = 预览 DP 刀低于 165 mm 的时长',fontsize=10)
    for r in roll:ax[0].axvline(r['time_below_165mm_s'],color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2)
    ax[1].hist([d['z_min_cmd']*1000 for d in demos],bins=np.arange(118,192,1.),color='tab:blue',alpha=.8,label='SM 演示（整回合）')
    ax[1].set_xlabel('刀最低指令高度 z (mm)');ax[1].set_ylabel('演示条数');ax[1].set_title('刀最低点（1 mm 分箱）\n竖线 = 预览 DP 回合的最低点',fontsize=10)
    for r in roll:ax[1].axvline(r['z_min_cmd']*1000,color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2,label=f'预览 {rl(r)}')
    ax[1].legend(fontsize=7)
    ax[2].hist([d['t_end_label'] for d in demos],bins=25,color='tab:blue',alpha=.8);ax[2].set_xlabel('结束标签开始时刻 (s)');ax[2].set_title('结束时刻\n竖线 = 预览 DP 首次给出结束标志',fontsize=10)
    for r in roll:
        if r['t_end_flag_first'] is not None:ax[2].axvline(r['t_end_flag_first'],color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2)
    fig.tight_layout();fig.savefig(OUT/'demo_histograms.png',dpi=130);plt.close(fig)
    # 3) per-pass: duration vs z_min, coloured by pass index
    fig,ax=plt.subplots(figsize=(6.5,4.2))
    for k,c in ((0,'tab:blue'),(1,'tab:orange'),(2,'tab:green')):
        P=[d['passes'][k] for d in demos if len(d['passes'])>k]
        if P:ax.scatter([p['duration_s'] for p in P],[p['z_min_cmd']*1000 for p in P],s=12,color=c,label=f'第 {k+1} 刀（{len(P)} 次）')
    ax.set_xlabel('单次切割时长 (s)');ax.set_ylabel('该次最低指令高度 z (mm)');ax.set_title('每一刀：时长与最低点');ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'cut_passes.png',dpi=130);plt.close(fig)

    plots_en(demos,roll,summary)

def plots_en(demos,roll,summary):
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif']=['Noto Sans CJK SC'];plt.rcParams['axes.unicode_minus']=False
    col={'DPstate':'tab:red','DPimage':'tab:purple'}
    rl=lambda r:('DP-state' if r['run'].startswith('DPstate') else 'DP-image')+(' P1' if 'P1' in r['run'] else ' P2')
    # 1) knife command z over time: demos (grey) + preview rollouts
    fig,ax=plt.subplots(figsize=(10,4.2))
    for f in sorted((DATA/'demos').glob('seed_*.npz'))[:60]:
        d=np.load(f);ax.plot(d['t'],d['cmd_right'][:,2]*1000,color='0.6',lw=.5,alpha=.5)
    ax.plot([],[],color='0.6',lw=.8,label='SM demos (first 60)')
    for r in roll:
        ax.plot(r['t'],np.array(r['z'])*1000,color=col[r['run'][:7]],lw=1.6,ls='-' if 'P1' in r['run'] else '--',label=f'preview {rl(r)}')
    ax.set_xlabel('simulation time (s)');ax.set_ylabel('commanded knife TCP height z (mm)');ax.set_title('Knife height command: SM demos vs preview DP episodes')
    ax.legend(fontsize=8,ncol=2,loc='upper right');ax.set_xlim(0,90);fig.tight_layout();fig.savefig(OUT/'knife_z_vs_time_en.png',dpi=130);plt.close(fig)
    # 2) histograms
    fig,ax=plt.subplots(1,3,figsize=(13,3.8))
    ax[0].hist([d['cut_total_s'] for d in demos],bins=25,color='tab:blue',alpha=.8);ax[0].set_xlabel('total cutting time per demo (s)');ax[0].set_ylabel('demos')
    ax[0].set_title('Cutting time (incl. re-cuts)\nlines: preview DP time with knife below 165 mm',fontsize=10)
    for r in roll:ax[0].axvline(r['time_below_165mm_s'],color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2)
    ax[1].hist([d['z_min_cmd']*1000 for d in demos],bins=np.arange(118,192,1.),color='tab:blue',alpha=.8,label='SM demos (whole episode)')
    ax[1].set_xlabel('lowest commanded knife z (mm)');ax[1].set_ylabel('demos');ax[1].set_title('Lowest knife point (1 mm bins)\nlines: preview DP episodes',fontsize=10)
    for r in roll:ax[1].axvline(r['z_min_cmd']*1000,color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2,label=f'preview {rl(r)}')
    ax[1].legend(fontsize=7)
    ax[2].hist([d['t_end_label'] for d in demos],bins=25,color='tab:blue',alpha=.8);ax[2].set_xlabel('start of end label (s)');ax[2].set_title('End time\nlines: first end flag of preview DP',fontsize=10)
    for r in roll:
        if r['t_end_flag_first'] is not None:ax[2].axvline(r['t_end_flag_first'],color=col[r['run'][:7]],ls='-' if 'P1' in r['run'] else '--',lw=1.2)
    fig.tight_layout();fig.savefig(OUT/'demo_histograms_en.png',dpi=130);plt.close(fig)
    # 3) per-pass: duration vs z_min, coloured by pass index
    fig,ax=plt.subplots(figsize=(6.5,4.2))
    for k,c in ((0,'tab:blue'),(1,'tab:orange'),(2,'tab:green')):
        P=[d['passes'][k] for d in demos if len(d['passes'])>k]
        if P:ax.scatter([p['duration_s'] for p in P],[p['z_min_cmd']*1000 for p in P],s=12,color=c,label=f'cut pass {k+1} (n={len(P)})')
    ax.set_xlabel('duration of the cut pass (s)');ax.set_ylabel('lowest commanded z in the pass (mm)');ax.set_title('Each cut pass: duration vs lowest point');ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'cut_passes_en.png',dpi=130);plt.close(fig)

if __name__=='__main__':main()
