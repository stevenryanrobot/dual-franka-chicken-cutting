#!/usr/bin/env python3
"""v3 preview: 2x2 comparison video (SM / GPT agentic / DP-state / DP-image)
for each preview scene, plus a GPT tool-call subtitle panel.

Inputs: evidence/v3/preview/<METHOD>_<SCENE>/{overview.mp4,frames.json,
timeseries.csv,result.json[,gpt_trace.json]}. Cells are synchronised by
SIMULATION time (the sim is paused during GPT calls; the panel shows the
call latency). A cell whose episode has ended holds its last frame.
Overlays are presentation only.
"""
import argparse,csv,json,subprocess,textwrap
from pathlib import Path
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont

METHODS=[('SM','SM 固定状态机'),('AG','GPT agentic（真实 GPT）'),('DPstate','DP-state（状态+力）'),('DPimage','DP-image（图像+状态+力）')]
SCENES=[('P1_normal','场景 P1：正常（分布内）'),('P2_slip','场景 P2：滑动扰动（2.5 N 推动 0.2 s）')]
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
CW,CH=640,480;PANEL=600;FPS=20;SIM_FPS=10   # 10 sim-fps shown at 20 fps = 2x speed

def font(sz):return ImageFont.truetype(FONT,sz,index=2)  # index 2 = SC in the Regular ttc

def load_cell(d):
    d=Path(d)
    if not (d/'result.json').exists():return None
    r=json.loads((d/'result.json').read_text())
    cap=cv2.VideoCapture(str(d/'overview.mp4'));frames=[]
    while True:
        ok,f=cap.read()
        if not ok:break
        frames.append(cv2.cvtColor(cv2.resize(f,(CW,CH)),cv2.COLOR_BGR2RGB))
    times=json.loads((d/'frames.json').read_text()) if (d/'frames.json').exists() else list(np.arange(len(frames))/SIM_FPS)
    if isinstance(times,dict):times=times.get('sim_time_s',times.get('sim_time',times.get('t')))
    n=min(len(frames),len(times));frames,times=frames[:n],np.asarray(times[:n],float)
    ts=[];fn=[]
    with (d/'timeseries.csv').open() as f:
        for row in csv.DictReader(f):ts.append(float(row['t']));fn.append(float(row['force_norm']))
    trace=json.loads((d/'gpt_trace.json').read_text()) if (d/'gpt_trace.json').exists() else None
    if isinstance(trace,dict):trace=trace.get('calls',trace.get('trace'))
    return {'r':r,'frames':frames,'times':times,'ts':np.array(ts),'fn':np.array(fn),'trace':trace}

def outcome(r):
    ok=r.get('success')
    ev=r.get('eval') or {}
    why=r.get('failure_reason') or r.get('failure')
    if ok:return '成功',(40,170,60),f"{ev.get('valid_pieces','?')} 块，无额外肉条"
    if why and str(why).startswith('END_FLAG'):
        why=f"策略自己给出结束标志，未切开（{ev.get('valid_pieces','?')}/{ev.get('target_pieces','?')} 块，断 {ev.get('broken_links_total','?')} 根连接）"
    detail=why or (f"块数 {ev.get('valid_pieces','?')}/{ev.get('target_pieces','?')}" if ev else '')
    return '失败',(210,50,40),str(detail)[:46]

def draw_cell(c,label,t):
    if c is None:
        img=Image.new('RGB',(CW,CH),(60,60,60));d=ImageDraw.Draw(img)
        d.text((20,20),label,font=font(26),fill=(255,255,255));d.text((20,220),'（无结果）',font=font(30),fill=(255,200,200));return img
    i=int(np.searchsorted(c['times'],t,side='right'))-1;i=max(0,min(i,len(c['frames'])-1))
    img=Image.fromarray(c['frames'][i]);d=ImageDraw.Draw(img)
    ended=t>c['times'][-1]+1e-6
    j=int(np.searchsorted(c['ts'],min(t,c['ts'][-1]),side='right'))-1;f=c['fn'][max(j,0)]
    d.rectangle([0,0,CW,74],fill=(0,0,0,150) if False else (25,25,25))
    d.text((12,4),label,font=font(24),fill=(255,255,255))
    word,col,det=outcome(c['r'])
    d.text((12,40),f"t={min(t,c['times'][-1]):5.1f} s   刀力 |F| = {f:4.2f} N",font=font(21),fill=(230,230,140))
    d.rounded_rectangle([CW-170,6,CW-8,68],radius=8,fill=col);d.text((CW-155,12),'最终 '+word,font=font(26),fill=(255,255,255))
    d.rectangle([0,CH-34,CW,CH],fill=(25,25,25));d.text((12,CH-31),('[回合已结束] ' if ended else '')+det,font=font(19),fill=(255,255,255))
    return img

def pxwrap(text,f,width):
    lines=[];cur=''
    for ch in text:
        if f.getlength(cur+ch)>width:
            cut=cur.rfind(' ') if ' ' in cur[-15:] else -1
            if cut>0:lines.append(cur[:cut]);cur=cur[cut+1:]+ch
            else:lines.append(cur);cur=ch
        else:cur+=ch
    return lines+([cur] if cur else [])

def draw_panel(c,t,title):
    img=Image.new('RGB',(PANEL,2*CH),(245,245,240));d=ImageDraw.Draw(img)
    d.text((16,10),'GPT 工具调用记录（execute_skill）',font=font(26),fill=(20,20,20))
    d.text((16,46),title,font=font(19),fill=(90,90,90))
    if c is None or not c['trace']:
        d.text((16,100),'（无 GPT 记录）',font=font(22),fill=(150,0,0));return img
    y=84;calls=[e for e in c['trace'] if float(e.get('sim_time',0))<=t+1e-6]
    model=c['trace'][0].get('model','')
    d.text((16,y),f'模型 {model}；已调用 {len(calls)}/{len(c["trace"])} 次',font=font(19),fill=(40,40,120));y+=34
    for e in calls[-9:]:
        skill=e.get('skill') or e.get('choice');lat=e.get('latency_s',e.get('latency'));
        head=f"t={float(e.get('sim_time',0)):5.1f}s [{e.get('state','')}] → {skill}"+(f"  ({float(lat):.1f} s)" if lat is not None else '')
        if e.get('illegal'):head+='  非法,被拒'
        d.text((16,y),head,font=font(20),fill=(0,90,0) if not e.get('illegal') else (180,0,0));y+=28
        for line in pxwrap(str(e.get('reason','')),font(17),PANEL-50)[:3]:
            d.text((34,y),line,font=font(17),fill=(60,60,60));y+=23
        y+=6
        if y>2*CH-40:break
    return img

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',default='evidence/v3/preview')
    p.add_argument('--out',default=str(Path.home()/'Documents/chicken_cutting/videos/v3/PREVIEW_compare.mp4'));a=p.parse_args()
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);raw=out.with_suffix('.raw.mp4')
    W,H=2*CW+PANEL,2*CH+60
    vw=cv2.VideoWriter(str(raw),cv2.VideoWriter_fourcc(*'mp4v'),FPS,(W,H))
    for sk,stitle in SCENES:
        cells={m:load_cell(Path(a.root)/f'{m}_{sk}') for m,_ in METHODS}
        T=max([c['times'][-1] for c in cells.values() if c]+[1.])
        # title card 2 s
        card=Image.new('RGB',(W,H),(30,30,30));d=ImageDraw.Draw(card)
        d.text((60,H//2-80),'v3 预览：四种方法同场景对比',font=font(44),fill=(255,255,255))
        d.text((60,H//2),stitle,font=font(36),fill=(240,220,120))
        d.text((60,H//2+60),'按仿真时间同步，2 倍速；GPT 调用时仿真暂停（延迟见右栏）。合成组织模型，非真实鸡肉标定。',font=font(22),fill=(200,200,200))
        for _ in range(2*FPS):vw.write(cv2.cvtColor(np.asarray(card),cv2.COLOR_RGB2BGR))
        for t in np.arange(0,T+2.,1/SIM_FPS):
            canvas=Image.new('RGB',(W,H),(10,10,10))
            for k,(m,lab) in enumerate(METHODS):
                canvas.paste(draw_cell(cells[m],lab,t),((k%2)*CW,60+(k//2)*CH))
            canvas.paste(draw_panel(cells['AG'],t,stitle),(2*CW,60))
            d=ImageDraw.Draw(canvas);d.text((14,12),stitle+f'   仿真时间 {t:5.1f} s',font=font(28),fill=(255,255,255))
            vw.write(cv2.cvtColor(np.asarray(canvas),cv2.COLOR_RGB2BGR))
    vw.release()
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(raw),'-c:v','libx264','-pix_fmt','yuv420p','-crf','23',str(out)],check=True);raw.unlink()
    print(out)

if __name__=='__main__':main()
