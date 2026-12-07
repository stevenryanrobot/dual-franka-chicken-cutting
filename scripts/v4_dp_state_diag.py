"""v4 A6 diagnosis: why does DP-state miss the cut line (S1 position errors 8.6-12.1 mm)?

  .venv/bin/python scripts/v4_dp_state_diag.py      (CPU only, offline; reads v3 demos / rollouts)
Outputs evidence/v4/dp/diag/{diag.json,*.png}. Analysis only - nothing here is fed to any policy.

A. normalisation check of the selected DP-state (V0 best@55k): per-dim min-max span, constant /
   near-constant dims, val-demo coverage, initial-frame spread across scenes.
B. observability: the meat placement (position_jitter +-10 mm, yaw +-0.15 rad, drawn from the
   scene seed exactly as FilletTissue does) vs the 36-d DP-state observation, frame by frame in the
   200 demos (cross-validated ridge R^2 of shift_y from the observation at frame k).
C. rollouts: signed cut position (evaluator median local y of broken links; target 0) vs the
   placement shift, for DP-state / DP-image / SM (v3 formal S1 + DP validation rollouts).
"""
import json,sys,glob,os
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
H=Path.home()/'Documents/chicken_cutting';MAIN=H/'dual_franka_cutting'
OUT=ROOT/'evidence/v4/dp/diag';OUT.mkdir(parents=True,exist_ok=True)

def placement(seed,pj=.010,yj=.15):
    r=np.random.default_rng(int(seed));s=r.uniform(-pj,pj,2);y=r.uniform(-yj,yj);return float(s[0]),float(s[1]),float(y)

def ridge_cv(X,y,lam=1e-2,k=5,seed=0):
    X=(X-X.mean(0))/np.where(X.std(0)<1e-9,1,X.std(0));n=len(y);idx=np.random.default_rng(seed).permutation(n);pred=np.zeros(n)
    for f in range(k):
        te=idx[f::k];tr=np.setdiff1d(idx,te);A=np.c_[X[tr],np.ones(len(tr))]
        w=np.linalg.solve(A.T@A+lam*len(tr)*np.eye(A.shape[1]),A.T@y[tr]);pred[te]=np.c_[X[te],np.ones(len(te))]@w
    return float(1-np.sum((y-pred)**2)/np.sum((y-y.mean())**2))

def main():
    import torch
    from dualcut.v3.dp.dataset import demo_arrays,Normalizer
    out={}
    # ---------- A. normalisation
    ck=torch.load(H/'data_v3/dp/full/DPstate_V0/best.pt',map_location='cpu',weights_only=False);meta=ck['meta']
    on=Normalizer.load(meta['obs_norm']);an=Normalizer.load(meta['act_norm'])
    names=[f'q_left{i}' for i in range(7)]+[f'q_right{i}' for i in range(7)]+[f'tcp_left_{a}' for a in 'xyzw']+[f'tcp_right_{a}' for a in 'xyzw']+\
          [f'f_left_{a}' for a in 'xyz']+[f'f_right_{a}' for a in 'xyz']+[f'prev_cmd_left_{a}' for a in 'xyzw']+[f'prev_cmd_right_{a}' for a in 'xyzw']
    tr=sorted(glob.glob(str(H/'data_v3/dp/demos/seed_*.npz')));va=sorted(glob.glob(str(H/'data_v3/dp/val_demos/seed_*.npz')))
    D=[demo_arrays(f,images=False) for f in tr];V=[demo_arrays(f,images=False) for f in va]
    seeds=[int(Path(f).stem.split('_')[1]) for f in tr]
    vlow=on.norm(np.concatenate([d['low'] for d in V]));tlow=on.norm(np.concatenate([d['low'] for d in D]))
    f0=np.stack([d['low'][0] for d in D])
    A=[]
    for i,n in enumerate(names):
        A.append({'dim':i,'name':n,'lo':float(on.lo[i]),'hi':float(on.hi[i]),'span':float(on.hi[i]-on.lo[i]),
                  'train_norm_std':float(tlow[:,i].std()),'val_frac_outside_pm1':float(np.mean(np.abs(vlow[:,i])>1.0001)),
                  'frame0_std_across_scenes':float(f0[:,i].std())})
    out['A_obs_norm']=A
    out['A_act_norm']={'lo':an.lo.tolist(),'hi':an.hi.tolist()}
    out['A_flags']={'constant_dims':[a['name'] for a in A if a['span']<1e-6],
                    'near_constant_dims(span<1e-3)':[a['name'] for a in A if a['span']<1e-3],
                    'val_outside_range(>1%)':[a['name'] for a in A if a['val_frac_outside_pm1']>.01],
                    'max_frame0_std_across_scenes':float(f0.std(0).max())}
    # ---------- B. observability of the placement in the DP-state observation (demos)
    P=np.array([placement(s) for s in seeds]);sy=P[:,1]
    # signed demo cut position in local coords (evaluator) - the SM (camera) tracks the line
    dcut=[]
    for f in tr:
        j=json.loads(Path(f).with_suffix('.json').read_text());c=j['eval']['cuts'][0];dcut.append(c['median_y_m'])
    dcut=np.array(dcut,float)
    # knife world y at its lowest commanded point (first cut) in the demos
    kn_y=np.array([d['low'][np.argmin(d['low'][:,30]),29] if False else d['act'][np.argmin(d['act'][:,6]),5] for d in D])
    ks=[0,1,2,3,5,10,20,50,100]
    R2={}
    for k in ks:
        X=np.stack([d['low'][min(k,d['T']-1)] for d in D]);R2[k]=ridge_cv(X,sy)
    # same, excluding everything driven by the SM's camera-derived commands: proprio+force only, frames before first motion
    out['B']={'n_demos':len(D),'shift_y_range_mm':[float(sy.min()*1e3),float(sy.max()*1e3)],
              'R2_shift_y_from_obs_at_frame_k(ridge,5-fold)':R2,
              'corr_demo_knife_world_y_vs_shift_y':float(np.corrcoef(kn_y,sy)[0,1]),
              'demo_knife_world_y_slope_on_shift_y':float(np.polyfit(sy,kn_y,1)[0]),
              'demo_signed_cut_local_y_mm(median,p90abs)':[float(np.median(dcut)*1e3),float(np.percentile(np.abs(dcut),90)*1e3)]}
    # first frame at which the commanded TCP targets differ between scenes (vision-driven motion)
    cmdstd=[float(np.stack([d['low'][min(k,d['T']-1),28:36] for d in D]).std(0).max()) for k in range(0,40)]
    out['B']['max_std_prev_cmd_across_scenes_by_frame_mm']=[round(x*1e3,3) for x in cmdstd]
    # ---------- C. rollouts
    def collect(pattern):
        rows=[]
        for p in sorted(glob.glob(str(pattern))):
            r=json.loads(Path(p).read_text());c=r['eval']['cuts'][0];s=r['seed'];x,y,w=placement(s)
            rows.append({'seed':s,'success':r['success'],'median_y_mm':None if c['median_y_m'] is None else c['median_y_m']*1e3,
                         'shift_x_mm':x*1e3,'shift_y_mm':y*1e3,'yaw':w,'valid_pieces':r['eval']['valid_pieces']})
        return rows
    sets={'DPstate_S1_formal':MAIN/'evidence/v3/formal/S1/DPstate/normal/seed_*/result.json',
          'DPimage_S1_formal':MAIN/'evidence/v3/formal/S1/DPimage/normal/seed_*/result.json',
          'SM_S1_formal':MAIN/'evidence/v3/formal/S1/SM/normal/seed_*/result.json',
          'DPstate_V0best_val':H/'data_v3/dp/val_rollouts/DPstate_V0/best_55000/seed_*/result.json',
          'DPimage_V2best_val':H/'data_v3/dp/val_rollouts/DPimage_V2/best_69000/seed_*/result.json'}
    C={}
    for k,pat in sets.items():
        rows=collect(pat);cut=[r for r in rows if r['median_y_mm'] is not None]
        if len(cut)<3:C[k]={'n':len(rows)};continue
        m=np.array([r['median_y_mm'] for r in cut]);s=np.array([r['shift_y_mm'] for r in cut])
        sl,ic=np.polyfit(s,m,1)
        C[k]={'n':len(rows),'n_cut':len(cut),'corr_cut_local_y_vs_shift_y':float(np.corrcoef(m,s)[0,1]),'slope':float(sl),'intercept_mm':float(ic),
              'resid_std_mm':float(np.std(m-(sl*s+ic))),'n_pos_err_gt8':int(np.sum(np.abs(m)>8)),
              'pos_err_gt8_with_|shift_y|>6mm':int(np.sum((np.abs(m)>8)&(np.abs(s)>6))),'rows':rows}
    out['C']=C
    # if a policy cut exactly at the world mean (slope -1 in local coords): fraction of scenes |shift_y|>8 mm
    out['C_note']={'P(|U(-10,10)|>8mm)':.2,'empirical_frac_|shift_y|>8_in_formal_S1':float(np.mean([abs(placement(s)[1])>.008 for s in range(70000,70030) if s!=70007]))}
    (OUT/'diag.json').write_text(json.dumps(out,indent=1,default=float)+'\n')
    # ---------- figures
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(11,4))
    for k,mk in (('DPstate_S1_formal','o'),('DPstate_V0best_val','s'),('DPimage_S1_formal','^'),('SM_S1_formal','x')):
        if 'rows' not in C.get(k,{}):continue
        rr=[r for r in C[k]['rows'] if r['median_y_mm'] is not None]
        ax[0].scatter([r['shift_y_mm'] for r in rr],[r['median_y_mm'] for r in rr],marker=mk,label=f"{k} (r={C[k]['corr_cut_local_y_vs_shift_y']:.2f})",alpha=.8)
    xs=np.linspace(-10,10,3);ax[0].plot(xs,-xs,'k:',lw=.8,label='cut at fixed world y (slope -1)')
    ax[0].axhspan(-8,8,color='g',alpha=.08,label='success band +-8 mm')
    ax[0].set_xlabel('meat placement shift along long axis (mm, from scene seed)');ax[0].set_ylabel('cut position, local long-axis (mm; target 0)')
    ax[0].legend(fontsize=7);ax[0].set_title('Cut position vs meat placement')
    ax[1].plot(ks,[R2[k] for k in ks],'o-',label='R² of shift_y from 36-d obs (demos)')
    ax[1].set_xscale('symlog');ax[1].set_xlabel('demo frame k (10 Hz)');ax[1].set_ylabel('cross-validated R²');ax[1].set_ylim(-.1,1.05)
    ax[1].set_title('Placement information in the DP-state observation');ax[1].legend(fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'dpstate_observability_en.png',dpi=130);plt.close(fig)
    print(json.dumps({k:v for k,v in out.items() if k not in ('A_obs_norm','C')},indent=1,default=float))
    print(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!='rows'} for k,v in C.items()},indent=1))
    print([a for a in A if a['span']<1e-2 or a['val_frac_outside_pm1']>.01])
if __name__=='__main__':main()
