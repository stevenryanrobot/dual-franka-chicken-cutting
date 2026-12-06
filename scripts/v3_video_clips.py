"""E7: subtitled videos from the formal overview.mp4 recordings (cut_w3 brief item 4).

  .venv/bin/python scripts/v3_video_clips.py typical [--lang en|zh] [--root DIR] [--out DIR]
      per method: one typical success + one typical failure (selection rules below), H.264,
      each with a .txt note: <out>/V3_<method>_typical_{success,failure}_{EN,CN}.mp4
  .venv/bin/python scripts/v3_video_clips.py demo [--lang en] [--root DIR] [--agg DIR] [--out DIR]
      20-30 s story: problem -> agentic on S3 / S2 -> baseline comparison -> real aggregate numbers

Frames are the unmodified overview recordings (10 Hz simulated time, 640x480); this script
only scales them and draws text / a force trace beside them. Knife force = right-wrist force
norm from timeseries (100 Hz), interpolated at the frame times. GPT waits do not appear in the
video (the simulation is paused while waiting); this is stated on screen for AG clips.

Selection rules (fixed, stated in every .txt):
  typical success  = method's successful S1 trial whose sim time is closest to the method's
                     median S1 success sim time (ties: path order); S2 if no S1 success
  typical failure  = E6 rule: most common failure category of the method's failed S1+S2
                     trials, first trial of that category in path order
  demo S3          = AG S3 instruction with the most successes; its first successful trial
  demo S2          = first successful AG S2 trial with recoveries > 0, else first successful AG S2
                     trial in a disturbance class (path order)
  demo comparison  = the same S2 seed and class run by SM / DP-state / DP-image if present (2x2),
                     else the S1 seed of the typical AG success
Never touches PREVIEW_* files.
"""
import argparse,csv,gzip,json,subprocess,sys,textwrap,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import v3_aggregate as AGG
import v3_fig_common as FC
from v3_fig_common import C,METHODS

ROOT=Path(__file__).resolve().parents[1]
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc';FONTB='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
_fc={}
def F(sz,b=False):
    k=(sz,b)
    if k not in _fc:_fc[k]=ImageFont.truetype(FONTB if b else FONT,sz)
    return _fc[k]
def hexrgb(h):return tuple(int(h[i:i+2],16) for i in (1,3,5))
FPS=30;W,H=1280,720;CROP=(110,100,550,430)   # 4:3 region of the 640x480 overview frame around the board (zoom ~1.45x)
BG=(250,251,253);INK=(29,39,51);MUTED=(91,104,120);GREEN=(27,122,62);RED=(170,40,40)

PREVIEW=False
PREVIEW_TAG=('预览：开发种子，GPT 为 gpt-6.2-sol，不是正式结果','PREVIEW: development seed, GPT gpt-6.2-sol, not a formal result')
def T(zh,en):return en if FC.LANG=='en' else zh

class Ep:
    def __init__(s,root,r):
        s.r=r;s.d=Path(root)/r['_path'];s.m=r['_method']
        f=json.loads((s.d/'frames.json').read_text());s.ft=np.array(f['sim_time_s'] if isinstance(f,dict) else f,float)
        v=(r.get('video') or {}).get('file');cands=([Path(v)] if v else [])+[s.d/'overview.mp4']
        s.video=next((p for p in cands if p.exists()),None)
        p=s.d/'timeseries.csv.gz';q=s.d/'timeseries.csv'
        with (gzip.open(p,'rt') if p.exists() else q.open()) as fh:rows=list(csv.DictReader(fh))
        s.t=np.array([float(x['t']) for x in rows]);s.kf=np.array([float(x['force_norm']) for x in rows]);s.hf=np.array([float(x['hold_force_norm']) for x in rows])
        s.sk=[(e['sim_time_start'],e['sim_time'],e['skill']) for e in (r.get('skills') or []) if e.get('sim_time') is not None]
        s.n=len(s.ft)
    def skill_at(s,t):
        for a,b,k in s.sk:
            if a<=t<=b+1e-6:return k
        return T('策略控制','policy') if s.m.startswith('DP') else ''
    def frames(s,idx):
        """yield RGB frames at the (non-decreasing) indices idx, decoding the video once"""
        p=subprocess.Popen(['ffmpeg','-v','error','-i',str(s.video),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
        fw,fh=640,480;cur=-1;buf=None
        for i in idx:
            while cur<i:
                b=p.stdout.read(fw*fh*3)
                if len(b)<fw*fh*3:break
                buf=np.frombuffer(b,np.uint8).reshape(fh,fw,3);cur+=1
            yield Image.fromarray(buf.copy())
        p.stdout.close();p.wait()
    def outcome(s):
        r=s.r;e=r.get('eval') or {}
        if r.get('success'):
            mf=' / '.join(f'{100*x:.0f}%' for x in sorted(e.get('mass_fractions') or [],reverse=True))
            return True,T(f"成功：{e.get('valid_pieces')} 块（{mf}）",f"SUCCESS: {e.get('valid_pieces')} pieces ({mf})")
        cat=AGG.reason_key(r.get('failure_reason'))
        return False,T(f"失败：{cat}；有效块 {e.get('valid_pieces')}/{e.get('target_pieces')}",f"FAILURE: {cat}; valid pieces {e.get('valid_pieces')}/{e.get('target_pieces')}")
    def scen(s):
        k=s.r['_group']
        if PREVIEW:return f"{ {'S1':'preview P1','S2':'preview P2'}.get(s.r['_suite'],s.r['_suite'])} · {FC.kname(k)} · dev seed {s.r.get('seed')}"
        return f"{s.r['_suite']} · {FC.kname(k)} · seed {s.r.get('seed')}"

def sparkline(ep,w,h):
    im=Image.new('RGB',(w,h),(255,255,255));d=ImageDraw.Draw(im);tmax=ep.t[-1];fmax=max(3.,float(np.nanmax(ep.kf))*1.05)
    for a,b,k in ep.sk:
        if k=='cut':d.rectangle([a/tmax*w,0,b/tmax*w,h],fill=(247,215,213))
    pts=[(x/tmax*w,h-1-min(y,fmax)/fmax*(h-2)) for x,y in zip(ep.t[::5],ep.kf[::5])];d.line(pts,fill=(192,57,43),width=2)
    d.rectangle([0,0,w-1,h-1],outline=(200,208,220));return im,tmax,fmax

def tag(d,y=10):
    t=T(*PREVIEW_TAG);w=int(d.textlength(t,font=F(18,True)))+24;d.rectangle([10,y,10+w,y+30],fill=(240,200,40));d.text((22,y+15),t,font=F(18,True),fill=INK,anchor='lm')

def draw_outcome(d,ok,txt,x,y,w):
    col=GREEN if ok else RED;d.rectangle([x,y,x+w,y+54],fill=col);d.text((x+w//2,y+27),txt,font=F(26,True),fill=(255,255,255),anchor='mm')

def single_frames(ep,speed=3.,hold_s=2.5,extra_note=None):
    """yield 1280x720 frames: video (960x720) + side panel"""
    n_out=max(2,int(round(ep.n*FPS/(10*speed))));idx=np.linspace(0,ep.n-1,n_out).round().astype(int)
    sp,tmax,fmax=sparkline(ep,280,110);ok,otxt=ep.outcome();last=None
    for j,(i,fr) in enumerate(zip(idx,ep.frames(idx))):
        last=frame_single(ep,fr,ep.ft[i],sp,tmax,fmax,speed,extra_note,None);yield last
    if last is not None:
        fr=frame_single(ep,fr,ep.ft[idx[-1]],sp,tmax,fmax,speed,extra_note,(ok,otxt))
        for _ in range(int(hold_s*FPS)):yield fr

def frame_single(ep,fr,t,sp,tmax,fmax,speed,note,outcome):
    im=Image.new('RGB',(W,H),BG);im.paste(fr.crop(CROP).resize((960,720),Image.LANCZOS),(0,0));d=ImageDraw.Draw(im);x=980
    d.text((x,22),FC.mname(ep.m),font=F(28,True),fill=hexrgb(C[ep.m]))
    sc=ep.scen();fz=17
    while d.textlength(sc,font=F(fz))>290 and fz>12:fz-=1
    d.text((x,66),sc,font=F(fz),fill=MUTED)
    d.text((x,112),T('当前技能','current skill'),font=F(16),fill=MUTED);d.text((x,134),ep.skill_at(t),font=F(26,True),fill=INK)
    kf=float(np.interp(t,ep.t,ep.kf));hf=float(np.interp(t,ep.t,ep.hf))
    d.text((x,190),T('刀力','knife force'),font=F(16),fill=MUTED);d.text((x,210),f'{kf:4.2f} N',font=F(40,True),fill=(192,57,43))
    d.text((x,268),T('压持力','hold force'),font=F(16),fill=MUTED);d.text((x,288),f'{hf:4.2f} N',font=F(26,True),fill=(37,99,168))
    im.paste(sp,(x,345));cx=x+int(t/tmax*280);d.line([cx,345,cx,455],fill=INK,width=2)
    d.text((x,460),T('刀力全程（粉 = 切割技能）','knife force, whole episode (pink = cut)') if ep.sk else T('刀力全程','knife force, whole episode'),font=F(13),fill=MUTED)
    d.text((x,500),T(f'仿真时间 {t:5.1f} s',f'sim time {t:5.1f} s'),font=F(20),fill=INK)
    d.text((x,530),T(f'{speed:g} 倍速',f'{speed:g}× speed'),font=F(16),fill=MUTED)
    y=565
    if ep.m=='AG':
        for ln in textwrap.wrap(T('GPT 等待时仿真暂停，视频中不显示等待','simulation paused during GPT waits (not shown)'),34 if FC.LANG=='en' else 17):
            d.text((x,y),ln,font=F(14),fill=MUTED);y+=20
    if note:
        for ln in textwrap.wrap(note,34 if FC.LANG=='en' else 17):d.text((x,y),ln,font=F(14),fill=MUTED);y+=20
    d.text((x,690),T('MuJoCo 真实动态仿真','MuJoCo dynamic simulation'),font=F(13),fill=MUTED)
    if outcome:draw_outcome(d,*outcome,40,640,880)
    if PREVIEW:tag(d)
    return im

def card(lines,secs):
    im=Image.new('RGB',(W,H),(24,32,44));d=ImageDraw.Draw(im);y=H//2-sum(s for _,s,_ in lines)//2*1-20
    for txt,sz,col in lines:
        d.text((W//2,y),txt,font=F(sz,sz>=36),fill=col,anchor='mt');y+=int(sz*1.6)
    if PREVIEW:tag(d)
    return [im]*int(secs*FPS)

def grid_frames(eps,secs,hold_s=2.5):
    """2x2 (or 1x2) simultaneous playback by simulated time, each cell 620x465"""
    tmax=max(e.ft[-1] for e in eps);n_out=int(secs*FPS);tt=np.linspace(0,tmax,n_out)
    gens=[];idxs=[]
    for e in eps:
        ix=np.searchsorted(e.ft,np.minimum(tt,e.ft[-1]),side='right')-1;ix=np.clip(ix,0,e.n-1);idxs.append(ix);gens.append(e.frames(ix))
    if len(eps)<=2:fw,fh=600,450;pos=[(640-fw-10,110),(650,110)][:len(eps)]
    else:fw,fh=384,288;pos=[(248,38),(648,38),(248,368),(648,368)][:len(eps)]
    outs=[e.outcome() for e in eps];last=None
    for j in range(n_out):
        im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
        d.text((W//2,6),T(f'同一场景，各方法（按仿真时间同步，{tmax/secs:.0f} 倍速）',f'Same scene, each method (synchronised by simulated time, {tmax/secs:.0f}× speed)'),font=F(20,True),fill=INK,anchor='mt')
        for k,(e,g) in enumerate(zip(eps,gens)):
            fr=next(g).crop(CROP).resize((fw,fh),Image.LANCZOS);px,py=pos[k]
            im.paste(fr,(px,py));t=min(tt[j],e.ft[-1]);kf=float(np.interp(t,e.t,e.kf))
            d.rectangle([px,py+fh,px+fw,py+fh+32],fill=(255,255,255))
            d.text((px+6,py+fh+3),FC.mname(e.m),font=F(18,True),fill=hexrgb(C[e.m]))
            d.text((px+fw-6,py+fh+5),T(f'刀力 {kf:4.2f} N',f'knife {kf:4.2f} N')+'   '+e.skill_at(t),font=F(15),fill=INK,anchor='ra')
            if tt[j]>=e.ft[-1]:
                ok,txt=outs[k];col=GREEN if ok else RED;d.rectangle([px,py+fh-40,px+fw,py+fh],fill=col)
                d.text((px+fw//2,py+fh-20),txt,font=F(16,True),fill=(255,255,255),anchor='mm')
        if PREVIEW:tag(d,y=H-30)
        last=im;yield im
    for _ in range(int(hold_s*FPS)):yield last

def write(frames,out):
    out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp.mp4')
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
                        '-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-preset','medium','-movflags','+faststart',str(tmp)],stdin=subprocess.PIPE)
    n=0
    for im in frames:p.stdin.write(np.asarray(im.convert('RGB')).tobytes());n+=1
    p.stdin.close();p.wait();tmp.rename(out);return n

# ------------------------------------------------------------------------------------- selection
def typical_success(rows,m):
    for suite in ('S1','S2'):
        s=[r for r in rows if r['_method']==m and r['_suite']==suite and r.get('success')]
        if s:
            med=np.median([r['sim_seconds'] for r in s]);return sorted(s,key=lambda r:(abs(r['sim_seconds']-med),r['_path']))[0]
    return None

def typical_failure(rows,m):
    import v3_fig_e6_failures as E6
    return E6.pick(rows,m)[0]

def note(ep,kind,rule,out,frames,extra=''):
    r=ep.r;g=r.get('gpt') or {}
    txt=[f'{out.name} — {("v3 PREVIEW (development seed; GPT model gpt-6.2-sol; NOT a formal result)" if PREVIEW else T("v3 正式实验","v3 formal experiment"))}: {FC.mname(ep.m)}, {ep.scen()} ({kind})',
         f'source: {ep.d.relative_to(ROOT) if ep.d.is_relative_to(ROOT) else ep.d}/result.json; video: {ep.video} (unmodified frames, 10 Hz simulated time; cropped to the board region {CROP} and scaled)',
         f'selection rule: {rule}',
         f'outcome (unified evaluator): success={r.get("success")}, failure_reason={r.get("failure_reason")}, valid pieces {(r.get("eval") or {}).get("valid_pieces")}/{(r.get("eval") or {}).get("target_pieces")}',
         f'sim time {r.get("sim_seconds"):.1f} s; peak knife force {AGG.peak_force(r):.2f} N (100 Hz log); recoveries {r.get("recoveries")}'+
         (f'; GPT calls {g.get("calls")}, wait {g.get("latency_s_total",0):.1f} s (simulation paused, not in the video)' if g.get('calls') else ''),
         f'overlay: method, scenario, current skill, knife / hold force (interpolated from timeseries), outcome at the end; {frames} frames at {FPS} fps, H.264'+extra]
    out.with_suffix('.txt').write_text('\n'.join(txt)+'\n')

def cmd_typical(a,rows):
    suf='EN' if FC.LANG=='en' else 'CN'
    for m in METHODS:
        for kind,pick,rule in (('typical success',typical_success,'successful S1 trial with sim time closest to the method median (ties: path order); S2 if no S1 success'),
                               ('typical failure',typical_failure,'most common failure category among failed S1+S2 trials (S3 if none), first trial in path order (same as figure E6)')):
            r=pick(rows,m)
            if r is None:print(m,kind,'none');continue
            ep=ok_ep(a.root,r)
            if ep is None:print(m,kind,'no video',r['_path']);continue
            out=Path(a.out)/f"V3_{'preview_' if PREVIEW else ''}{m}_{kind.replace(' ','_')}_{suf}.mp4"
            if out.exists() and not a.force:print('exists',out);continue
            n=write(single_frames(ep),out);note(ep,kind,rule,out,n);print(out,n,r['_path'])

def ok_ep(root,r):
    try:
        e=Ep(root,r);return e if e.video else None
    except Exception:return None

def cmd_demo(a,rows):
    S={} if PREVIEW else json.loads((Path(a.agg)/'summary.json').read_text())['groups']
    ag3=[r for r in rows if r['_method']=='AG' and r['_suite']=='S3']
    by={};[by.setdefault(r['_group'],[]).append(r) for r in ag3]
    s3=None
    if by:
        best=sorted(by,key=lambda g:(-sum(bool(r.get('success')) for r in by[g]),g))[0];ok=sorted([r for r in by[best] if r.get('success')],key=lambda r:r['_path'])
        s3=ok[0] if ok else None
    s2c=[r for r in rows if r['_method']=='AG' and r['_suite']=='S2' and r.get('success')]
    s2c=sorted(s2c,key=lambda r:(not (r.get('recoveries') or 0)>0,r['_path']));s2=s2c[0] if s2c else None
    ref=s2 or typical_success(rows,'AG')
    comp=[r for m in METHODS for r in rows if ref and r['_method']==m and r['_suite']==ref['_suite'] and r['_group']==ref['_group'] and r.get('seed')==ref.get('seed')]
    frames=[];parts=[]
    frames+=card([(T('双臂切鸡胸','Dual-arm chicken-breast cutting'),46,(255,255,255)),
                  (T('右臂持刀、左臂压持；可变形组织、外部扰动、新指令','knife on the right arm, support pad on the left; deformable tissue,'),24,(200,210,225)),
                  (T('','disturbances and new natural-language instructions'),24,(200,210,225)),
                  (T('GPT 规划器（agentic）vs 固定状态机 vs Diffusion Policy','GPT planner (agentic) vs fixed state machine vs Diffusion Policy'),22,(150,190,240))],3.)
    def seg(r,secs,label):
        try:ep=Ep(a.root,r)
        except Exception as ex:parts.append(f'{label}: {r["_path"]} SKIPPED ({ex})');return []
        if ep.video is None:parts.append(f'{label}: {r["_path"]} SKIPPED (no video)');return []
        sp=max(1.,ep.ft[-1]/secs);parts.append(f'{label}: {r["_path"]} ({sp:.0f}x)')
        return list(single_frames(ep,speed=round(sp),hold_s=1.2,extra_note=label))
    if s3:frames+=seg(s3,6.,T('新指令（S3）：','new instruction (S3): ')+FC.kname(s3['_group']))
    if s2:frames+=seg(s2,6.,T('扰动场景（S2）：','disturbance (S2): ')+FC.kname(s2['_group']))
    if len(comp)>=2:
        eps=[e for e in (ok_ep(a.root,r) for r in comp) if e][:4]
        if len(eps)<2:comp=[]
    if len(comp)>=2:frames+=list(grid_frames(eps,6.,hold_s=1.5));parts.append('comparison: '+', '.join(e.r['_path'] for e in eps))
    if PREVIEW:
        lines=[(T('预览结果（开发种子，每格 1 个回合，不是正式结果）','Preview outcomes (development seeds, one episode each, not formal results)'),28,(255,255,255))]
        for m in METHODS:
            oc=[f"{ {'S1':'P1 nominal','S2':'P2 push'}[r['_suite']]}: {'success' if r.get('success') else 'failure'}" for r in sorted(rows,key=lambda r:r['_suite']) if r['_method']==m]
            if oc:lines.append((f"{FC.mname(m)} — "+', '.join(oc),22,hexrgb(C[m])))
        lines.append((T('正式结果见论文','formal results: see paper'),18,(180,190,205)))
        S={}
    else:lines=[(T('正式实验结果（统一评估器，Wilson 95% 区间）','Formal results (unified evaluator, Wilson 95% interval)')+f' — snapshot {time.strftime("%H:%M",time.localtime((Path(a.agg)/"summary.json").stat().st_mtime))} EST',28,(255,255,255))]
    HOLD=Path.home()/'Documents/chicken_cutting/v3_jobs/state'
    for suite in ('S1','S2'):
        for m in METHODS:
            g=S.get(f'{suite}/{m}/ALL')
            if g and g['n']:
                # valid-trial basis (DEVIATIONS D1): API_ERROR (account out of credits) not in n, listed as +N
                na=g.get('api_error_trials',0);nv=g.get('valid_n',g['n']);kv=g.get('valid_successes',g['successes']);e=g.get('expected')
                st='' if e is None or g['n']>=e else (T(f'（已停 {g["n"]}/{e}，D1）',f' (stopped at {g["n"]} of {e}, D1)') if m=='AG' and (HOLD/f'w1_{suite}_AG.hold').exists() else T(f'（进行中 {g["n"]}/{e}）',f' (in progress, {g["n"]} of {e})'))
                ae=T(f'，+{na} 个 API_ERROR',f', +{na} API_ERROR') if na else ''
                if not nv:lines.append((f"{suite} {FC.mname(m)}: "+T('没有有效 trial','no valid trial')+f"{ae}{st}",20,hexrgb(C[m])));continue
                lo,hi=g['valid_wilson95'] if na else g['wilson95']
                lines.append((f"{suite} {FC.mname(m)}: {kv}/{nv} [{100*lo:.0f}–{100*hi:.0f}%]{ae}{st}",20,hexrgb(C[m])))
    if not PREVIEW:
        for m in METHODS:
            k=n=ae=0
            for key,g in S.items():
                if key.startswith(f'S3/{m}/') and not key.endswith('/ALL'):k+=g['successes'];n+=g.get('valid_n',g['n']);ae+=g.get('api_error_trials',0)
            if n:lines.append((f"S3 {FC.mname(m)}: {k}/{n} "+T('（新指令，能力覆盖）','(new instructions, capability)')+(T(f'，+{ae} 个 API_ERROR',f', +{ae} API_ERROR') if ae else ''),20,hexrgb(C[m])))
        if any(g.get('api_error_trials',0) for g in S.values()):
            lines.append((T('有效 trial 口径：API_ERROR（OpenAI 账户额度用完，GPT 未作决策）不计入 n，单列 +N（DEVIATIONS D1）',
                            'valid trials only: API_ERROR (OpenAI account out of credits, GPT made no decision) left out of n, listed as +N (DEVIATIONS D1)'),16,(240,160,150)))
    frames+=card(lines,4.)
    out=Path(a.out)/f"V3_{'preview_' if PREVIEW else ''}demo_{'EN' if FC.LANG=='en' else 'CN'}.mp4";n=write(iter(frames),out)
    out.with_suffix('.txt').write_text('\n'.join([f'{out.name} — v3 {"PREVIEW (development seeds 40100/40101, GPT gpt-6.2-sol, NOT formal results) " if PREVIEW else ""}demo ({n/FPS:.1f} s, {FPS} fps, H.264, 1280x720)',
        'storyline: problem card -> AG on a new S3 instruction -> AG in an S2 disturbance -> same scene by each method -> real formal numbers (aggregate summary.json)',
        'segments: '+'; '.join(parts),'selection rules: see scripts/v3_video_clips.py docstring (fixed rules, no picking)',
        'frames: unmodified overview recordings (10 Hz simulated time); GPT waits not shown (simulation paused)'])+'\n');print(out,n/FPS,'s');print(parts)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('cmd',choices=['typical','demo']);ap.add_argument('--lang',default='en');ap.add_argument('--en',action='store_true')
    ap.add_argument('--root',default=str(ROOT/'evidence/v3/formal'));ap.add_argument('--agg',default=str(ROOT/'evidence/v3/aggregate'))
    ap.add_argument('--out',default=str(FC.VIDEOS));ap.add_argument('--force',action='store_true');ap.add_argument('--preview',action='store_true',help='root is a preview tree (dev seeds): tag every frame')
    a=ap.parse_args();global PREVIEW;PREVIEW=a.preview
    FC.LANG=a.lang;rows,_=AGG.load(a.root)
    (cmd_typical if a.cmd=='typical' else cmd_demo)(a,rows)

if __name__=='__main__':main()
