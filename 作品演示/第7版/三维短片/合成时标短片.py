"""将模型帧与同一主机日志的读数合成；有板无电，仅为时序示意。"""
from pathlib import Path
import sys,argparse
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 反馈时标 import Trial,bt,CASES,bcases,BFRAMES,FPS,DEFAULT,integer
from 画面 import *
def frame(data,base,i):
    im=Image.open(base/f'{i:04d}.jpg').convert('RGB');assert im.size==(W,H)
    gradient(im,0,308,249,0);gradient(im,1100,340,0,249)
    t=bt(i);ua,ub=(data.at(c,t) for c in bcases(i))
    tx(im,104,58,'伺服反馈   /   收帧时间尺',31,GREEN,True)
    title='反馈没踩准十毫秒' if t<29 else '两行数据，共用一把尺' if t<52 else '五帧到齐，还差八毫秒' if t<60 else '八毫秒，分出两种结果'
    if i>216:title='再换一组：首尾也跨 40 ms' if t<60 else '首尾相同，末段却只有 4 ms'
    tx(im,100,116,title,74,FG,True)
    tx(im,2450,63,'三维时标   /   逻辑示意',30,FG,True,'r')
    tx(im,2450,119,f'{t:02d} ms',62,FG,True,'r',True)
    for x,tag,r,col in ((100,'上轨  错拍到达',ua,GREEN),(1290,('下轨  密集到达' if i<=216 else '下轨  等长突发'),ub,ORANGE)):
        d=ImageDraw.Draw(im);d.rounded_rectangle((x,1175,x+14,1224),radius=5,fill=col)
        tx(im,x+35,1177,tag,37,col,True)
        tx(im,x+36,1247,f"连续 {r['low_count']} 帧  /  跨 {r['span_ms']} ms",51,FG,True)
    bottom=('计入观察窗的首帧在 20 ms 到达；两排卡位按各自的接收时刻排列。' if t<29 else
        '上轨相邻间隔 9、11、9、11 ms；下轨四段都是 8 ms。' if t<52 else
        '下轨五帧只跨 32 ms。间隔都合格，覆盖时间还不够。' if t<60 else
        '60 ms：上轨进入握手，下轨仍在观察。握手不等于电机已使能。')
    if i>216:bottom='下轨接收在 20、32、44、56、60 ms。末段只有 4 ms，连续计数回到 1；上轨进入握手。'
    tx(im,104,1350,bottom,32,F2)
    return im
p=argparse.ArgumentParser();p.add_argument('--csv',type=Path,default=DEFAULT);p.add_argument('--frames',required=True,type=Path)
p.add_argument('--out',type=Path);p.add_argument('--still',type=Path);p.add_argument('--frame',type=int,default=1);p.add_argument('--preview',type=Path)
if __name__=='__main__':
 a=p.parse_args();z=Trial(a.csv);fn=lambda i:frame(z,a.frames,i)
 if a.still:fn(a.frame).save(a.still)
 if a.out:encode(fn,BFRAMES,FPS,a.out)
 if a.preview:preview(a.out,a.preview)
