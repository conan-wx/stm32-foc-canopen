"""Blender 4.3：两根表针绑定模型轴速和给定；五个反馈柱绑定主站计数。"""
import bpy,math,sys,argparse
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 读数 import Data,DEFAULT,shaft,target,low,status,smooth
p=argparse.ArgumentParser();p.add_argument('--csv',default=DEFAULT,type=Path);p.add_argument('--blend',required=True,type=Path)
opts=p.parse_args(sys.argv[sys.argv.index('--')+1:]);D=Data(opts.csv);N=216
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=2560;s.render.resolution_y=1440;s.render.resolution_percentage=100
s.render.fps=12;s.frame_start=1;s.frame_end=N;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=93
s.display.render_aa='OFF';s.view_settings.view_transform='Standard';w=bpy.data.worlds.new('深青背景');w.color=(.015,.026,.033);s.world=w
sh=s.display.shading;sh.light='STUDIO';sh.studio_light='paint.sl';sh.studiolight_rotate_z=.75;sh.color_type='MATERIAL';sh.background_type='WORLD';sh.show_specular_highlight=True;sh.show_shadows=False;sh.show_cavity=False
def mat(name,col):
    m=bpy.data.materials.new(name);m.diffuse_color=(*col,1);m.roughness=.32;return m
bg=mat('石墨底板',(.03,.055,.064));blk=mat('阳极机身',(.075,.110,.119));slate=mat('拉丝铝',(.20,.30,.32));steel=mat('镍镀层',(.47,.57,.55))
dark=mat('嵌槽',(.024,.038,.046));mint=mat('轴速青',(.13,.83,.61));amber=mat('命令橙',(.98,.48,.11));garnet=mat('止动红',(.83,.24,.18));teal=mat('暗绿',(.05,.24,.19));ivory=mat('刻线白',(.70,.77,.72));copper=mat('铜线圈',(.68,.23,.081))
def mesh(n,vs,fs,m):
    me=bpy.data.meshes.new(n);me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new(n,me);s.collection.objects.link(o);o.data.materials.append(m);return o
def cube(n,xyz,size,m,ch=0):
    x,y,z=[i/2 for i in size];o=mesh(n,[(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m);o.location=xyz
    if ch:
        mod=o.modifiers.new('倒角','BEVEL');mod.width=ch;mod.segments=2;mod=o.modifiers.new('平面法线','WEIGHTED_NORMAL')
    return o
def ring(n,xyz,r0,r1,h,m,nn=72,ang=(0,math.tau)):
    vs=[];fs=[]
    for i in range(nn+1):
        a=ang[0]+(ang[1]-ang[0])*i/nn;c=math.cos(a);ss=math.sin(a)
        vs.extend([(r*c,r*ss,z) for r,z in ((r0,-h/2),(r1,-h/2),(r1,h/2),(r0,h/2))])
    for i in range(nn):
        for j in range(4):fs.append((4*i+j,4*(i+1)+j,4*(i+1)+(j+1)%4,4*i+(j+1)%4))
    fs.extend(((3,2,1,0),tuple(range(4*nn,4*nn+4))));o=mesh(n,vs,fs,m);o.location=xyz
    for f in o.data.polygons:f.use_smooth=f.index<4*nn and f.index%2==1
    return o
def needle(n,center,length,width,m):
    h=.035;o=mesh(n,[(-width,-.28,0),(width,-.28,0),(width*.29,length,0),(-width*.29,length,0),(-width,-.28,h),(width,-.28,h),(width*.29,length,h),(-width*.29,length,h)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m);o.location=center;return o
def dialrot(rpm):return -max(-700,min(700,rpm))/700*2.28
cube('仪表岛',(0,0,-.34),(16.5,8.6,.43),bg,.22);cube('仪表嵌座',(0,-.01,-.04),(14.25,6.63,.25),blk,.14)
# 刻线和盘面是示意表，不是编码器规格或设计图。
cx=-3.86;cy=.05
for z,r0,r1,h,m in ((.17,.04,2.58,.22,slate),(.36,2.36,2.56,.32,steel),(.32,.04,2.40,.25,dark),(.49,2.30,2.39,.04,slate),(.52,1.02,1.04,.02,slate)):
    ring('测速盘环',(cx,cy,z),r0,r1,h,m)
for k in range(57):
    a=dialrot(-700+25*k);ll=.24 if k%4==0 else .11;rad=2.26-ll/2
    o=cube('转速刻度',(cx-math.sin(a)*rad,cy+math.cos(a)*rad,.53),(.047 if k%4==0 else .023,ll,.032),ivory if k%4==0 else slate)
    o.rotation_euler.z=a
r0=ring('低速范围刻环',(cx,cy,.555),1.94,2.01,.04,mint,16,(math.pi/2-30/700*2.28,math.pi/2+30/700*2.28))
a1=needle('模型轴速',(cx,cy,.607),2.01,.113,mint);a2=needle('节点已接受给定',(cx,cy,.68),1.64,.087,amber)
ring('表轴',(cx,cy,.755),.001,.233,.132,steel,36);ring('压盖',(cx,cy,.83),.001,.135,.06,blk,28)
# 五个有导杆的柱形读数窗，前侧锁闩仅表示节点已使能，不表示实际机械锁。
cube('计数器安装板',(2.67,.63,.22),(6.69,3.13,.32),dark,.12)
columns=[]
for j in range(5):
    x=.32+j*1.17
    ring('座圈',(x,.72,.50),.445,.514,.17,steel,40);ring('暗色导套',(x,.72,.49),.01,.435,.15,blk,36)
    for k in range(4):
        ra=math.tau*(k+.5)/4;ring('导向柱',(x+.47*math.cos(ra),.72+.47*math.sin(ra),.72),.001,.042,.48,steel,12)
    piston=ring('第 %d 个反馈柱'%(j+1),(x,.72,.52),.01,.394,.40,mint,40)
    columns.append(piston)
    for k in range(j+1):
        cube('计数标记',(x+(k-j/2)*.085,-.08,.402),(.045,.15,.019),ivory)
# 事件槽与逻辑闩
cube('状态槽底',(2.64,-1.61,.258),(6.54,1.11,.28),slate,.08)
cube('状态槽',(2.64,-1.61,.43),(6.09,.63,.12),dark,.05)
cube('断开端',(-.04,-1.61,.54),(.28,.45,.10),garnet,.03)
cube('使能端',(5.29,-1.61,.54),(.28,.45,.10),mint,.03)
latch=cube('节点使能标尺滑块',(1.11,-1.61,.58),(1.12,.58,.28),amber,.045)
for x in (-6.77,6.77):
    for y in (-2.96,2.96):ring('定位螺栓',(x,y,.155),.067,.16,.06,steel,6)
# 底部铜走线和测量接点
for j in range(3):
    cube('导线',(-1.06,-1.69+j*.19,.095),(.75,.031,.027),copper)
for i in range(26):
    cube('装配标尺',(-6.25+.50*i,-3.00,.093),(.013,.11 if i%5 else .20,.015),slate)
camd=bpy.data.cameras.new('探针镜头');cam=bpy.data.objects.new('探针镜头',camd);s.collection.objects.link(cam)
s.camera=cam;camd.type='ORTHO';camd.clip_end=100
def key(o,name,f):o.keyframe_insert(name,frame=f,group=name)
for f in range(1,N+1):
    scene,u,t=D.cut(f-1,N);r=D.at('gated',t);e=smooth(u)
    obs=(shaft(r),target(r))
    for o,sp in zip((a1,a2),obs):o.rotation_euler.z=dialrot(sp);key(o,'rotation_euler',f)
    for i,o in enumerate(columns):
        o.location.z=.75 if low(r)>i else .26;key(o,'location',f)
    latch.location.x=4.74 if status(r)==0x27 else .57;key(latch,'location',f)
    if scene==0:aim=(-.78,-.05,.25);loc=(8.3-2.4*e,-12.6,12.3+.8*e);scale=17.7-1.8*e
    elif scene==1:aim=(-2.44,-.10,.28);loc=(-5.9+1.7*e,-9.8,14.9);scale=14.7-.8*e
    elif scene==2:aim=(2.22,.17,.31);loc=(3.8+.7*e,-10.3,8.4+2.1*e);scale=10.3+.35*e
    else:aim=(.32,-.14,.17);loc=(4.7-2.4*e,-10.5,12.3);scale=17.15+.45*e
    cam.location=loc;cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
    camd.ortho_scale=scale;key(cam,'location',f);key(cam,'rotation_euler',f);key(camd,'ortho_scale',f)
s.frame_set(1);bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(opts.blend.resolve()),compress=True)
