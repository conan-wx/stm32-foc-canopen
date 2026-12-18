"""三维机械示意，不模拟实体电机；输入固定映射试验的 CSV。Blender 4.3."""
import bpy, csv, bisect, math, sys, argparse
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 镜头时序 import setup

p=argparse.ArgumentParser()
p.add_argument('--csv',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--start',type=int,default=1)
p.add_argument('--end',type=int,default=240)
p.add_argument('--blend',type=Path)
p.add_argument('--skip-render',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
d=bpy.data; b=bpy.ops
b.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH'
s.render.resolution_x,s.render.resolution_y=2560,1440
s.render.resolution_percentage=100
s.render.fps=12
s.frame_start,s.frame_end=1,240
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=92
s.display.render_aa='OFF'
s.view_settings.view_transform='Standard'
w=d.worlds.new('深墨蓝摄影棚');w.color=(.025,.039,.061);s.world=w
sh=s.display.shading
sh.light='STUDIO';sh.studio_light='paint.sl';sh.studiolight_rotate_z=.8
sh.color_type='MATERIAL';sh.background_type='WORLD';sh.show_cavity=False
sh.cavity_type='BOTH';sh.cavity_ridge_factor=.3;sh.cavity_valley_factor=.62
sh.curvature_ridge_factor=.5;sh.curvature_valley_factor=.75
sh.show_shadows=False;sh.show_specular_highlight=True

def mat(n,c,r=.32):
    m=d.materials.new(n);m.diffuse_color=(*c,1);m.roughness=r;return m
black=mat('石墨',(.036,.053,.07));black2=mat('机加工黑铝',(.065,.095,.126));slate=mat('枪灰',(.13,.18,.23));silver=mat('精磨银',(.50,.59,.64))
dark=mat('仪表底板',(.024,.036,.051));ink=mat('硅胶与绝缘构件',(.022,.032,.045));pcb=mat('雾绿控制板',(.072,.24,.216))
gold=mat('黄铜端头',(.65,.43,.19));copper=mat('漆包铜',(.71,.258,.108));burn=mat('铝环内壁',(.185,.27,.31))
ice=mat('速度给定轨',(.22,.71,.96));plum=mat('同步触发轨',(.66,.58,1.));mint=mat('状态反馈轨',(.27,.89,.62))
dim=mat('未传递报文',(.105,.146,.195));rose=mat('断口',(.87,.27,.22));amber=mat('授权',(.86,.57,.24))

def make(n,vs,fs,m):
    me=d.meshes.new(n);me.from_pydata(vs,[],fs);me.update()
    ob=d.objects.new(n,me);s.collection.objects.link(ob);ob.data.materials.append(m)
    return ob
def copy(n,ob,m=None):
    new=ob.copy();new.name=n;s.collection.objects.link(new)
    if m:
        new.material_slots[0].link='OBJECT';new.material_slots[0].material=m
    return new
def block(n,loc,size,m,ch=0):
    x,y,z=(q/2 for q in size)
    vs=[(i*x,j*y,k*z)for i,j,k in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    ob=make(n,vs,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    ob.location=loc
    if ch:
        q=ob.modifiers.new('倒角','BEVEL');q.width=ch;q.segments=2
        q=ob.modifiers.new('面法线','WEIGHTED_NORMAL')
    return ob
def ring(n,x1,x2,ri,ro,t1,t2,m,num=42):
    vs=[];fs=[]
    for i in range(num+1):
        t=t1+(t2-t1)*i/num;c=math.cos(t);e=math.sin(t)
        vs += [(x1,ri*c,ri*e),(x2,ri*c,ri*e),(x2,ro*c,ro*e),(x1,ro*c,ro*e)]
    for i in range(num):
        j=4*i
        for h in range(4):fs.append((j+h,j+4+h,j+4+(h+1)%4,j+(h+1)%4))
    fs.extend([(3,2,1,0),tuple(range(4*num,4*num+4))])
    ob=make(n,vs,fs,m)
    for poly in ob.data.polygons:
        poly.use_smooth=(poly.index%4 in (1,3) and poly.index<4*num)
    return ob

T=math.tau
block('基板', (0,0,-.32),(20,10,.42),dark,.21)
for y in (-3.95,3.97):
    block('台面刻线',(0,y,-.096),(16,.027,.025),slate)
    for i in range(25):
        block('定位刻度',(-7.20+.60*i,y*1.037,-.092),(.013,.10 if i%5 else .16,.027),burn)
for x in (-6.35,5.43):
    block('滑槽安装座',(x,0,.025),(3.73,6.16,.36),black2,.13)
    block('滑槽嵌板',(x,0,.235),(3.50,5.90,.12),slate,.072)
for k in range(7):
    block('主机散热叶',(-6.36,-1.52+.505*k,.82),(2.87,.18,.55),black2,.055)
block('主机控制板',(-6.36,0,.48),(3.20,5.46,.39),black,.11)
block('端子配线板',(-5.30,0,.70),(.65,4.12,.16),pcb,.04)
block('节点主板',(5.38,0,.47),(3.22,5.34,.37),pcb,.08)
block('控制芯片',(5.89,1.03,.71),(.92,.88,.14),ink,.04)
block('控制芯片标记',(5.57,1.32,.792),(.08,.08,.009),silver,.015)
for i in range(9):
    o=block('焊盘',(5.38, .65+i*.09,.704),(.28,.034,.019),gold)
    q=copy('焊盘',o);q.location.x=6.39
for x in (-7.68,-5.14,4.07,6.80):
    for y in (-2.43,2.43):
        q=ring('内六角螺钉',-.08,.06,.045,.13,0,T,silver,16)
        q.location=(x,y,.72);q.rotation_euler.y=math.pi/2
for j in range(6):
    x=5.95+.11*j
    block('铜箔引线',(x,-.21,.667),(.023,1.22,.01),gold)
    block('焊盘',(x,-.84,.680),(.059,.19,.014),burn)

# 静态机械剖影。没有角度关键帧，也没有把给定写成实测轴速。
mx,my,mz=5.28,-1.31,1.39
def motor(n,x1,x2,ri,ro,t1,t2,m,num=42):
    ob=ring(n,x1,x2,ri,ro,t1,t2,m,num)
    ob.location=(mx,my,mz)
    return ob
for j in range(9):
    x=-.67+.145*j
    motor('叠片',x,x+.115,.62,.94,-.22,T-1.46,burn)
    motor('机壳散热环',x,x+.062,.949,1.015,-.22,T-1.46,black2)
for x in (-.77,.64):
    motor('压环',x,x+.08,.55,1.04,-.22,T-1.46,silver)
motor('轴',-.93,1.06,.0007,.162,0,T,silver)
motor('转子剖切',-.60,.64,.15,.49,0,T,slate)
for i in range(8):
    t=i*T/8
    motor('转子极块',-.57,.60,.493,.538,t+.07,t+.65,black2 if i%2 else pcb,12)
for j in range(10):
    t=.03+j*.45
    for off in (-.59,.54):
        motor('漆包铜端匝',off,off+.075,.625,.818,t+.015,t+.365,copper,12)
        motor('漆包铜端匝',off+.085,off+.117,.655,.828,t+.04,t+.34,gold,12)

ys=[1.56,0,-1.54]
colors=[ice,plum,mint];fields=['rpdo_received','sync_received','tpdo_received']
gates=[];packets=[];breaks=[]
for k,(y,c) in enumerate(zip(ys,colors)):
    for x in (-.98,1.36):
        block('报文导轨', (x,y,.009),(5.96,.455,.17),black2,.09)
        block('导轨刻线', (x,y,.105),(5.92,.046,.033),burn,.012)
    for x in (-4.57,4.61):
        block('端子夹',(x,y,.29),(.61,.79,.45),ink,.08)
        block('端子触头',(x,y,.58),(.38,.45,.17),gold,.04)
        block('端子指示',(x,y,.695),(.18,.08,.05),c,.015)
    g=block('信道桥',(0,y,.366),(.54,.36,.22),c,.058);gates.append(g)
    z=block('断口标识',(0,y,.235),(.67,.59,.13),rose,.04);breaks.append(z)
    cell=block('报文滑块',(0,y,.236),(.455,.238,.25),c,.066)
    packets.append([cell]+[copy('连续报文',cell)for j in range(5)])
LED=[block('节点状态',(6.17,-.17,.79),(1.1,.17,.10),c,.05) for c in (mint,rose,amber)]
POLES=[block('握手台阶',(-3.52+1.35*j,-2.83,.21),(.95,.63,.13),gold,.09) for j in range(5)]
for j,ob in enumerate(POLES):
    copy('握手底座',ob,dim).location.z=.035

data={}
with a.csv.open(encoding='utf-8',newline='') as f:
    for q in csv.DictReader(f):
        data.setdefault(q['case'],[]).append((int(q['ms']),q))
times={k:[t for t,_ in rr] for k,rr in data.items()}
assert data['drop_rpdo'][39][0]==390 and data['drop_rpdo'][40][0]==391
camd=d.cameras.new('镜头');cam=d.objects.new('镜头',camd);s.collection.objects.link(cam);s.camera=cam;camd.type='ORTHO'
def keys(ob,f,*names):
    for n in names:ob.keyframe_insert(n,frame=f,group=n)
for f in range(1,241):
    case,t,shot,u=setup(f)
    row=data[case][max(0,bisect.bisect_right(times[case],t+1e-7)-1)][1]
    if shot==0:
        cam.location=(12-4*u,-12-4*u,12+4*u);target=(1.37,-.36,0.);scale=19.8-.95*u
    elif shot==1:
        cam.location=(2.6-.55*u,-10.0+1.5*u,21.5);target=(0,-.64,0.);scale=17.8-.72*u
    elif shot==2:
        cam.location=(.2-1.2*u,-10.1,22.1-.65*u);target=(-.25,-.40,0.);scale=17.4+.4*u
    else:
        cam.location=(4.9+1.5*u,-11.6+1.1*u,17.8);target=(.65,-.53,.0);scale=18.4-.3*u
    cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    camd.ortho_scale=scale
    keys(cam,f,'location','rotation_euler');keys(camd,f,'ortho_scale')
    for k,field in enumerate(fields):
        on=bool(int(next(q for ms,q in reversed(data[case]) if ms%10==0 and ms<=t+1e-7)[field]))
        gates[k].location.z=.31 if on else .06
        gates[k].scale.z=1 if on else .015
        breaks[k].scale.z=.025 if on else 1
        breaks[k].location.z=-.25 if on else .235
        keys(gates[k],f,'location','scale');keys(breaks[k],f,'scale','location')
        for j,cell in enumerate(packets[k]):
            phase=((f-1)*(.039 if shot==0 else .043)+j/6+(k*.075))%1
            cell.location.x=(1 if k!=2 else -1)*(phase*8.45-4.225)
            dimming=max(.035,min(1.0,phase*13,(1-phase)*13))
            if not on:
                dimming*=1.0 if phase<.43 else .024
                if dimming<.025:cell.location.z=-.38
                else:cell.location.z=.236
            else:cell.location.z=.236
            cell.scale=(dimming,1,max(.012,dimming));keys(cell,f,'location','scale')
    status=row['node_status_hex']
    active=0 if status=='0027' else (1 if status=='0008' else 2)
    for i,ob in enumerate(LED):
        ob.scale.z=1 if i==active else .01; ob.location.z=.79 if i==active else .65;keys(ob,f,'location','scale')
    opened=sum(t>=u for u in (620,630,640,650,700)) if shot>=2 else 0
    for i,ob in enumerate(POLES):
        ob.location.z=.22 if i<opened else -.10;keys(ob,f,'location')
s.frame_set(a.start)
if a.blend:b.wm.save_as_mainfile(filepath=str(a.blend.resolve()),compress=True)
if not a.skip_render:
    s.frame_start=a.start;s.frame_end=a.end;s.render.filepath=str(a.out.resolve())+'/'
    b.render.render(animation=True)
