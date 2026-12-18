"""给随包 .blend 拍摄指定编号的 2K 帧；缺帧可续拍。"""
import bpy,sys
from pathlib import Path
p,a,b=sys.argv[sys.argv.index('--')+1:];p=Path(p);p.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
assert s.render.resolution_x==2560 and s.render.resolution_y==1440 and s.render.resolution_percentage==100
for f in range(int(a),int(b)+1):
    file=p/f'{f:04d}.jpg'
    if file.is_file() and file.stat().st_size>4000:
        with file.open('rb') as h:
            h.seek(-2,2)
            if h.read()==b'\xff\xd9':continue
    s.frame_set(f);s.render.filepath=str(file.resolve());bpy.ops.render.render(write_still=True)
