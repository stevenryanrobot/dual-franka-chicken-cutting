"""v3 unified, method-independent episode evaluator (simulator truth, evaluation only).

Never called by a method while it acts. Truth: the unbroken-link graph of
the FilletTissue and the rest-state local coordinates of its links (long
axis = local y, thick end at -y = left-arm side; local origin = plan centroid,
kept by the scale map).

Success = valid pieces == target pieces, no extra strips, every cut within
CUT_POS_TOL of its target line.
"""
import numpy as np

CUT_POS_TOL=.008      # m, v2 standard (cfg.max_lateral_error)
STRIP_MIN=.01         # components below 1 % of the mass are ignored (loose nodes)

TASKS={
 # target cut lines as fractions of the rest long-axis extent from the left (-y) end;
 # None -> plan centroid (local y = 0). piece_min: mass fraction of a valid piece.
 'halves':{'cuts':[None],'pieces':2,'piece_min':.15},
 'I1_three_pieces':{'cuts':[1/3,2/3],'pieces':3,'piece_min':.05},   # prereg: the right length-third is only 12.1-12.5 % of the mass (dev 40300-40315), 15 % made I1 infeasible for any method
 'I2_cut_at_third':{'cuts':[1/3],'pieces':2,'piece_min':.15},
 # v4 A3 (round 2): explicit length fractions. v3 'about one fifth' (0.8): an ideal straight cut leaves
 # 3.7-5.4 % (dev 48000-48399) but the tip mass steps over node layers and round-1 AG cuts 0.6-7.4 mm off left
 # 2.5-4.4 %, 3 of 7 below 3 % (threshold unchanged). 0.75: 6.3-9.0 % at the line, >= 3.7 % even 8 mm toward the tip.
 # Second cut = the middle of the remaining 3/4 by length (0.375), no longer the plan centroid (0.448 L),
 # which was neither 'the rest in half' by length nor by mass (round-1 pieces 0.54-0.59 / 0.37-0.43).
 'I3_trim_tip_then_halve':{'cuts':[.75,.375],'pieces':3,'piece_min':.03},
}

def target_lines(tissue,task):
    y=tissue.local_rest[:,1];lo,hi=float(y.min()),float(y.max())
    return [0. if f is None else lo+f*(hi-lo) for f in TASKS[task]['cuts']]

def evaluate(sim,task='halves'):
    t=sim.tissue;spec=TASKS[task]
    n,lab,frac=t.components();frac=np.sort(np.asarray(frac))[::-1]
    pieces=int(np.sum(frac>=spec['piece_min']))
    strips=int(np.sum((frac>=STRIP_MIN)&(frac<spec['piece_min'])))
    targets=target_lines(t,task)
    a,b=t.edges.T;mid=(t.local_rest[a,1]+t.local_rest[b,1])/2;br=t.damage>=1
    cuts=[]
    if br.any():
        ym=mid[br];k=np.argmin(np.abs(ym[:,None]-np.array(targets)[None,:]),axis=1)
        for i,ty in enumerate(targets):
            sel=ym[k==i]
            cuts.append({'target_y_m':ty,'broken_links':int(len(sel)),
                         'median_y_m':float(np.median(sel)) if len(sel) else None,
                         'error_m':float(abs(np.median(sel)-ty)) if len(sel) else None})
    else:
        cuts=[{'target_y_m':ty,'broken_links':0,'median_y_m':None,'error_m':None} for ty in targets]
    pos_ok=all(c['error_m'] is not None and c['error_m']<=CUT_POS_TOL for c in cuts)
    success=bool(pieces==spec['pieces'] and strips==0 and pos_ok)
    return {'task':task,'success':success,'graph_components':int(n),'mass_fractions':[float(x) for x in frac[frac>=STRIP_MIN]],
            'valid_pieces':pieces,'target_pieces':spec['pieces'],'extra_strips':strips,'cuts':cuts,
            'cut_position_ok':bool(pos_ok),'cut_pos_tol_m':CUT_POS_TOL,'broken_links_total':int(br.sum()),
            'graph_separated_2x15':bool(t.separated)}

def force_metrics(rows,table_z=None):
    """Knife / hold force statistics from sim.rows (any method)."""
    if not rows:return {}
    fn=np.array([r['force_norm'] for r in rows]);hz=np.array([r['hold_force_z'] for r in rows])
    contact=np.abs(np.array([r['material_force_z'] for r in rows]))>.05
    out={'peak_knife_force_norm_N_100Hz':float(fn.max()),'contact_samples':int(contact.sum())}
    if contact.sum()>=5:
        out.update(hold_force_mean_N=float(hz[contact].mean()),hold_force_std_N=float(hz[contact].std()))
    return out
