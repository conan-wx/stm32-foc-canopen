"""读取逐毫秒记录，原生绘制接收时标、覆盖窗口和控制门状态。"""
import sys,argparse
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 反馈时标 import Trial,DEFAULT,integer
from 画面 import *
RATE=20;SHOTS=(7,6,7,6);N=RATE*sum(SHOTS)
SETS=(('jitter_pass','burst_short'),('burst_equal_span','over_interval'),('jitter_pass','feedback_loss'),('no_permission','no_new_command'))
NAMES={'jitter_pass':'错拍到达','burst_short':'连续短间隔','burst_equal_span':'等长突发','over_interval':'间隔越界','feedback_loss':'握手后断流','no_permission':'没有授权','no_new_command':'没有新指令'}
STAGES={'locked':'锁定','ready':'等待就绪','on':'等待上电状态','enable_zero':'零给定使能','await_command':'等待新指令','running':'指令运行'}
GATES={'idle':'关闭','observing':'观察','handshake':'握手','released':'已放行'}
TITLES=('五帧到齐，为什么还不能放行？','首尾一样长，也不能跳过间隔检查','开始握手之后，断流会怎样？','授权和新指令，缺一个都不转交')
def cut(fr):
    t=(fr-1)/RATE
    for j,duration in enumerate(SHOTS):
        if t<duration:break
        t-=duration
    ss=((15,64),(15,63),(58,138),(10,142))[j];u=min(1,t/(duration*.84))
    return j,round(ss[0]+(ss[1]-ss[0])*u),t/duration
def scope(j):return (10,65) if j<2 else (0,145)
X0,X1=505,2386
def xp(k,j):
    a,b=scope(j);return round(X0+(max(a,min(b,k))-a)/(b-a)*(X1-X0))
@lru_cache(4)
def back(j):
    im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
    tx(im,100,55,'电机伺服   /   上位机仿真记录',35,GREEN,True)
    tx(im,97,132,TITLES[j],76,FG,True)
    tx(im,2462,64,f'0{j+1} / 04',35,F2,True,'r',True)
    tx(im,102,249,'同一横轴：主站接收时间（ms）。细刻线是已收反馈；只在新帧到达时标记。',34,F2)
    start,end=scope(j)
    for rid,(k,y,col) in enumerate(zip(SETS[j],(335,683),(GREEN,ORANGE))):
        d.rounded_rectangle((98,y,2460,y+308),radius=24,fill=DARK,outline=GRID,width=2)
        d.rounded_rectangle((124,y+49,136,y+94),radius=6,fill=col)
        tx(im,151,y+49,NAMES[k],44,col,True)
        tx(im,154,y+142,'低速门',27,F3);tx(im,154,y+206,'主站阶段',27,F3)
        for v in range(start,end+1):
            if v%5:continue
            x=xp(v,j);d.line((x,y+99,x,y+189),fill=(53,71,83) if v%10==0 else (39,55,69),width=1)
            if v%10==0:tx(im,x,y+195,str(v),23,F3,False,'c',True)
        d.line((X0,y+154,X1,y+154),fill=GRID,width=2)
    d.line((100,1062,2460,1062),fill=GRID,width=2)
    tx(im,2460,1353,'主机模型  /  未接入电机和 CAN 硬件',27,F3,False,'r')
    return im
def make(z,fr):
    j,t,progress=cut(fr);im=back(j).copy();d=ImageDraw.Draw(im);xcur=xp(t,j)
    tx(im,2460,145,f'{t:03d} ms',65,FG,True,'r',True)
    for k,y,col in zip(SETS[j],(335,683),(GREEN,ORANGE)):
        r=z.at(k,t);events=[e for e in z.events[k] if integer(e,'ms')<=t and integer(e,'ms')>=scope(j)[0]]
        tx(im,292,y+134,GATES[r['gate_state']],36,FG,True);tx(im,292,y+201,STAGES[r['master_stage']],30,FG)
        for e in events:
            v=integer(e,'rx_ms');x=xp(v,j);size=12 if v>=20 else 7
            # 10 ms 授权时刻收到的反馈作初始参考，不把它画为五帧之一。
            fc=col if v!=10 else F3
            d.line((x,y+122,x,y+151),fill=fc,width=4)
            d.ellipse((x-size,y+108-size,x+size,y+108+size),fill=fc)
            if j<2 and 20<=v<=60:tx(im,x,y+60,str(v),29,col,True,'c',True)
        d.line((xcur,y+96,xcur,y+173),fill=FG,width=2)
        d.polygon(((xcur-7,y+175),(xcur+7,y+175),(xcur,y+186)),fill=FG)
        tx(im,501,y+246,f"连续 {r['low_count']} 帧   /   覆盖 {r['span_ms']} ms",34,col,True)
        tx(im,1540,y+247,f"节点给定  {r['node_target_rpm']} r/min",33,FG,True)
    lines=(
      ('第一帧从收到的 20 ms 起算。','后面四次间隔允许 8–12 ms；最近五帧还须覆盖至少 40 ms。') if t<52 else
      ('下排已收齐五帧，首尾只跨 32 ms。','上排到 60 ms 覆盖 40 ms 才进入握手。两组收到的前五个有效低速值都是 20 r/min。')) if j==0 else (
      ('上排：五帧从 20 到 60 ms，最后一段挤到 4 ms。','下排：29 到 42 ms 相隔 13 ms。越过任一侧边界，都从当前帧重计。')) if j==1 else (
      ('两组都在 60 ms 打开握手；下排随后停止接收。','断流到 73 ms，资格撤销。上排持续接收；125 ms 接受新命令，130 ms 节点给定才变为 −240。')) if j==2 else (
      ('上排没获得授权。下排完成了零给定握手，但没有新的速度命令。','即使一直接收同样的低速反馈，两组的节点目标都维持 0 r/min。'))
    tx(im,100,1105,lines[0],48,FG,True);tx(im,101,1202,lines[1],34,F2)
    d.line((100,1320,2460,1320),fill=GRID,width=2);d.line((100,1320,100+int(2360*(j+progress)/4),1320),fill=GREEN,width=4)
    tx(im,100,1353,'负速度是命令值，不是实测转速。',27,F3)
    return im
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--csv',type=Path,default=DEFAULT);p.add_argument('--out',type=Path);p.add_argument('--preview',type=Path);p.add_argument('--still',type=Path);p.add_argument('--frame',type=int,default=1)
 a=p.parse_args();z=Trial(a.csv);fn=lambda i:make(z,i)
 if a.still:fn(a.frame).save(a.still)
 if a.out:encode(fn,N,RATE,a.out)
 if a.preview:preview(a.out,a.preview)
