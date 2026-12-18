"""原尺寸字幕、无声压制与缩略预览；不对正式影片做缩放。"""
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
import sys,subprocess,io
W,H=2560,1440
BG=(16,27,37); FG=(235,243,240);F2=(167,189,192);F3=(125,152,161); GRID=(55,77,87)
GREEN=(91,229,186); ORANGE=(255,180,98); GOLD=(249,210,132);RED=(251,140,139); DARK=(24,38,51)
@lru_cache(180)
def font(size,b=False,mono=False):
    fp='/usr/share/fonts/truetype/dejavu/DejaVuSansMono'+('-Bold' if b else '')+'.ttf' if mono else '/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if b else 'Regular')+'.ttc'
    return ImageFont.truetype(fp,size,index=0 if mono else 2)
@lru_cache(2048)
def raster(v,n,c,b,mono):
    f=font(n,b,mono);box=f.getbbox(v,anchor='lt');w=mathceil(f.getlength(v));im=Image.new('RGBA',(max(1,w+3),max(1,box[3]-box[1]+4)))
    ImageDraw.Draw(im).text((0,0),v,font=f,fill=c,anchor='lt');return im
def mathceil(n):return int(n)+int(n!=int(n))
def tx(im,x,y,v,n,c=FG,b=False,align='l',mono=False):
    z=raster(str(v),n,c,b,mono)
    if align=='r':x-=z.width
    if align=='c':x-=z.width//2
    im.paste(z,(int(x),int(y)),z)
def gradient(im,y,ht,first,last):
    mask=Image.new('L',(1,ht));mask.putdata([round(first+(last-first)*i/max(ht-1,1)) for i in range(ht)])
    im.paste(BG,(0,y,W,y+ht),mask.resize((W,ht)))
def encode(gen,n,fps,out):
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);temp=out.with_name(out.stem+'.part.mp4')
    # 每幅画出像素大小须相同；JPEG 管道让编码并行时占用更小。
    args=['ffmpeg','-v','error','-y','-f','image2pipe','-c:v','mjpeg','-framerate',str(fps),'-i','pipe:0','-an','-threads','2','-c:v','libx264','-preset','veryfast','-crf','19','-maxrate','3300k','-bufsize','4200k','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
    p=subprocess.Popen(args,stdin=subprocess.PIPE)
    try:
        for i in range(1,n+1):
            im=gen(i);assert im.size==(W,H);im.save(p.stdin,'JPEG',quality=96,subsampling=0)
        p.stdin.close()
        if p.wait()!=0:raise RuntimeError('编码失败')
        temp.replace(out)
    finally:
        if p.poll() is None:p.kill();p.wait()
def preview(mp4,webp):
    subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-filter_threads','1','-i',str(mp4),'-vf','fps=5,scale=768:432:flags=lanczos','-an','-c:v','libwebp_anim','-compression_level','4','-q:v','68','-loop','0',str(webp)],check=True)
