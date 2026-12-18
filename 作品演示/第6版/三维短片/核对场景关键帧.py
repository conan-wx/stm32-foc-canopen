"""重新读取 .blend 的 216 帧；核对两针、五个计数柱和使能滑块。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 读数 import Data,shaft,target,status,low,DEFAULT
a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
D=Data(Path(a[0]) if a else DEFAULT)
s=bpy.context.scene;rows=0;maxerr=0.
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.fps,s.frame_start,s.frame_end)==(2560,1440,100,12,1,216)
for i in range(216):
    s.frame_set(i+1)
    scene,_,t=D.cut(i,216);r=D.at('gated',t)
    for name,v in (('模型轴速',shaft(r)),('节点已接受给定',target(r))):
        d=abs(s.objects[name].rotation_euler.z - (-max(-700,min(700,v))*2.28/700))
        assert d<1e-5,(name,i,d);maxerr=max(d,maxerr)
    for j in range(5):
        actual=s.objects[f'第 {j+1} 个反馈柱'].location.z
        assert abs(actual-(.75 if low(r)>j else .26))<1e-5,(i,j,actual)
    assert abs(s.objects['节点使能标尺滑块'].location.x-(4.74 if status(r)==0x27 else .57))<1e-5,i
    rows+=1
print(f'逐帧核对通过：{rows} 帧，两针最大角误差 {maxerr:.3g} rad。')
