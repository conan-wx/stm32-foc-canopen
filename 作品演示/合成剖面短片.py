"""将四段 Blender 镜头和 C 仿真记录按相同时间基准合成。"""
from pathlib import Path
import argparse,bisect,json,math,time
from PIL import Image,ImageDraw,ImageEnhance
from 仿真示波器 import W,H,txt,ln,f,getrows,busrows,rawframes
FPS=24; N=480;FG=(242,243,234);MUT=(173,190,190);MINT=(112,240,201);AMBER=(255,181,101);GRID=(63,85,88)
def clamp(x,l=0.,h=1.):return max(l,min(h,x))
def smooth(x):x=clamp(x);return x*x*(3-2*x)
def framefiles(base,split,i):
 folder=split if split and i>=240 else base
 return folder/f'{i:04d}.jpg',folder/f'{i:04d}.json'
def waitfiles(p,j,follow):
 for n in range(3600 if follow else 1):
  if p.exists() and j.exists():
   with p.open('rb') as io:
    io.seek(-2,2)
    if io.read()==b'\xff\xd9':return
  time.sleep(.5)
 raise RuntimeError(f'缺少完整渲染帧 {p.name}')
def outline(d,xy,rad,col):
 x,y=xy;d.ellipse((x-rad,y-rad,x+rad,y+rad),outline=col,width=3)
def leader(d,xy,s,side,c,dy):
 x,y=xy
 if not (870<x<2400 and 120<y<1260):return
 xa=int(clamp(x+side*200,980,2310));ya=int(clamp(y+dy,190,1220));ww=int(d.textlength(s,font=f(29,True)))+38
 x0=xa-ww if side<0 else xa
 if x0<930 or x0+ww>2490:return
 outline(d,(x,y),10,c);ln(d,[(x+side*12,y),(xa-side*32,ya),(xa,ya)],c,3)
 d.rounded_rectangle((x0,ya-27,x0+ww,ya+27),radius=6,fill=(23,40,43));txt(d,(x0+18,ya-17),s,29,c,True)
class Film:
 def __init__(self,base,split,table,bus,follow):
  self.base,self.split,self.r,self.bus,self.follow=base,split,table,bus,follow
  self.ts=[v['time_s'] for v in table];self.bt=[float(v['time_s']) for v in bus]
  self.dropout=min((r for r in table if 1.50<=r['time_s']<2.10),key=lambda r:r['speed_rpm'])
  self.overlay=Image.new('RGBA',(W,H));mask=ImageDraw.Draw(self.overlay)
  for x in range(1240):
   op=round(148*(1-smooth((x-0)/1220)));mask.line([(x,0),(x,H)],fill=(8,20,24,op))
 def row(self,t):return self.r[max(0,bisect.bisect_right(self.ts,t+1e-10)-1)]
 def at(self,i):
  p,j=framefiles(self.base,self.split,i);waitfiles(p,j,self.follow);meta=json.loads(j.read_text());im=Image.open(p).convert('RGB')
  assert im.size==(W,H);im=ImageEnhance.Contrast(im).enhance(1.075);im=ImageEnhance.Color(im).enhance(1.14);im.paste(self.overlay,mask=self.overlay.getchannel('A'));d=ImageDraw.Draw(im)
  s=i/FPS;part=min(3,int(s//5));remaining=s-5*part; shift=round(20*(1-smooth(remaining/.62)))
  for k in range(4): 
   x0=101+k*60;ln(d,[(x0,88),(x0+41,88)],AMBER if k==part else GRID,5)
  txt(d,(101,130),'电机控制   /   软件在环',28,MUT)
  txt(d,(101,260+shift),['无刷伺服','沿轴拆解','机械角与电角','负载与反转'][part],92,FG,True)
  if part==0:
   txt(d,(105,411),'永磁同步电机   ·   速度闭环',42,MINT)
   txt(d,(108,577),'12 V',83,FG,True,True);txt(d,(110,690),'理想直流母线',32,MUT)
   txt(d,(108,827),'4',83,FG,True,True);txt(d,(110,945),'极对数',32,MUT)
  elif part==1:
   txt(d,(105,411),'端盖、磁极与绕组',42,MINT)
   txt(d,(107,595),'外圈的线圈固定在定子上。',35,FG)
   txt(d,(107,670),'内圈的磁极随轴转动。',35,FG)
   if remaining>.8:leader(d,meta['端盖'],'前端盖',1,FG,-110)
   if remaining>1.6:leader(d,meta['磁极'],'转子磁极',1,MINT,110)
   if remaining>2.8:leader(d,meta['定子'],'定子叠片',-1,AMBER,-115)
  elif part==2:
   t=.51+.010*remaining/5;r=self.row(t);theta=r['theta_e_rad'];theta_m=r['theta_m_rad']%(math.pi*2)
   txt(d,(105,411),'把 10 毫秒放慢 500 倍',42,MINT)
   cx,cy,rad=316,808,165
   d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),outline=GRID,width=4)
   for ph,col,lnw in [(theta_m,AMBER,6),(theta,MINT,7)]:
    x,y=cx+(rad-6)*math.cos(ph),cy-(rad-6)*math.sin(ph);ln(d,[(cx,cy),(x,y)],col,lnw);d.ellipse((x-9,y-9,x+9,y+9),fill=col)
   for yy,tag,theta,col in [(670,'机械角',theta_m,AMBER),(841,'电角',theta,MINT)]:
    txt(d,(555,yy),tag,28,MUT);txt(d,(555,yy+44),f'{math.degrees(theta):05.1f}°',48,col,True,True)
   txt(d,(108,1083),'四对磁极：轴转一周，电角走四周。',32,FG)
  else:
   t=remaining;r=self.row(t)
   title='速度给定：正转' if t<1.50 else '外加负载' if t<2.10 else '卸下负载' if t<2.55 else '速度给定：反转' if t<4 else '速度给定：停车'
   txt(d,(105,411),title,42,MINT);txt(d,(108,514),'转速  /  r/min',28,MUT)
   x0,x1,y0,y1=110,960,605,920
   conv=lambda v:y1-(v+800)/1600*(y1-y0)
   for tick in (-400,0,600):ln(d,[(x0,conv(tick)),(x1,conv(tick))],GRID,2)
   for key,col in [('target_rpm',AMBER),('speed_rpm',MINT)]:
    n=bisect.bisect_right(self.ts,t);points=[(x0+(x1-x0)*row['time_s']/5,conv(row[key])) for row in self.r[:n:8]]
    if len(points)>1:ln(d,points,col,5)
   txt(d,(x0,945),'0 s',24,MUT,num=True);txt(d,(x1,945),'5 s',24,MUT,num=True,anchor='rt')
   txt(d,(108,1019),f"目标 {r['target_rpm']:+.0f}",31,AMBER);txt(d,(426,1019),f"反馈 {r['speed_rpm']:+.1f}",31,MINT)
   if t>1.65:
    txt(d,(108,1120),f"加载后最低 {self.dropout['speed_rpm']:.1f} r/min",30,FG)
   # 只显示来自节点的速度反馈 PDO；四字节小端有符号实际值在数据表中可复核。
   n=bisect.bisect_right(self.bt,t);frame=next((q for q in reversed(self.bus[max(0,n-40):n]) if q['cob_id_hex']=='181'),None)
   if frame:txt(d,(111,1194),'0x181   '+ ' '.join(frame['data_hex'][k:k+2] for k in range(0,len(frame['data_hex']),2)),27,MUT,num=True)
  txt(d,(103,1332),['机构剖面为示意模型','轴向距离为分解示意','角度取自电机仿真记录','曲线与虚拟总线使用同一时钟'][part],27,MUT)
  txt(d,(2450,1319),f'0{part+1} / 04',26,FG,num=True,anchor='rt')
  return im
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--frames',type=Path,required=True);p.add_argument('--second-half',type=Path);p.add_argument('--csv',type=Path,required=True);p.add_argument('--can',type=Path,required=True);p.add_argument('--out',type=Path);p.add_argument('--image',type=Path);p.add_argument('--at',type=int,default=0);p.add_argument('--follow',action='store_true');a=p.parse_args()
 film=Film(a.frames,a.second_half,getrows(a.csv),busrows(a.can),a.follow)
 if a.image:film.at(a.at).save(a.image)
 if a.out:
  enc=rawframes(a.out,FPS)
  try:
   for i in range(N):enc.stdin.write(film.at(i).tobytes())
  finally:enc.stdin.close()
  if enc.wait():raise RuntimeError('编码失败')
if __name__=='__main__':main()
