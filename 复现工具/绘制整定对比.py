"""SVG figure from the logged H3 simulation, never from the reported metrics."""
from pathlib import Path
import csv,sys
report=Path(sys.argv[1]);root=report/'复核过程';target=Path(sys.argv[2])
with (report/'留出组.csv').open() as f:tests=[r for r in csv.DictReader(f) if r['case']=='H3']
raw=[]
for sc in tests:
 p=root/('H3_'+sc['kp']+'_'+sc['ki']+'.csv')
 with p.open() as f:raw.append([{k:float(r[k]) for k in ('time_s','target_rpm','speed_rpm')} for r in csv.DictReader(f)])
head='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 620" role="img"><title>留出工况 H3 的转速响应与加载细节</title><style>text{font-family:system-ui,sans-serif;fill:#253742} .t{font-size:13px}.g{stroke:#d6e0e4;stroke-width:1}</style><rect width="980" height="620" fill="white"/>'
sv=[head,'<text x="60" y="46" font-size="25" font-weight="700">转速阶跃与突加载荷</text>','<text class="t" x="60" y="72">留出工况 H3　惯量 0.00036 kg·m²　负载阶跃 0.087 N·m　曲线来自仿真</text>']
for x,name,col in [(65,'给定','#748391'),(205,'原参数','#bc602a'),(355,'整定参数','#087c80')]:
 sv+= [f'<path d="M{x} 95h32" stroke="{col}" stroke-width="3"/><text class="t" x="{x+40}" y="100">{name}</text>']
def panel(x,y,w,h,lo,hi,amin,amax,ticks,ys,title):
 X=lambda t:x+(t-lo)/(hi-lo)*w;Y=lambda v:y+h-(v-amin)/(amax-amin)*h
 sv.append(f'<text x="{x}" y="{y-12}" font-size="14" font-weight="650">{title}</text>')
 for tick in ticks:
  sv.append(f'<line class="g" x1="{X(tick)}" y1="{y}" x2="{X(tick)}" y2="{y+h}"/><text class="t" x="{X(tick)}" y="{y+h+18}" text-anchor="middle">{tick:g}</text>')
 for tick in ys:
  sv.append(f'<line class="g" x1="{x}" y1="{Y(tick)}" x2="{x+w}" y2="{Y(tick)}"/><text class="t" x="{x-8}" y="{Y(tick)+4}" text-anchor="end">{tick:g}</text>')
 for j,(rows,key,color) in enumerate([(raw[0],'target_rpm','#748391'),(raw[0],'speed_rpm','#bc602a'),(raw[1],'speed_rpm','#087c80')]):
  data=[r for r in rows if lo<=r['time_s']<=hi]
  selected={0,len(data)-1,*range(0,len(data),max(1,len(data)//900))}
  for k in range(1,len(data)):
   if data[k]['target_rpm']!=data[k-1]['target_rpm']: selected.update((k-1,k))
  path=' '.join(('M' if i==0 else 'L')+f"{X(data[k]['time_s']):.2f},{Y(data[k][key]):.2f}" for i,k in enumerate(sorted(selected)))
  dash=' stroke-dasharray="6 4"' if j==0 else ''
  sv.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.2"{dash}/>')
panel(70,145,850,190,0,5,-650,850,[0,1,2,3,4,5],[-600,-300,0,300,600],'全程转速 / rpm')
panel(70,406,850,145,1.44,1.92,515,625,[1.45,1.5,1.6,1.7,1.8,1.9],[525,550,575,600,625],'加载后转速 / rpm')
sv+=['<text x="920" y="597" text-anchor="end" font-size="13">仿真时间 / s</text></svg>']
target.parent.mkdir(parents=True,exist_ok=True);target.write_text(''.join(sv))
