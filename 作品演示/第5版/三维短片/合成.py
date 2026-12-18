"""在 Blender 原生 1440p 帧上标注试验时钟和节点给定，并编码无声 MP4/WebP。"""
import argparse, bisect, csv, math, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from 镜头时序 import setup

W,H=2560,1440
INK=(10,19,32);TXT=(242,244,247);SMOKE=(179,194,209);TEAL=(116,235,190)
AMBER=(249,200,127);PINK=(246,124,121);ICE=(133,205,250);LILAC=(186,169,255)
FROOT=Path('/usr/share/fonts/opentype/noto')
@lru_cache(maxsize=None)
def font(n,weight):
    path=FROOT/('NotoSansCJK-'+('Bold' if weight else 'Regular')+'.ttc')
    return ImageFont.truetype(str(path),n,index=2)
def clip(x,lo=0,hi=1):return min(max(x,lo),hi)
def window(img,start,end,top,bottom,base=INK):
    ht=end-start
    alpha=Image.new('L',(1,ht))
    alpha.putdata([round(top+(bottom-top)*i/max(1,(ht-1))) for i in range(ht)])
    img.paste(base,(0,start,W,end),alpha.resize((W,ht)))
def darken(img,shot):
    window(img,0,385,224 if shot else 235,0)
    window(img,1010,1440,0,252)
def words(d,x,y,s,n,color=TXT,weight=0,anchor='la',stroke=0):
    d.text((x,y),s,font=font(n,weight),fill=color,anchor=anchor,stroke_width=stroke,stroke_fill=INK)
def line(d,x1,y1,x2,y2,col,sw=2):
    d.line((x1,y1,x2,y2),fill=col,width=sw)
def guide(d,label,col,x,y):
    d.rounded_rectangle((x,y+23,x+25,y+31),4,fill=col)
    words(d,x+41,y,label,29,SMOKE)
def trace(d, rr, t, c):
    xa,xb,y=147,2413,1285
    p=lambda v: xa+(xb-xa)/800*v
    for k in range(0,801,100):
        v=p(k)
        line(d,v,y-7,v,y+7,(97,116,134))
        words(d,int(v),y+22,str(k),26,SMOKE,anchor='ma')
    line(d,xa,y,xb,y,(76,99,120),2)
    if c!='baseline':
        line(d,p(300),y,p(550),y,PINK,4)
        words(d,int((p(300)+p(550))/2),y+57,'报文中断',22,PINK,anchor='ma')
    for ms in ((60,300,330) if c=='drop_tpdo' else (60,300,391,550,620,650,700)):
        if ms>t:continue
        d.ellipse((p(ms)-5,y-5,p(ms)+5,y+5),fill=AMBER if ms>=550 else TEAL)
    xp=p(t)
    d.ellipse((xp-9,y-9,xp+9,y+9),fill=TXT)
    words(d,int(xp),y-60,f'{int(t):03d} ms',34,TXT,weight=1,anchor='ma')
    words(d,2413,1364,'仿真时钟',25,SMOKE,anchor='ra')
    words(d,147,1364,'STM32 无刷伺服  /  第 5 版',25,SMOKE)
def signed(v):return (f'+{v:d}' if v>0 else str(v)).replace('-','−')
def row_state(rr,t):
    return rr[max(0,bisect.bisect_right([m for m,_ in rr],t+1e-7)-1)][1]
def compose(f):
    case,t,shot,u=setup(f)
    t=min(t,times[case][-1])
    rows=data[case];state=row_state(rows,t)
    speed=int(state['target_rpm'])
    im=Image.open(args.frames/f'{f:04d}.jpg').convert('RGB')
    if im.size!=(W,H):raise ValueError(f'{f}: 源帧非 2560×1440')
    darken(im,shot)
    d=ImageDraw.Draw(im)
    if shot==0:
        words(d,147,116,'通信控制试验  /  05',35,TEAL,1)
        words(d,146,165,'断线之后',121,TXT,1)
        words(d,152,328,'失联、闭锁与重新使能',42,SMOKE)
        words(d,147,1056,'同一条虚拟 CAN 总线上的三类报文',48,TXT,1,stroke=1)
        guide(d,'速度给定  RPDO',ICE,147,1154)
        guide(d,'同步触发  SYNC',LILAC,525,1154)
        guide(d,'状态反馈  TPDO',TEAL,880,1154)
        words(d,2413,1090,f'{signed(speed)} r/min',64,TXT,1,'ra',1)
        words(d,2413,1182,'节点给定  ·  电机结构示意',30,SMOKE,0,'ra')
    elif shot==1:
        fb=case=='drop_tpdo'
        words(d,147,101,'01  中断',31,TEAL,1)
        words(d,147,147,'反馈断了' if fb else '给定断了',75,TXT,1)
        words(d,150,253,'只截断 TPDO，给定和同步仍通' if fb else '只截断 RPDO，主机仍能收到状态',36,SMOKE)
        if fb:
            if t<300: main='还有状态反馈';sec='故障即将注入'
            elif t<330: main='主机等不到反馈';sec='下行通路仍在'
            else: main='主机发出禁用';sec='330 ms  节点给定归零，没有故障码'
        else:
            if t<300: main='速度给定正在送达';sec='另一组独立试验'
            elif t<391: main='节点未收到新给定';sec='反馈仍在，看门狗继续计时'
            elif t<400: main='节点看门狗触发';sec='391 ms  故障 0x8130'
            else: main='节点先归零，主机后闭锁';sec='391 ms 看门狗  /  400 ms 主机读到故障'
        words(d,147,1046,main,55,TXT,1,stroke=1)
        words(d,150,1141,sec,33,PINK if t>=330 else SMOKE)
        words(d,2413,1080,f'{signed(speed)} r/min',61,TXT if speed else TEAL,1,'ra',1)
        words(d,2413,1170,'节点给定',30,SMOKE,0,'ra')
    elif shot==2:
        words(d,147,101,'02  重新使能',31,TEAL,1)
        if t<550: headline='链路还没恢复';desc='沿用上一段，仅丢 RPDO 的试次'
        elif t<620: headline='接通了，旧给定没有回来';desc='550 ms  报文恢复，主机仍闭锁'
        elif t<650: headline='重新授权，再等状态确认';desc='620 ms  主机收到新授权'
        else: headline='使能了，给定依然为零';desc='650 ms  节点进入已使能状态'
        words(d,147,147,headline,72,TXT,1)
        words(d,150,254,desc,36,SMOKE)
        for j,(tm,n) in enumerate(((620,'复位故障'),(630,'就绪'),(640,'接通'),(650,'零给定使能'))):
            x=148+j*380
            line(d,x,1109,x+302,1109,TEAL if t>=tm else (89,105,124),5)
            words(d,x,1127,n,31,TXT if t>=tm else SMOKE,1 if t>=tm else 0,stroke=1)
        words(d,2413,1080,'0 r/min',61,TEAL,1,'ra',1)
        words(d,2413,1170,'节点给定',30,SMOKE,0,'ra')
    else:
        words(d,147,101,'03  新命令',31,TEAL,1)
        words(d,147,147,'授权不等于给速度',75,TXT,1)
        words(d,150,247,'700 ms  另发一条新指令，节点才接收 −240 r/min',36,SMOKE)
        for j,(check,name) in enumerate((('no_permission','未重新授权'),('no_new_command','已使能，未发新命令'),(case,'已授权，另发新命令'))):
            v=int(row_state(data[check],t)['target_rpm'])
            x=147+590*j
            words(d,x,1047,signed(v)+' r/min',48,TEAL if v else TXT,1,stroke=1)
            words(d,x,1134,name,30,SMOKE)
        words(d,2413,1170,'三次不同试验',30,SMOKE,0,'ra')
    trace(d,rows,t,case)
    im.save(args.stills/f'{f:04d}.jpg',quality=93,subsampling=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--frames',type=Path,required=True)
    p.add_argument('--stills',type=Path,required=True)
    p.add_argument('--csv',type=Path,required=True)
    p.add_argument('--out',type=Path)
    p.add_argument('--start',type=int,default=1)
    p.add_argument('--end',type=int,default=240)
    p.add_argument('--jobs',type=int,default=3)
    args=p.parse_args()
    args.stills.mkdir(parents=True,exist_ok=True)
    data={}
    with args.csv.open(encoding='utf-8',newline='') as f:
        for row in csv.DictReader(f):
            data.setdefault(row['case'],[]).append((int(row['ms']),row))
    times={k:[ms for ms,_ in rows] for k,rows in data.items()}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(compose,range(args.start,args.end+1),chunksize=4))
    if args.out:
        if (args.start,args.end)!=(1,240):raise ValueError('完整编码需要 240 张 2K 帧')
        base=['ffmpeg','-hide_banner','-loglevel','error','-y','-framerate','12','-start_number','1','-i',str(args.stills/'%04d.jpg')]
        subprocess.run(base+['-an','-c:v','libx264','-threads','4','-preset','slow','-crf','18','-maxrate','3000k','-bufsize','4000k','-vf','scale=in_range=full:out_range=limited,format=yuv420p','-movflags','+faststart',str(args.out)],check=True)
        subprocess.run(base+['-an','-vf','fps=6,scale=720:-2','-c:v','libwebp_anim','-quality','72','-compression_level','5','-loop','0',str(args.out.with_name(args.out.stem+'预览.webp'))],check=True)
