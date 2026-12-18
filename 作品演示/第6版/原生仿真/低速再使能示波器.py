"""第6版：模型轴速、节点给定和主站低速计数。窗口与录像共用 draw()。"""
from pathlib import Path
import sys,argparse,subprocess,math
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 读数 import Data,DEFAULT,tm,shaft,target,received,low,status,val,integer

W,H,FPS,N=2560,1440,24,576
BG='#111d24';CARD='#1b2c32';LINE='#385157';HI='#eef5e7';TXT='#b8ccc6';MUT='#86a59e'
MINT='#91ecd0';YEL='#f4be70';RED='#ff9080';BLUE='#86b6ea';DIM='#29453f'
@lru_cache(None)
def font(size,bold=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',size,index=2)
def tx(d,x,y,s,n=38,c=HI,b=False,a='lt'):
    d.text((x,y),s,font=font(n,b),fill=c,anchor=a)
def card(d,xy):
    d.rounded_rectangle(xy,18,fill=CARD,outline=LINE,width=2)
def nprint(v):
    return (f'{v:+.1f}' if abs(v)>=.05 else '0.0').replace('-','−')
def state_name(r):
    return {0x40:'禁用',0x21:'就绪',0x23:'接通',0x27:'已使能',8:'故障'}.get(status(r),str(r['node_status_hex']))
class Scope:
    def __init__(self,data):
        self.d=data;self.zh=('故障时的轴速','有门槛和无门槛','连续五次低速反馈','给新指令之后')
        self.static=[self.bg(j) for j in range(4)]
    def domain(self,j):
        return [(self.d.fault-220,self.d.early+85),(self.d.early-110,self.d.zero+100),(self.d.zero-15,self.d.ena+15),(self.d.new-75,min(self.d.end,self.d.new+450))][j]
    def xy(self,j,t,v):
        a,b=self.domain(j); lim=(55 if j==2 else 825)
        return (int(180+(t-a)/(b-a)*1345),int(555-max(-lim,min(lim,v))/lim*235))
    def bg(self,j):
        im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
        tx(d,90,63,'无刷伺服  /  第六版',40,MINT,True);tx(d,90,141,self.zh[j],87,HI,True)
        tx(d,2470,73,'主机闭环仿真  ·  无实机数据',37,TXT,False,'rt')
        card(d,(76,280,1608,965));card(d,(1640,280,2484,965));card(d,(76,997,2484,1310))
        tx(d,142,321,'模型轴速与节点给定',44,HI,True);tx(d,450,379,'r/min',32,MUT,False,'rt')
        for y in ([-40,-20,0,20,40] if j==2 else [-600,-300,0,300,600]):
            Y=self.xy(j,0,y)[1];d.line((180,Y,1525,Y),fill=LINE,width=2);tx(d,171,Y,str(y).replace('-','−'),24,MUT,False,'rm')
        a,b=self.domain(j);tick=10 if j==2 else (1000 if b-a>1000 else 100)
        if b-a<130:tick=20
        for t in range(math.ceil(a/tick)*tick,math.floor(b/tick)*tick+1,tick):
            X=self.xy(j,t,0)[0];d.line((X,390,X,795),fill=LINE,width=1);tx(d,X,809,(f'{t/1000:.2f}' if j==2 else f'{t/1000:.1f}'),23,MUT,False,'mt')
        tx(d,1520,861,'试验时间  /  s',24,MUT,False,'rt')
        for x,s,c in ((145,'模型轴速',MINT),(417,'节点速度给定',YEL),(789,'整数反馈：低速门输入' if j==2 else '无门槛对照：模型轴速',BLUE)):
            d.line((x,914,x+50,914),fill=c,width=5);tx(d,x+65,899,s,26,TXT)
        tx(d,1697,324,'当前采样',45,HI,True)
        tx(d,1697,420,'模型轴速',29,MUT);tx(d,1697,580,'节点给定',29,MUT)
        tx(d,1697,748,'节点状态',29,MUT);tx(d,1697,854,'接收反馈',29,MUT)
        tx(d,137,1040,'低速门',44,HI,True);tx(d,137,1122,'条件：新收到的整数反馈绝对值 ≤ 30 r/min',34,TXT)
        tx(d,137,1190,'每个新反馈周期 10 ms；需要连续五个周期。',30,MUT)
        tx(d,86,1373,'青线来自电机平均模型；橙线是节点已接受的给定。时间段之间有切换。',28,MUT)
        return im
    def draw(self,f):
        j,u,t=self.d.cut(f,N);r=self.d.at('gated',t);raw=self.d.at('v5_baseline',t)
        im=self.static[j].copy();d=ImageDraw.Draw(im);a,b=self.domain(j)
        for group,fn,color,step in [('gated' if j==2 else 'v5_baseline',(lambda z:val(z,'tpdo_rpm')) if j==2 else shaft,BLUE,j==2),('gated',shaft,MINT,False),('gated',target,YEL,True)]:
            seq=[self.d.at(group,a)]+[v for v in self.d.groups[group] if a<tm(v)<=t]
            pts=[];last=None
            for k,item in enumerate(seq):
                tt=a if k==0 else tm(item);y=fn(item)
                if last is not None and step:pts.append(self.xy(j,tt,last))
                pts.append(self.xy(j,tt,y));last=y
            if pts:
                pts.append(self.xy(j,min(t,b),last));d.line(pts,fill=color,width=5,joint='curve')
        x=self.xy(j,t,0)[0];d.line((x,409,x,792),fill=TXT,width=2)
        tx(d,2370,421,f'{tm(r)/1000:0.3f} s',34,MUT,False,'rt')
        tx(d,1697,472,nprint(shaft(r)),70,MINT,True)
        tx(d,1697,633,nprint(target(r)),70,YEL,True)
        tx(d,2375,746,state_name(r),41,HI,True,'rt')
        fdb=r['tpdo_rpm'];tx(d,2375,852,(f'{fdb} r/min' if received(r) else '本周期无帧'),40,HI,False,'rt')
        count=min(5,max(0,low(r)));on=(status(r)==0x27)
        for i in range(5):
            X=1092+i*112;d.rounded_rectangle((X,1073,X+93,1160),11,fill=MINT if i<count else DIM)
            tx(d,X+46,1115,str(i+1),43,BG if i<count else MUT,True,'mm')
        tx(d,1092,1197,('最后资格  5 / 5' if t>=self.d.ready else '前次资格  5 / 5' if count==5 and t<self.d.fault else f'当前计数  {count} / 5'),31,MINT if count else MUT)
        if j==3:
            Y=1084
            for c,n in [('no_new_command','无新命令'),('external_drive','外力驱动'),('missing_feedback','反馈缺失')]:
                z=self.d.at(c,t);tx(d,1778,Y,n,25,TXT);tx(d,2375,Y,f'{state_name(z)}  /  给定 {target(z)}',29,HI,False,'rt');Y+=63
        else:
            tx(d,1800,1078,'无门槛对照',32,BLUE,True)
            tx(d,1800,1148,f'{state_name(raw)}  ·  给定 {target(raw)} r/min',32,TXT)
            tx(d,1800,1207,f'对照轴速 {nprint(shaft(raw))} r/min',30,MUT)
        hint=('给定已清零，惯性仍使转轴继续转动' if self.d.fault<=t<self.d.auth else '重新授权，低速计数尚未开始' if self.d.auth<=t<self.d.early else '早到的 −240 指令已拒绝，不排队' if self.d.early<=t<self.d.zero else '五个新反馈已齐，等待节点确认' if self.d.ready<=t<self.d.ena else '零给定使能，仍要单独发新命令' if self.d.ena<=t<self.d.new else '新命令生效' if t>=self.d.new else '')
        if hint:tx(d,1535,323,hint,26,MINT,False,'rt')
        tx(d,2470,1368,f'{j+1} / 4',31,MINT,True,'rt')
        return im

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',type=Path,default=DEFAULT);p.add_argument('--video',type=Path);p.add_argument('--frame',type=int,default=0);p.add_argument('--image',type=Path);p.add_argument('--window',action='store_true');a=p.parse_args()
    scope=Scope(Data(a.csv))
    if a.image:scope.draw(a.frame).save(a.image)
    if a.video:
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s:v',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(a.video)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            for f in range(N):enc.stdin.write(scope.draw(f).tobytes())
            enc.stdin.close()
            if enc.wait():raise SystemExit('录像编码失败')
    if a.window or not(a.image or a.video):
        import tkinter as tk
        from PIL import ImageTk
        s=tk.Tk();s.title('低速门与模型轴速');lab=tk.Label(s);lab.pack()
        def redraw(i):
            if not s.winfo_exists():return
            lab.im=ImageTk.PhotoImage(scope.draw(i).resize((1280,720),Image.Resampling.LANCZOS));lab.configure(image=lab.im)
            s.after(round(1000/FPS),redraw,(i+1)%N)
        redraw(0);s.mainloop()
if __name__=='__main__':main()
