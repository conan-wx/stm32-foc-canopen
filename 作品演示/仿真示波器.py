"""FOC 仿真示波器。窗口、单帧与无声录像共用 2560 × 1440 像素缓冲。默认重新运行 C 仿真。"""
from __future__ import annotations
from pathlib import Path
import argparse, bisect, csv, math, subprocess, tempfile
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
W,H=2560,1440;FPS=50
BG='#102025'; PANEL='#182b30'; GRID='#314349'; MUT='#a8b8b6'; WHITE='#f2f0e5'; MINT='#6ae8c1'; OCH='#f5af66'; BLUE='#8cb9f3'; GRAY='#5e7275'
@lru_cache(maxsize=120)
def f(size,bold=False,num=False):
 font=('/usr/share/fonts/truetype/dejavu/DejaVuSansMono'+('-Bold' if bold else '')+'.ttf') if num else ('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc')
 return ImageFont.truetype(font,size,index=0 if num else 2)
def txt(d,xy,s,size=28,fill=WHITE,b=False,num=False,anchor='lt'):
 d.text(xy,str(s),font=f(size,b,num),fill=fill,anchor=anchor)
def ln(d,pts,fill,width=2): d.line(pts,fill=fill,width=width,joint='curve')
def rawframes(out,fps=FPS):
 return subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(fps),'-i','pipe:0','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
def getrows(path):
 with path.open(encoding='utf-8-sig',newline='') as file:return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(file)]
def busrows(path):
 with path.open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))
def types(cid):
 return {'701':'心跳 / 启动','000':'网络管理','601':'参数写入','581':'参数响应','201':'速度给定','080':'同步','181':'节点反馈'}.get(cid,'数据')
def knee(t):return '待机' if t<.2 else '正转' if t<1.5 else '施加负载' if t<2.1 else '卸载' if t<2.55 else '反转' if t<4 else '停车'
def rect(d,coords,col,stroke=None,wd=1):d.rounded_rectangle(coords,radius=16,fill=col,outline=stroke,width=wd)
def draw_bg():
 im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
 txt(d,(73,45),'电机仿真示波器',59,b=True);txt(d,(75,133),'主机软件在环   /   电流环与速度环   /   虚拟 CAN 总线',29,MUT)
 for box in [(65,218,1655,707),(65,727,1655,1216),(1680,218,2495,740),(1680,760,2495,1216)]:rect(d,box,PANEL)
 txt(d,(105,256),'转速',42,b=True);txt(d,(105,767),'三相电流',42,b=True)
 txt(d,(1718,256),'转子电角度',42,b=True);txt(d,(1718,797),'总线记录',42,b=True)
 txt(d,(103,316),'r/min',25,MUT,num=True);txt(d,(106,831),'A',25,MUT,num=True)
 for x,label,c in [(839,'目标转速',OCH),(1092,'实际转速',MINT)]:
  ln(d,[(x,281),(x+63,281)],c,6);txt(d,(x+79,266),label,27,MUT)
 for x,label,c in [(817,'A 相',MINT),(1000,'B 相',OCH),(1183,'C 相',BLUE)]:
  ln(d,[(x,791),(x+61,791)],c,6);txt(d,(x+76,778),label,27,MUT)
 txt(d,(1410,780),'最近 80 ms',26,MUT)
 for y0,y1,span,ticks,scale in [(358,628,800,[-800,-400,0,400,800],1),(866,1133,3.3,[-3,-1.5,0,1.5,3],.016)]:
  for val in ticks:
   sy=y1-(val+span)/(2*span)*(y1-y0);ln(d,[(201,sy),(1584,sy)],GRAY if val==0 else GRID,2);txt(d,(174,sy),f'{val:g}',24,MUT,num=True,anchor='rm')
  for k in range(6):
   x=201+k*(1584-201)/5;ln(d,[(x,y0),(x,y1)],GRID,2)
   txt(d,(x,y1+17),str(k) if scale==1 else f'{(k-5)*16}',24,MUT,num=True,anchor='mt')
 txt(d,(1585,671),'s',26,MUT,num=True,anchor='rt');txt(d,(1585,1182),'ms',26,MUT,num=True,anchor='rt')
 # 信息栏与语言单位
 ln(d,[(65,1254),(2495,1254)],GRID,2)
 for x,label in [(76,'仿真时刻'),(527,'转速给定'),(1020,'反馈转速'),(1550,'负载转矩'),(2073,'驱动状态字')]:txt(d,(x,1292),label,25,MUT)
 return im
class Scope:
 def __init__(self,table,bus):
  self.r=table;self.ts=[r['time_s'] for r in table];self.bus=bus;self.bt=[float(r['time_s']) for r in bus]
  assert len(self.r)>=2 and self.ts[0]==0 and all(x<y for x,y in zip(self.ts,self.ts[1:]))
  self.bg=draw_bg();self.speeds=self.bg.copy()
  draw=ImageDraw.Draw(self.speeds)
  for key,col in [('target_rpm',OCH),('speed_rpm',MINT)]:
   points=[(201+1383*r['time_s']/self.ts[-1],628-(r[key]+800)/1600*270) for r in table]
   ln(draw,points,col,4)
 def at(self,t):
  t=min(t,self.ts[-1]);n=max(0,bisect.bisect_right(self.ts,t+1e-10)-1);r=self.r[n]
  im=self.bg.copy();d=ImageDraw.Draw(im);x=round(201+1383*t/self.ts[-1]);im.paste(self.speeds.crop((201,358,x+1,629)),(201,358))
  ln(d,[(x,352),(x,636)],WHITE,2);sy=628-(r['speed_rpm']+800)/1600*270;d.ellipse((x-6,sy-6,x+6,sy+6),fill=MINT)
  txt(d,(2470,72),knee(t),42,OCH,True,anchor='rt');txt(d,(2470,139),'仿真时间 1∶1',26,MUT,anchor='rt')
  left=bisect.bisect_left(self.ts,t-.080)
  for key,col in [('ia_A',MINT),('ib_A',OCH),('ic_A',BLUE)]:
   points=[(201+1383*(s['time_s']-t+.080)/.080,1133-(s[key]+3.3)/6.6*267) for s in self.r[left:n+1]]
   if len(points)>1:ln(d,points,col,4)
  cx,cy,rr=1930,513,145;theta=r['theta_e_rad'];d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),outline=GRAY,width=3)
  for j in range(36):
   ph=math.radians(10*j);rr0=rr-(14 if j%3==0 else 7);ln(d,[(cx+rr0*math.cos(ph),cy-rr0*math.sin(ph)),(cx+rr*math.cos(ph),cy-rr*math.sin(ph))],GRAY,2)
  ln(d,[(cx-rr-10,cy),(cx+rr+10,cy)],GRID,2);ln(d,[(cx,cy-rr-10),(cx,cy+rr+10)],GRID,2)
  ex=cx+(rr-19)*math.cos(theta);ey=cy-(rr-19)*math.sin(theta);ln(d,[(cx,cy),(ex,ey)],MINT,7);d.ellipse((ex-10,ey-10,ex+10,ey+10),fill=MINT)
  txt(d,(cx+rr+10,cy+17),'α',24,MUT);txt(d,(cx+14,cy-rr),'β',24,MUT)
  txt(d,(2164,355),'电角度',24,MUT);txt(d,(2164,393),f'{math.degrees(theta):5.1f}°',43,WHITE,True,True)
  for yy,key,label in [(485,'id_A','d 轴电流'),(585,'iq_A','q 轴电流')]:
   txt(d,(2164,yy),label,24,MUT);txt(d,(2164,yy+33),f'{r[key]:+.3f} A',33,WHITE,num=True)
  txt(d,(1720,873),'时间 / s',24,MUT);txt(d,(1913,873),'标识符',24,MUT);txt(d,(2076,873),'帧数据（十六进制）',24,MUT)
  nb=bisect.bisect_right(self.bt,t+1e-10);rows=self.bus[max(0,nb-5):nb]
  for j,v in enumerate(rows):
   yy=930+j*51; txt(d,(1720,yy),v['time_s'][:6],25,WHITE,num=True);txt(d,(1910,yy),'0x'+v['cob_id_hex'],25,OCH if v['sender']=='master' else MINT,num=True)
   dat=v['data_hex'];txt(d,(2076,yy),' '.join(dat[k:k+2] for k in range(0,len(dat),2)) or '—',25,WHITE,num=True)
  for xx,val in [(76,f"{t:.3f} s"),(527,f"{r['target_rpm']:+.0f} r/min"),(1020,f"{r['speed_rpm']:+.1f} r/min"),(1550,f"{r['load_Nm']:.3f} N·m"),(2073,f"0x{int(r['statusword']):04X}")]:txt(d,(xx,1336),val,35,WHITE,True,True)
  return im
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',type=Path);p.add_argument('--can',type=Path);p.add_argument('--out',type=Path);p.add_argument('--image',type=Path);p.add_argument('--at',default=2.74,type=float);p.add_argument('--window',action='store_true');a=p.parse_args()
 with tempfile.TemporaryDirectory() as temp:
  if a.csv is None and a.can is None:
   root=Path(__file__).resolve().parents[1];subprocess.run(['make','all'],cwd=root,check=True)
   a.csv=Path(temp)/'转速.csv';a.can=Path(temp)/'总线.csv'
   subprocess.run([root/'build/servo_sim',a.csv,a.can],check=True)
  if not (a.csv and a.can):p.error('--csv 与 --can 一起使用')
  viewer=Scope(getrows(a.csv),busrows(a.can))
  if a.image:viewer.at(a.at).save(a.image)
  if a.out:
   proc=rawframes(a.out);last=math.ceil(viewer.ts[-1]*FPS)
   try:
    for j in range(last+1):proc.stdin.write(viewer.at(j/FPS).tobytes())
   finally:proc.stdin.close()
   if proc.wait():raise RuntimeError('编码失败')
  if a.window:
   import tkinter as tk
   from PIL import ImageTk
   root=tk.Tk();root.title('电机仿真示波器');view=tk.Label(root);view.pack()
   def redraw(val):
    pic=viewer.at(float(val));pic.thumbnail((min(root.winfo_screenwidth()-64,W),min(root.winfo_screenheight()-150,H)));view.img=ImageTk.PhotoImage(pic);view.configure(image=view.img)
   slider=tk.Scale(root,from_=0,to=viewer.ts[-1],resolution=.0005,length=950,orient='horizontal',label='仿真时刻 / s',command=redraw);slider.pack(fill='x');redraw(0);root.mainloop()
if __name__=='__main__':main()
