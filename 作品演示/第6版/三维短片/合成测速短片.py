"""给原尺寸 Blender 帧叠加同一条仿真记录中的读数并压制无声短片。"""
from pathlib import Path
import argparse,sys,subprocess
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 读数 import Data,DEFAULT,tm,shaft,target,received,integer,low,status

W,H,N,FPS=2560,1440,216,12
INK=(10,22,29);WHITE=(239,249,240);SOFT=(193,211,205);PALE=(144,168,162)
MINT=(132,233,191);GOLD=(248,185,111);HOT=(251,145,125);DIM=(54,89,87)
@lru_cache(None)
def font(n,bold):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',n,index=2)
def tx(d,xy,s,n,c=WHITE,w=False,k='lt'):
    d.text(xy,s,font=font(n,w),fill=c,anchor=k,stroke_width=1 if n>46 else 0,stroke_fill=INK)
def fade(im,y,h,a,b):
    band=Image.new('L',(1,h));band.putdata([round(a+(b-a)*j/max(h-1,1)) for j in range(h)])
    im.paste(INK,(0,y,W,y+h),band.resize((W,h)))
def signed(v):return f'{v:+.1f}'.replace('-','−') if abs(v)>.049 else '0.0'
def overlay(src,frame,data):
    im=Image.open(src).convert('RGB')
    if im.size!=(W,H):raise ValueError(f'非原生尺寸：{im.size}')
    j,u,t=data.cut(frame-1,N);r=data.at('gated',t);base=data.at('v5_baseline',t)
    fade(im,0,408,226,0);fade(im,999,441,0,252);d=ImageDraw.Draw(im)
    labels=('给定清零，轴还在转','先等转速降下来','连续五帧，才准握手','使能与新给定分两步')
    tx(d,(140,78),'无刷伺服  /  第六版',34,MINT,True)
    tx(d,(136,133),labels[j],84,WHITE,True)
    tx(d,(141,248),('青针：模型轴速     橙针：节点给定',
                     '同一电机模型，两种重新使能策略',
                     '五个独立反馈时刻；相邻采样相隔 10 ms',
                     '零给定握手后，只接受另行提交的速度指令')[j],35,SOFT)
    tx(d,(2418,105),f'0{j+1} / 04',36,MINT,True,'rt')
    tx(d,(2418,173),'测速表与滑块为控制逻辑示意',29,SOFT,False,'rt')
    if j==0:
        if t<1600:h='原给定仍在运行';desc='青针和橙针此时均为 +600 r/min。'
        elif t<data.fault:h='指令中断，尚未超时';desc='节点暂时保留上一条已应用给定。'
        elif t<data.auth:h='看门狗归零';desc='力矩停止驱动后，模型转轴仍有惯性。'
        elif t<data.early:h='主站重新获得授权';desc='整数反馈仍高，门控保持等待。'
        else:h='新命令到得太早';desc='−240 r/min 已拒绝，不排队。'
    elif j==1:
        h='有门槛：继续等待';desc=f'同一时刻无门槛对照的给定已为 {target(base)} r/min。'
    elif j==2:
        if t<data.zero:h='等待第一条低速反馈';desc='比较的是报文内的整型转速。'
        elif t<data.ready:h=f'计入第 {low(r)} 条';desc='每个周期只记一次；绝对值不高于 30 r/min。'
        elif t<data.ena:h='低速条件已满足';desc='五条记录从 7650 到 7690 ms；开始状态握手。'
        else:h='以零给定使能';desc='7730 ms 状态字确认；节点还没有负速度指令。'
    else:
        if t<data.new:h='授权不是速度命令';desc='已通过低速门；此前拒绝的指令不会在此重放。'
        else:h='另行提交 −240 r/min';desc='没有第二条新指令的对照仍为零；功率级未上电。'
    tx(d,(143,1052),h,59,WHITE,True);tx(d,(145,1140),desc,35,SOFT)
    tx(d,(2418,1030),f'{signed(shaft(r))} r/min',64,MINT,True,'rt')
    tx(d,(2418,1118),'模型轴速',31,SOFT,False,'rt')
    tx(d,(2418,1181),f'节点给定  {target(r)} r/min',36,GOLD,True,'rt')
    d.line((144,1250,2416,1250),fill=DIM,width=2)
    tx(d,(146,1292),f'采样时刻    {tm(r)/1000:.3f} s',37,WHITE,True)
    tx(d,(943,1292),('低速条件已通过（5 / 5）' if t>=data.ready else '前次资格保留（5 / 5）' if low(r)==5 and t<data.fault else f'低速反馈计数    {low(r)} / 5'),34,MINT)
    fd=(r['tpdo_rpm']+' r/min') if received(r) else '本拍无反馈'
    tx(d,(2416,1292),'节点整数反馈：'+fd,33,SOFT,False,'rt')
    return im
def main():
    p=argparse.ArgumentParser();p.add_argument('--frames',type=Path,required=True);p.add_argument('--csv',type=Path,default=DEFAULT)
    p.add_argument('--out',type=Path);p.add_argument('--still',type=Path);p.add_argument('--frame',type=int,default=1)
    a=p.parse_args();z=Data(a.csv)
    def img(i):return overlay(a.frames/f'{i:04d}.jpg',i,z)
    if a.still:img(a.frame).save(a.still)
    if a.out:
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s:v','2560x1440','-r',str(FPS),'-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','20','-maxrate','3250k','-bufsize','3900k','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            for i in range(1,N+1):enc.stdin.write(img(i).tobytes())
            enc.stdin.close()
            if enc.wait():raise SystemExit('编码失败')
if __name__=='__main__':main()
