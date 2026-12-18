"""在 Blender 内按日志核对两个镜头的 20 个落点、每帧显隐、游标与原生尺寸。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 反馈时标 import Trial,bt,BFRAMES,FPS,CASES
scene=bpy.context.scene;d=Trial(sys.argv[sys.argv.index('--')+1])
assert (scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage,scene.render.fps,scene.frame_end)==(2560,1440,100,FPS,BFRAMES)
cursor=bpy.data.objects['收帧时钟 游标'];checks=0
for f in range(1,BFRAMES+1):
    scene.frame_set(f);t=bt(f);assert abs(cursor.location.x-(t-40)*.236)<1e-5
    for tag,case,active in (('A',CASES[0],f<=216),('B',CASES[1],f<=216),('C',CASES[0],f>216),('D','burst_equal_span',f>216)):
        for i,rx in enumerate(d.firstms(case),1):
            ob=bpy.data.objects[f'{tag}{i}｜接收 {rx} ms']
            assert abs(ob.location.x-(rx-40)*.236)<1e-5,(tag,f,rx,ob.location.x)
            assert (ob.scale.x>.5)==(active and t>=rx),(f,tag,rx,ob.scale.x)
            checks+=1
print('已核对：',BFRAMES,'帧，',checks,'个卡位状态与位置，',BFRAMES,'个时钟位置。')
