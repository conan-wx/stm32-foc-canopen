"""Blender 4.3。双轨时间尺：刻度、接收位、扫描桥均为可编辑物体。"""
import math,sys,argparse,bpy
from mathutils import Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 反馈时标 import Trial,bt,FPS,BFRAMES,DEFAULT,CASES
p=argparse.ArgumentParser();p.add_argument('--csv',type=Path,default=DEFAULT);p.add_argument('--blend',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);trial=Trial(a.csv)
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=2560;s.render.resolution_y=1440;s.render.resolution_percentage=100
s.render.fps=FPS;s.frame_end=BFRAMES;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=94
s.display.render_aa='FXAA';s.view_settings.view_transform='Standard';s.world=bpy.data.worlds.new('棚景');s.world.color=(.031,.042,.055)
sh=s.display.shading;sh.light='STUDIO';sh.studio_light='paint.sl';sh.color_type='MATERIAL';sh.show_shadows=False;sh.show_cavity=False;sh.background_type='WORLD';sh.studiolight_rotate_z=.7
def mat(n,c):
    m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.roughness=.36;return m
floor=mat('雾蓝棚面',(.045,.061,.080));body=mat('骨架・枪灰',(.075,.105,.142));al=mat('铝合金刻尺',(.37,.47,.55));silver=mat('切面・银',(.61,.70,.76));slot=mat('轨面・蓝黑',(.019,.034,.046));ink=mat('深色蚀印',(.023,.038,.051));mint=mat('慢拍・冰青',(.13,.87,.71));orange=mat('突发・琥珀',(.98,.49,.12));pale=mat('读头・瓷白',(.86,.88,.77));brass=mat('轨心・铜',(.59,.39,.19));gasket=mat('间隔垫',(.13,.18,.19))
def box(n,x,y,z,sx,sy,sz,m,r=0):
    x1,y1,z1=sx/2,sy/2,sz/2
    vs=[(-x1,-y1,-z1),(x1,-y1,-z1),(x1,y1,-z1),(-x1,y1,-z1),(-x1,-y1,z1),(x1,-y1,z1),(x1,y1,z1),(-x1,y1,z1)]
    me=bpy.data.meshes.new(n);me.from_pydata(vs,[],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]);me.update()
    o=bpy.data.objects.new(n,me);s.collection.objects.link(o);o.location=(x,y,z);me.materials.append(m)
    if r:mod=o.modifiers.new('铣削倒角','BEVEL');mod.width=r;mod.segments=3;mod=o.modifiers.new('法线','WEIGHTED_NORMAL')
    return o
def cyl(n,x,y,z,r,h,m,nn=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=nn,radius=r,depth=h,location=(x,y,z));o=bpy.context.object;o.name=n;o.data.materials.append(m);return o
def label(n,v,x,y,z,h,m):
    data=bpy.data.curves.new(n,'FONT');data.body=v;data.align_x='CENTER';data.align_y='CENTER';data.size=h;data.extrude=.001
    o=bpy.data.objects.new(n,data);s.collection.objects.link(o);o.location=(x,y,z);o.data.materials.append(m);return o
def xof(ms):return (ms-40)*.236
box('棚面',0,0,-.76,160,120,.3,floor)
box('比较器 底座',0,0,-.28,14.0,5.0,.67,body,.17);box('比较器 面板',0,0,.055,13.79,4.84,.18,al,.13)
for sx in (-6.53,6.53):
 for sy in (-2.13,2.13):
    cyl('面板螺栓',sx,sy,.16,.105,.04,ink,6);box('螺栓刀口',sx,sy,.184,.12,.025,.014,al,.005)
for y,tag,col in ((1.12,'抖动',mint),(-1.02,'突发',orange)):
    box(tag+' 黑色承载条',0,y,.175,12.65,1.22,.14,slot,.09)
    for off in (-.49,.49):box(tag+' 压条',0,y+off,.292,12.4,.065,.084,brass,.015)
    box(tag+' 电平指示线',0,y,.266,12.3,.075,.057,gasket,.012)
vr=[]
# 标尺不作假透视校正；两行共享 x 坐标。数字刻在比较器上。
for t in range(15,66):
    k=t%10==0;l=.39 if k else .21 if t%5==0 else .12
    box('毫秒刻线 %02d'%t,xof(t),.27-l/2,.16,.024 if k else .012,l,.023,ink)
    if k:label('毫秒数 %02d'%t,str(t),xof(t),-.14,.164,.29,ink)
for x,v in ((-5.85,'ms'),(5.88,'ms')):label('单位',v,x,-.07,.164,.205,ink)
# 参考端点：40 ms 宽的测量段，从第 1 条反馈的到达时刻起算。
start=trial.firstms(CASES[0])[0];end=start+40
for t in (start,end):
 for y in (-1.85,1.94):
    box('覆盖范围端点',xof(t),y,.158,.074,.30,.035,ink,.01)
def key(o,prop,fr):o.keyframe_insert(data_path=prop,frame=fr)
def stepped(o):
 if o.animation_data and o.animation_data.action:
    for fc in o.animation_data.action.fcurves:
     for k in fc.keyframe_points:k.interpolation='CONSTANT'
for cutno,case,y,c,symbol in ((1,CASES[0],1.12,mint,'A'),(1,CASES[1],-1.02,orange,'B'),(2,CASES[0],1.12,mint,'C'),(2,'burst_equal_span',-1.02,orange,'D')):
    lo,hi=(1,216) if cutno==1 else (217,288)
    ts=trial.firstms(case)
    for i,ms in enumerate(ts,1):
        x=xof(ms)
        # 卡座常驻；每个时间戳在对应接收时刻才亮起并弹出。
        foot=box(f'{symbol}{i} 槽盖',x,y,.319,.55,.68,.085,body,.045)
        vr.append((foot,cutno))
        root=bpy.data.objects.new(f'{symbol}{i}｜接收 {ms} ms',None);s.collection.objects.link(root);root.location=(x,y,.348)
        for o in [box('到达标记',0,0,.085,.49,.63,.17,c,.035),box('信号片',0,.012,.193,.39,.42,.048,pale,.02),
            label('帧序号',str(i),0,.014,.222,.30,ink)]:o.parent=root
        fr=next(f for f in range(lo,hi+1) if bt(f)>=ms)
        root.scale=(.001,)*3;key(root,'scale',1)
        root.scale=(1,1,1);key(root,'scale',fr)
        if cutno==1:root.scale=(.001,)*3;key(root,'scale',217)
        stepped(root)
    # 缓缓延展的细迹按接收事件分段前进，不画不存在的亚毫秒数据。
    for i in range(1,5):
        x0,x1=xof(ts[i-1]),xof(ts[i])
        seg=box(f'{symbol} 连接 {i}–{i+1}',(x0+x1)/2,y-.397,.305,x1-x0,.054,.041,c,.01)
        seg.scale=(.001,)*3;key(seg,'scale',1)
        seg.scale=(1,)*3;key(seg,'scale',next(f for f in range(lo,hi+1) if bt(f)>=ts[i]))
        if cutno==1:seg.scale=(.001,)*3;key(seg,'scale',217)
        stepped(seg)
for foot,cutno in vr:
    foot.scale=((1,)*3 if cutno==1 else (.001,)*3);key(foot,'scale',1)
    foot.scale=((.001,)*3 if cutno==1 else (1,)*3);key(foot,'scale',217);stepped(foot)
# 横向读头：两只指针指向同一仿真时刻，不遮住已落位的标记。
cursor=bpy.data.objects.new('收帧时钟 游标',None);s.collection.objects.link(cursor)
for y,sg in ((-2.03,1),(2.03,-1)):
 ob=box('游标外壳',0,y,.25,.44,.43,.16,body,.035);ob.parent=cursor
 ob=box('游标标线',0,y+.09*sg,.34,.082,.29,.05,pale,.01);ob.parent=cursor
d=bpy.data.cameras.new('摄影机');cam=bpy.data.objects.new('摄影机',d);s.collection.objects.link(cam);s.camera=cam;d.type='ORTHO'
for f in range(1,BFRAMES+1):
    t=bt(f);sec=(f-1)/FPS;u=sec/18;cursor.location.x=xof(t);key(cursor,'location',f)
    # 单镜头从低角度抬至接近俯视，尾段留出上下两排的完整覆盖比较。
    ang=math.radians(57+19*math.sin(u*math.pi*.55));az=math.radians(-12+14*u)
    if f>216:
        u=(f-217)/72;ang=math.radians(77+5*u);az=math.radians(2-1*u)
    dist=18;loc=(dist*math.cos(ang)*math.sin(az),-dist*math.cos(ang)*math.cos(az),dist*math.sin(ang))
    look=Vector((-.35*(1-u),.00,.1));cam.location=look+Vector(loc);cam.rotation_euler=(look-cam.location).to_track_quat('-Z','Y').to_euler()
    d.ortho_scale=15.4+.65*math.cos(u*math.pi*1.6);key(cam,'location',f);key(cam,'rotation_euler',f);key(d,'ortho_scale',f)
s.frame_set(1);bpy.context.preferences.filepaths.save_version=0;a.blend.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()),compress=True)
