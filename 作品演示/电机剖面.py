"""电机剖面与转速环。由 Blender 后台运行，参数见 --help。模型为动画剖面，不是加工图。"""
import bpy, sys, math, json, csv, bisect, argparse, hashlib, os
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
P=argparse.ArgumentParser()
P.add_argument('--csv',type=Path,required=True);P.add_argument('--pole-pairs',type=int,required=True);P.add_argument('--out',type=Path,required=True);P.add_argument('--start',type=int,default=0);P.add_argument('--end',type=int,default=480);P.add_argument('--blend',type=Path);P.add_argument('--samples',type=int,default=1)
a=P.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
with a.csv.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
times=[float(row['time_s']) for row in rows]
assert times[0]==0 and times[-1]>=5 and all(v<w for v,w in zip(times,times[1:])), '仿真记录不完整'
assert max(abs(math.remainder(float(v['theta_e_rad'])-a.pole_pairs*float(v['theta_m_rad']),2*math.pi)) for v in rows)<1e-4, '极对数与记录不符'
def real(t,key):return float(rows[max(0,bisect.bisect_right(times,t)-1)][key])
d=bpy.data; b=bpy.ops; b.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH';sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=2560,1440,100;sc.render.fps=24;sc.display.render_aa='FXAA'
sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=92;sc.view_settings.view_transform='Standard'
world=d.worlds.new('摄影棚');world.color=(.016,.025,.036);sc.world=world;sh=sc.display.shading
sh.light='STUDIO';sh.studio_light='paint.sl';sh.studiolight_rotate_z=.46;sh.color_type='MATERIAL';sh.background_type='WORLD';sh.show_cavity=True;sh.cavity_type='WORLD';sh.cavity_ridge_factor=.90;sh.cavity_valley_factor=.8;sh.show_shadows=False;sh.show_specular_highlight=True
def material(name,col,metal=0):
 m=d.materials.new(name);m.diffuse_color=(*col,1);m.roughness=.32;m.metallic=metal;return m
steel=material('碳钢',(.15,.195,.215),.58);titan=material('冷轧叠片',(.40,.48,.50),.60);edge=material('车削亮边',(.66,.73,.74),.76);dark=material('阳极氧化壳',(.045,.081,.091),.45);ink=material('防护橡胶',(.024,.04,.045));copper=material('漆包铜',(.79,.25,.058),.52);amber=material('铜端面',(.91,.45,.12),.35);north=material('磁极一',(.13,.64,.55),.29);south=material('磁极二',(.10,.31,.36),.48);board=material('控制板示意',(.065,.25,.21),.25);frost=material('陶瓷',(.54,.65,.64));line=material('电路刻线',(.57,.43,.18),.27)
def parent(n):
 o=d.objects.new(n,None);sc.collection.objects.link(o);return o
R=parent('转子总成');S=parent('定子总成');E=parent('前端盖');B=parent('节点电路（示意）')
def obj(n,me,m,par):
 o=d.objects.new(n,me);sc.collection.objects.link(o);o.parent=par;me.materials.append(m);return o
def mesh(n,vs,fs,m,par):
 me=d.meshes.new(n);me.from_pydata(vs,[],fs);me.update();return obj(n,me,m,par)
def ring(n,x1,x2,ri,ro,t1,t2,m,par,k=72):
 vs=[];fs=[]
 for i in range(k+1):
  t=t1+(t2-t1)*i/k;c=math.cos(t);s=math.sin(t)
  vs += [(x1,ri*c,ri*s),(x2,ri*c,ri*s),(x2,ro*c,ro*s),(x1,ro*c,ro*s)]
 for i in range(k):
  j=4*i
  for h in range(4):fs.append((j+h,j+4+h,j+4+(h+1)%4,j+(h+1)%4))
 fs += [(3,2,1,0),tuple(range(4*k,4*k+4))];return mesh(n,vs,fs,m,par)
tau=2*math.pi
def tube(n,pts,r,m,par,cyclic=False):
 c=d.curves.new(n,'CURVE');c.dimensions='3D';c.resolution_u=1;c.bevel_depth=r;c.bevel_resolution=2;c.resolution_u=2
 sp=c.splines.new('POLY');sp.points.add(len(pts)-1)
 for p,v in zip(sp.points,pts):p.co=(*v,1)
 sp.use_cyclic_u=cyclic;return obj(n,c,m,par)
def block(n,loc,dim,m,par,bev=.018):
 b.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.parent=par
 for v in o.data.vertices:
  for i in range(3):v.co[i]*=dim[i]
 o.data.materials.append(m)
 if bev:
  mod=o.modifiers.new('倒角','BEVEL');mod.width=bev;mod.segments=2
  mod=o.modifiers.new('平面法线','WEIGHTED_NORMAL')
 return o
def rod(n,x1,x2,r,y=0,z=0,m=edge,par=R,k=54):
 return ring(n,x1,x2,.00002,r,0,tau,m,par,k) if not (y or z) else offset(ring(n,x1,x2,.00002,r,0,tau,m,par,k),y,z)
def offset(o,y,z):o.location.y=y;o.location.z=z;return o
# 相轴为机械演示中固定轴线。剖开正上方的一扇壳体，保留叠片与端部绕组。
for j in range(20):
 x=-.675+j*.067
 ring('叠片 %02d'%j,x,x+.052,1.17,1.49,-.25,tau-1.48,titan if j%4 else steel,S)
for x in (-.71,.65):ring('压环',x,x+.058,1.18,1.51,-.25,tau-1.48,steel,S)
for idx in range(12):
 ang=idx*tau/12
 radial=lambda u,v,x:(x,u*math.cos(ang)-v*math.sin(ang),u*math.sin(ang)+v*math.cos(ang))
 # 不以绕组颜色推断三相接线；线圈仅示意空间结构。
 if 4.93<ang<6.1:continue
 ring('齿根 %02d'%idx,-.65,.65,.87,1.24,ang-.087,ang+.087,steel,S,5)
 ring('极靴 %02d'%idx,-.65,.65,.87,.91,ang-.185,ang+.185,edge,S,8)
 for turn in range(7):
  rr=.945+turn*.048;ww=.17+.008*math.sin(turn);length=.685
  coords=[]
  for cx,ct,beg in [(length-.10,ww-.07,0),(-length+.10,ww-.07,90),(-length+.10,-ww+.07,180),(length-.10,-ww+.07,270)]:
   for q in range(5):
    phi=math.radians(beg+q*90/4);coords.append(radial(rr,ct+.07*math.sin(phi),cx+.10*math.cos(phi)))
  tube('铜线 %02d-%d'%(idx,turn),coords,.021,copper if turn%3 else amber,S,True)
for j in range(10):
 x=-.69+j*.15
 ring('壳体筋 %02d'%j,x,x+.060,1.51,1.59,-.28,tau-1.46,dark,S)
ring('壳体',-.685,.69,1.49,1.525,-.28,tau-1.46,dark,S)
rod('转子芯',-.70,.72,.68,m=steel)
for j in range(2*a.pole_pairs):
 q=j*tau/(2*a.pole_pairs);dth=.48*tau/(2*a.pole_pairs)
 ring('磁极 %02d'%j,-.64,.65,.685,.792,q-dth,q+dth,north if j%2==0 else south,R,9)
for x in (-.71,.67):ring('转子压板',x,x+.056,.25,.72,0,tau,titan,R)
rod('输出轴',-1.04,1.74,.29,m=edge);rod('轴端',1.74,1.79,.255,m=titan)
for q in (1.34,1.46,1.58):ring('车削刻纹',q,q+.014,.289,.294,0,tau,steel,R)
block('轴端键槽示意',(1.38,0,.275),(.62,.092,.04),dark,R)
for q in range(6):
 t=q*tau/6+.23;rod('压板螺钉',.730,.753,.043,.5*math.cos(t),.5*math.sin(t),dark,R,k=10)
# 独立的端盖、轴承套与周向紧固孔
ring('端盖外缘',.87,1.02,1.28,1.57,0,tau,steel,E);ring('端盖亮边',1.02,1.035,1.45,1.53,0,tau,edge,E)
ring('轴承套',.84,1.11,.306,.51,0,tau,titan,E);ring('油封',1.11,1.13,.31,.46,0,tau,ink,E)
for j in range(6):
 t=j*tau/6
 ring('端盖筋',.9,1.0,.47,1.41,t-.085,t+.085,steel,E,7)
 rod('盖孔',1.02,1.04,.082,1.4*math.cos(t+.27),1.4*math.sin(t+.27),dark,E,k=16)
# 旁置控制板只作信号路径示意，不对应开发板 PCB 布局。
block('基板',(0,0,0),(2.65,1.55,.09),board,B,.07)
block('控制器',(0,.07,.095),(.64,.64,.11),dark,B)
for i in range(10):
 for s in (-1,1):
  block('引脚',(s*.36,-.22+i*.062,.07),(.13,.024,.025),edge,B,.002)
  block('引脚',(-.29+i*.062,.07+s*.36,.07),(.024,.13,.025),edge,B,.002)
for i in range(4):
 block('母线焊盘',(.67+i*.115,-.43,.07),(.07,.24,.035),amber,B,.015)
for i in range(3):
 block('端子',(-.9,-.4+i*.43,.21),(.47,.38,.31),steel,B,.022)
 block('端子开口',(-1.142,-.4+i*.43,.21),(.02,.22,.14),ink,B,.002)
for j in range(6):
 y=.16+j*.072;tube('走线',[(.33,y-.26,.054),(.55,y-.26,.054),(.69,y-.12,.054),(1.08,y-.12,.054)],.009,line,B)
for x in (-1.15,1.15):
 for y in (-.61,.61):tube('安装孔圈',[(x+.053*math.cos(i*tau/32),y+.053*math.sin(i*tau/32),.051) for i in range(32)],.012,amber,B,True)
cam=d.cameras.new('剖面镜头');ob=d.objects.new('剖面镜头',cam);sc.collection.objects.link(ob);sc.camera=ob;cam.type='ORTHO';cam.clip_end=100
def mix(a,b,k):return a+(b-a)*k
def smooth(k):k=max(0,min(1,k));return k*k*(3-2*k)
def frame(i):
 s=i/24.; target=Vector((0,0,0));E.hide_render=False
 if s<5: # 开场：静态剖面，不冒充电机转速
  k=smooth(s/5);az=mix(-.97,-.63,k);el=mix(.31,.43,k);distance=7;scale=mix(6.0,5.5,k);end=.00;rot=0;back=0;B.location=(0,-.2,-5)
 elif s<10:
  k=smooth((s-5)/5);az=mix(-.73,-1.04,k);el=mix(.39,.25,k);distance=8;scale=mix(6.0,8.15,k);end=1.19*k;rot=.36*k;back=-1.32*k;B.location=(0,0,-5)
 elif s<15:
  k=smooth((s-10)/5);az=mix(-.39,-.07,k);el=mix(.24,.07,k);distance=8;scale=mix(5.7,5.0,k);end=20.;rot=0;back=0;B.location=(0,0,-6)
  t=.51+.010*(s-10)/5; R.rotation_euler.x=real(t,'theta_m_rad');E.hide_render=True
 else:
  k=smooth((s-15)/5);az=mix(-1.04,-.72,k);el=mix(.66,.85,k);distance=9;scale=mix(8.0,7.85,k);end=.62;rot=.02;back=-.48;B.location=(.98,-1.7,-1.05)
 R.location.x=rot;S.location.x=back;E.location.x=end
 if not 10<=s<15:R.rotation_euler.x=0
 if s>=15:target=Vector((.05,-.42,-.13))
 ob.location=target+Vector((math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)))*distance
 ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler();cam.ortho_scale=scale;cam.shift_x=-.135;cam.shift_y=(-.09 if s>=15 else .012)
 # 画面左侧留给标注。仅把实际可见的几何投影给图文层。
 bpy.context.view_layer.update();verts={}
 for n,v in [('定子',Vector((back-.12,.38,1.40))),('磁极',Vector((rot+.63,-.56,.49))),('端盖',Vector((end+.99,-1.36,-.14))),('节点',B.location+Vector((.0,.02,.20)))]:
  c=world_to_camera_view(sc,ob,v);verts[n]=[round(c.x*2560,1),round((1-c.y)*1440,1)]
 return verts
sc.frame_start=1;sc.frame_end=480
if a.blend:
 for i in range(480):
  frame(i)
  for o,p in ((ob,'location'),(ob,'rotation_euler'),(cam,'ortho_scale'),(cam,'shift_x'),(cam,'shift_y'),(R,'rotation_euler'),(R,'location'),(S,'location'),(E,'location'),(E,'hide_render'),(B,'location')):
   o.keyframe_insert(data_path=p,frame=i+1)
 sc.frame_set(1);b.wm.save_as_mainfile(filepath=str(a.blend.absolute()),compress=True)
source_id=hashlib.sha256(Path(__file__).read_bytes()+str(bpy.app.version).encode()+str(a.pole_pairs).encode()+a.csv.read_bytes()).hexdigest()
for i in range(a.start,a.end,a.samples):
 pic,meta=a.out/f'{i:04}.jpg',a.out/f'{i:04}.json'
 if pic.is_file() and meta.is_file():
  try:
   if json.loads(meta.read_text()).get('_source')==source_id:
    with pic.open('rb') as io:
     io.seek(-2,2)
     if io.read()==b'\xff\xd9':continue
  except (OSError,ValueError):pass
 if a.blend:sc.frame_set(i+1)
 loc=frame(i);loc['_source']=source_id
 workpic=pic.with_name(f'.{i:04}.{os.getpid()}.jpg');workmeta=meta.with_name(f'.{i:04}.{os.getpid()}.json')
 sc.render.filepath=str(workpic.absolute());b.render.render(write_still=True)
 workmeta.write_text(json.dumps(loc,ensure_ascii=False));os.replace(workpic,pic);os.replace(workmeta,meta)
