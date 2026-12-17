"""Static comparison of three fixed cases. Preserve extrema when thinning the logs."""
import csv
import sys
from pathlib import Path

root=Path(sys.argv[1])/"逐次轨迹"
output=Path(sys.argv[2])
series={}
for case in ("ideal","angle8","speed16"):
    with (root/(case+".csv")).open() as f:
        series[case]=[(float(r["time_s"]),float(r["speed_rpm"]),float(r["target_rpm"])) for r in csv.DictReader(f)]

parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 950 615" role="img">',
       '<title>同一速度给定下，角度反馈和转速反馈延迟的影响</title>',
       '<style>text{font-family:system-ui,sans-serif;fill:#182e3a}.minor{font-size:12px}.tick{font-size:11px;fill:#546875}.grid{stroke:#d7e4eb;stroke-width:1}</style>',
       '<rect width="950" height="615" fill="#fff"/><text x="54" y="42" font-size="23" font-weight="700">角度延迟和转速延迟，影响不同</text>',
       '<text class="minor" x="54" y="65">相同速度 PI、负载和给定；每条延迟曲线只延迟一种反馈。数据来自仿真。</text>']
legend=[("给定","#75828a"),("标称","#007a82"),("电角度延迟 8 ms","#bf542f"),("转速延迟 16 ms","#67559b")]
for x,(label,col) in zip((57,188,318,530),legend):
    parts.append(f'<path d="M{x} 91h28" stroke="{col}" stroke-width="3"/><text class="minor" x="{x+38}" y="95">{label}</text>')

def panel(x,y,w,h,tmin,tmax,ymin,ymax,xt,yt,caption):
    xx=lambda t:x+w*(t-tmin)/(tmax-tmin)
    yy=lambda v:y+h-h*(v-ymin)/(ymax-ymin)
    parts.append(f'<text x="{x}" y="{y-11}" font-size="14" font-weight="700">{caption}</text>')
    for v in yt:
        parts.append(f'<path class="grid" d="M{x} {yy(v):.2f}h{w}"/><text class="tick" x="{x-7}" y="{yy(v)+4:.2f}" text-anchor="end">{v}</text>')
    for t in xt:
        parts.append(f'<path class="grid" d="M{xx(t):.2f} {y}v{h}"/><text class="tick" x="{xx(t):.2f}" y="{y+h+16}" text-anchor="middle">{t:g}</text>')
    xa,xb=max(tmin,1.5),min(tmax,2.1)
    if xa<xb:
        parts.append(f'<rect x="{xx(xa):.2f}" y="{y}" width="{xx(xb)-xx(xa):.2f}" height="{h}" fill="#e3b690" opacity=".15"/>')
    for j,(case,col) in enumerate([(None,legend[0][1]),("ideal",legend[1][1]),("angle8",legend[2][1]),("speed16",legend[3][1])]):
        source=[r for r in series[case or "ideal"] if tmin<=r[0]<=tmax]
        key=1 if case else 2
        chosen={0,len(source)-1}
        for i in range(0,len(source),16):
            end=min(i+16,len(source))
            chosen.update((i,min(range(i,end),key=lambda k:source[k][key]),max(range(i,end),key=lambda k:source[k][key])))
        for i,record in enumerate(source[1:],1):
            if not case and record[key]!=source[i-1][key]:
                chosen.update((i-1,i))
        path=" ".join(("M" if n==0 else "L")+f"{xx(source[k][0]):.2f},{yy(source[k][key]):.2f}" for n,k in enumerate(sorted(chosen)))
        dash='stroke-dasharray="5 4"' if j==0 else ""
        parts.append(f'<path fill="none" d="{path}" stroke="{col}" stroke-width="2.1" {dash}/>')

panel(69,143,830,190,0,5,-800,1000,[0,1,2,3,4,5],[-600,-300,0,300,600,900],"完整转速变化 / r/min")
panel(69,415,830,140,1.4,2.3,300,850,[1.4,1.5,1.7,1.9,2.1,2.3],[300,400,500,600,700,800],"加载前后 / r/min（浅色区域为施加载荷）")
parts.append('<text class="minor" x="903" y="594" text-anchor="end">仿真时间 / s</text></svg>')
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text("\n".join(parts)+"\n")
