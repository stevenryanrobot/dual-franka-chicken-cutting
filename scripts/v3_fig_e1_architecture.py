"""E1: v2/v3 overall architecture (replaces the v1 'proposed' pipeline figure).

  .venv/bin/python scripts/v3_fig_e1_architecture.py   -> ~/Documents/chicken_cutting/figs/v3/E1_architecture.{png,svg,pdf}

All facts in the boxes come from the code / config / v2-v3 records:
fillet mesh sizes from assets/fillet/fillet_v1.npz, rates from Config, model name from the GPT trace.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import matplotlib.pyplot as plt
import v3_fig_common as FC
from v3_fig_common import L
MODEL='gpt-6-astra';MODEL_PREVIEW='gpt-6.2-sol'   # formal-run model (BOSS 21:43 decision); preview model
from v3_fig_common import setup_font,box,text,arrow,route,save,check_text_overlap,INK,MUTED,C,ROOT

def facts():
    from dualcut.config import Config
    c=Config.load(tissue_model='fillet') if 'tissue_model' in Config.__dataclass_fields__ else Config.load()
    z=np.load(ROOT/'assets/fillet/fillet_v1.npz');T=z['tets']
    E=set()
    for t in T:
        for i in range(4):
            for j in range(i+1,4):E.add(tuple(sorted((int(t[i]),int(t[j])))))
    return {'nodes':len(z['nodes']),'tets':len(T),'edges':len(E),'dt_ms':1000*c.dt,'control_hz':c.control_hz,'camera_hz':c.camera_hz,
            'w':c.image_width,'h':c.image_height,'k_ratio':c.fl_k_ratio,'gc_ratio':c.fl_gc_ratio,'sep':c.fl_sep_mass_fraction,
            'slip_mm':12,'kerf_mm':1000*c.fl_verify_min_kerf,'model':c.tissue_model}

def main():
    FC.set_lang();setup_font();F=facts()
    W,H=1920,1080
    fig,ax=plt.subplots(figsize=(19.2,10.8));fig.patch.set_facecolor('white')
    ax.set(xlim=(0,W),ylim=(H,0));ax.axis('off');fig.subplots_adjust(0,0,1,1)
    text(ax,960,40,L('双 Franka 鸡胸切割系统架构（v2 物理/感知 + v3 真实 GPT 规划器与三个基线）','Dual-Franka chicken-breast cutting: system architecture'),24,weight='bold')
    text(ax,960,78,L('同一仿真、同一技能库 / IK 伺服 / 看门狗；方法只在"上层决策"不同','v2 physics / perception + v3 real GPT planner and three baselines — same simulation, skills, IK servo and watchdog; methods differ only in the decision layer'),14,MUTED)
    X1,W1,X2,W2,X3,W3=30,500,615,560,1260,630
    for x,w,t in ((X1,W1,L('① 上层决策（被比较的方法）','① Decision layer (compared methods)')),(X2,W2,L('② 技能层 + 本地闭环（三方法共用）','② Skills + local closed loops (shared)')),(X3,W3,L('③ 仿真与传感（MuJoCo 主后端）','③ Simulation and sensing (MuJoCo)'))):
        box(ax,x,105,w,42,fc='#eef2f7',ec='#eef2f7',r=8);text(ax,x+w/2,126,t,15,'#2f4a6d','bold')
    def card(x,y,w,h,title,body,col,fc,lw=2.0,ls='-',tsize=15.5,bsize=12.2,left=True):
        bsize=bsize*L(1,.94);box(ax,x,y,w,h,fc=fc,ec=col,lw=lw,ls=ls);text(ax,x+w/2,y+24,title,tsize,col if col not in ('#8aa0b8','#9aa4b0') else INK,'bold')
        if body:
            if left:text(ax,x+18,y+48,body,bsize,INK,ha='left',va='top')
            else:text(ax,x+w/2,y+48,body,bsize,MUTED,va='top')
    # column 1
    card(X1,165,W1,265,L('Agentic：GPT 规划器（真实调用）','Agentic: GPT planner (real API calls)'),
         L(f'• {MODEL}（正式实验；预览 {MODEL_PREVIEW}），Responses API\n'
         '• 工具 execute_skill{skill, cut_position, reason}\n'
         '• 输入：结构化状态（视觉估计、力、上一技能结果、\n   允许技能、自然语言指令），不给仿真真值\n'
         '• 只在技能边界选下一个技能（约 1–2 s/次）\n'
         '• 故障（滑移 / 视觉丢失）时可选 recover\n'
         '• 非法选择被执行器拒绝 → 返回模型重选（计数）',
         f'• {MODEL} (formal; preview {MODEL_PREVIEW}), Responses API\n'
         '• tool execute_skill{skill, cut_position, reason}\n'
         '• input: structured state (vision estimate, forces,\n   last skill result, allowed skills, instruction);\n   no simulator ground truth\n'
         '• picks the next skill only at skill boundaries (~1–2 s)\n'
         '• may choose recover after slip / vision loss\n'
         '• illegal choices rejected by the executor → re-select'),C['AG'],'#eaf1fc',2.4,tsize=16.5)
    card(X1,450,W1,150,L('基线 1：固定状态机 SM（RulePlanner）','Baseline 1: fixed state machine SM'),
         L('• 固定转移：观测→压持→对刀→切→抬刀→验证→释放\n'
         '• 已编码规则：未分离 → 沿原线重切（≤2 次）；\n   滑移 / 视觉丢失 → recover\n'
         '• = "没有大模型"的同一系统',
         '• fixed skill order (observe → … → release)\n'
         '• coded rules: not separated → re-cut (≤2);\n   slip / vision loss → recover\n'
         '• = the same system without an LLM'),C['SM'],'#fdf1e6',2.4)
    card(X1,620,W1,200,L('基线 2/3：Diffusion Policy（端到端）','Baselines 2/3: Diffusion Policy (end-to-end)'),
         L('• CNN 1D U-Net 扩散策略，动作块 + 滚动时域\n'
         '• DP-state：关节角 / TCP 位姿 / 两腕六维力 / 上一动作\n'
         '• DP-image：再加 top 相机 RGB + 深度（ResNet18）\n'
         '• 10 Hz 直接输出两臂 TCP 目标（xyz+偏航）+ 结束标志\n'
         '• 演示 = SM 在随机场景录制的成功回合',
         '• CNN 1D U-Net diffusion policy, action chunks,\n   receding horizon\n'
         '• DP-state: joints / TCP poses / both wrist F/T / last action\n'
         '• DP-image: + top camera RGB + depth (ResNet18)\n'
         '• 10 Hz TCP targets for both arms (xyz+yaw) + end flag\n'
         '• demos = successful SM episodes in randomized scenes'),C['DPstate'],'#e9f6f0',2.4)
    # column 2
    card(X2,165,W2,95,L('无标记感知（RGB-D，无标记点）','Markerless perception (RGB-D)'),
         L('颜色 + 高于砧板深度分割 → PCA 长轴 → 过质心的横切线；\n切线取压板接触前的无遮挡观测',
           'colour + above-board depth segmentation → PCA long axis →\ntransverse cut line through the centroid (unoccluded view)'),'#8aa0b8','#f4f7fb',1.6,bsize=11.8,left=False)
    box(ax,X2,280,W2,255,fc='#f4f7fb',ec='#8aa0b8',lw=1.6)
    text(ax,X2+W2/2,304,L('参数化技能库 SkillExecutor（守卫合法转移）','Parameterized skill library (guarded transitions)'),15.5,INK,'bold')
    skills=['observe','stabilize','align','cut','retract','verify','release','recover']
    cn=['观测','压持','对刀','切割','抬刀','验证','释放','恢复']
    for i,(s_,c_) in enumerate(zip(skills,cn)):
        x=X2+18+(i%4)*133;y=330+(i//4)*62
        box(ax,x,y,122,52,fc='white',ec='#b4c2d2',r=8,z=4)
        if FC.LANG=='en':text(ax,x+61,y+26,s_,12.5,INK,'bold')
        else:text(ax,x+61,y+16,s_,12,INK,'bold');text(ax,x+61,y+37,c_,11,MUTED)
    text(ax,X2+W2/2,482,L('verify = vision_probe：压板拖动支撑半块，自由半块不跟随\n且整条切线切缝张开 ≥%.1f mm 才判"已分离"（不读仿真真值）','verify = vision_probe: pad drags the support half; "separated" only if the\nfree half does not follow AND the kerf is ≥%.1f mm open along the whole line')%F['kerf_mm'],L(11.3,10.6),MUTED,va='top' if False else 'center')
    card(X2,555,W2,115,L('本地连续闭环（%d Hz，不经过大模型）','Local continuous control (%d Hz, no LLM in the loop)')%F['control_hz'],
         L('切割：腕部力导纳进给 + 往复锯切 + 视觉切缝跟踪；\n切割中滑移 >%d mm → TISSUE_SLIP 故障；压持：压板法向力导纳',
           'cut: force-admittance feed + sawing + visual seam tracking;\nslip >%d mm → TISSUE_SLIP fault; hold: pad force admittance')%F['slip_mm'],'#d98c5f','#fff6f0',1.8,bsize=11.8,left=False)
    card(X2,690,W2,130,L('IK + 关节位置伺服 ＋ 看门狗 guard()','IK + joint position servo + watchdog'),
         L('刀 / 压板过载、禁止接触、关节限位、非有限状态、\n组织不稳定、120 s 超时 → 立即停止，计为失败\n（所有方法相同）',
           'knife / pad overload, forbidden contact, joint limits,\nnon-finite state, tissue instability, 120 s timeout\n→ stop, counted as failure (same for all methods)'),'#9aa4b0','#f7f7f7',1.6,bsize=11.8,left=False)
    # column 3
    card(X3,165,W3,170,L('双 Franka Panda + 工具 + 传感器','Two Franka Panda arms + tools + sensors'),
         L('• 右臂：knife_6 刀（法兰 + 30° 支架安装），刃口 TCP\n'
         '• 左臂：压板（压持支撑半块）\n'
         f'• 两腕六维力/力矩传感器（扣偏置）；物理步长 {F["dt_ms"]:g} ms\n'
         f'• 感知相机 top：RGB-D {F["w"]}×{F["h"]}，{F["camera_hz"]} Hz',
         '• right arm: knife_6 (flange + 30° bracket), edge TCP\n'
         '• left arm: support pad (holds the support half)\n'
         f'• 6-axis wrist F/T sensors (bias removed); physics step {F["dt_ms"]:g} ms\n'
         f'• perception camera top: RGB-D {F["w"]}×{F["h"]}, {F["camera_hz"]} Hz'),'#8aa0b8','#f4f7fb',1.6)
    card(X3,375,W3,235,L('鸡胸肉：四面体"颗粒-弹簧-损伤"模型','Chicken breast: tetrahedral spring–damage model'),
         L(f'• 网格 fillet_v1：{F["nodes"]} 节点、{F["tets"]} 四面体、{F["edges"]} 条边\n'
         '• 每条四面体边 = 一根可损伤连接（弹簧 + 断裂能 Gc）\n'
         f'• 纤维各向异性：沿纤维刚度 ×{F["k_ratio"]:g}、Gc ×{F["gc_ratio"]:g}（合成值）\n'
         '• 只有刀刃扫过的连接累积损伤（过程区）\n'
         f'• 并查集判分离：≥2 块且各 ≥{100*F["sep"]:.0f}% 质量\n'
         '• v3：形状 / 尺寸 / 摩擦 / 刚度随机化',
         f'• mesh fillet_v1: {F["nodes"]} nodes, {F["tets"]} tetrahedra, {F["edges"]} edges\n'
         '• every tetrahedron edge = a damageable link (spring + Gc)\n'
         f'• fibre anisotropy: stiffness ×{F["k_ratio"]:g}, Gc ×{F["gc_ratio"]:g} along fibre (synthetic)\n'
         '• only links swept by the blade edge accumulate damage\n'
         f'• union-find separation: ≥2 pieces, each ≥{100*F["sep"]:.0f}% of the mass\n'
         '• v3: shape / size / friction / stiffness randomized'),'#c9737b','#fbeff0',1.8)
    card(X3,627,W3,80,L('第二后端：Isaac Sim 已跑通（v2）','Second backend: Isaac Sim (v2, working)'),
         L('同一技能序列在 PhysX 下复现切割与验证（v3 正式对比只用 MuJoCo）','same skill sequence cuts and verifies in PhysX (v3 comparison uses MuJoCo only)'),'#6aa86a','#eef7ee',1.6,bsize=11.5,left=False)
    card(X3,722,W3,108,L('统一评估器（方法结束后，不参与决策）','Unified evaluator (after the method; not in the loop)'),
         L('断裂图真值：块数 / 额外肉条 / 切线误差 ≤8 mm；\n另跑评估器版 vision_probe（报告一致率）',
           'link-graph truth: pieces / extra strips / cut-line error ≤8 mm;\nplus a post-hoc vision_probe (agreement reported)'),'#9aa4b0','#f7f7f7',1.6,ls='--',bsize=11.5,left=False)
    # arrows: column 1 -> 2
    arrow(ax,(X1+W1,270),(X2,330),C['AG'],2.4);text(ax,566,262,L('选技能','skill'),11,C['AG'],'bold')
    arrow(ax,(X2,400),(X1+W1,340),C['AG'],1.5,ls='--');text(ax,572,402,L('结果\n+状态','result\n+state'),10.5,C['AG'])
    arrow(ax,(X1+W1,525),(X2,470),C['SM'],2.4);text(ax,560,548,L('选技能','skill'),11,C['SM'],'bold')
    arrow(ax,(X1+W1,755),(X2,755),C['DPstate'],2.6);text(ax,572,730,L('TCP 目标','TCP target'),10.5,C['DPstate'],'bold')
    text(ax,572,782,L('绕过技能','no skills'),10,C['DPstate'])
    # column 2 internal
    for y0,y1 in ((260,280),(535,555),(670,690)):arrow(ax,(X2+W2/2,y0),(X2+W2/2,y1),'#6b7f95',1.6)
    # column 3 <-> 2 (no crossings)
    arrow(ax,(X3,212),(X2+W2,212),'#6b7f95',1.8);text(ax,1217,198,'RGB-D',10.5,MUTED)
    route(ax,[(X3,290),(1200,290),(1200,612),(X2+W2,612)],'#d98c5f',2.0);text(ax,1188,450,L('腕\n部\n力','wrist F/T'),10.5,'#b8643a','bold',rotation=L(0,90))
    route(ax,[(X2+W2,755),(1235,755),(1235,322),(X3,322)],'#6b7f95',1.8);text(ax,1248,540,L('关\n节\n指\n令','joint cmd'),10.5,MUTED,rotation=L(0,90))
    arrow(ax,(1575,335),(1575,375),'#6b7f95',1.6,style='<|-|>');text(ax,1590,355,L('刀-组织接触 / 过程区','knife–tissue contact / process zone'),10.5,MUTED,ha='left')
    # bottom
    box(ax,30,850,1860,130,fc='#fbfcfe',ec='#dde3ea',r=10)
    text(ax,960,874,L('两个时间尺度','Two time scales'),15,INK,'bold')
    text(ax,60,895,L('慢环（离散决策）：GPT / 状态机只在技能边界介入；仿真在边界暂停等待决策，GPT 等待时间单独统计并计入任务时间。\n'
                    '快环（连续控制）：力导纳、伺服、看门狗都在本地 %d Hz 闭环，大模型延迟不进入力控回路。\n'
                    'DP 没有技能边界：每 0.1 s 直接给两臂目标，但执行同一 IK 伺服和同一看门狗；结束由策略的结束标志或 120 s 超时决定。',
                    'Slow loop (discrete decisions): GPT / the state machine act only at skill boundaries; the simulation pauses for the decision and the GPT wait is reported and added to task time.\n'
                    'Fast loop (continuous control): force admittance, servo and watchdog run locally at %d Hz; LLM latency never enters the force loop.\n'
                    'DP has no skill boundaries: every 0.1 s it outputs targets for both arms, executed by the same IK servo and watchdog; it ends by its end flag or the 120 s limit.')%F['control_hz'],
         12.3,INK,ha='left',va='top')
    text(ax,960,1010,L('数字取自代码与配置（src/dualcut/config.py、assets/fillet/fillet_v1.npz）；"合成值"= 纤维各向异性比例是模型假设，不是实测鸡胸参数。','Numbers from code and config (src/dualcut/config.py, assets/fillet/fillet_v1.npz); "synthetic": fibre anisotropy ratios are model assumptions, not measured chicken parameters.'),11,MUTED)
    bad=check_text_overlap(fig)
    print('text overlaps:',bad)
    print([str(p) for p in save(fig,'E1_architecture')])

if __name__=='__main__':main()
