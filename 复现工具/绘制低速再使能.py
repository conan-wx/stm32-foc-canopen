"""用逐次记录生成两种主站策略的模型轴速对照。"""
import csv, sys
from pathlib import Path

def main(src,dst):
    with Path(src).open(encoding="utf8",newline="") as f: rows=list(csv.DictReader(f))
    get=lambda name:[r for r in rows if r["case"]==name]
    legacy,gate=get("v5_baseline"),get("gated")
    f=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="530" viewBox="0 0 960 530">','<rect width="960" height="530" fill="#fff"/>',
       '<g font-family="Noto Sans CJK SC, sans-serif" fill="#21323c">','<text x="44" y="37" font-size="25">给定清零后，轴还在转</text>',
       '<text x="44" y="65" font-size="15">同一电机模型，1600–1850 ms 通信中断；1900 ms 两组同时授权。</text>']
    def ln(x1,y1,x2,y2,color,width=1,dash=None):
        f.append(f'<path d="M{x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f}" stroke="{color}" stroke-width="{width}" fill="none"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    def txt(x,y,body,size=14,anchor="start",color="#21323c"):
        f.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" fill="{color}">{body}</text>')
    X=lambda t:86+824*float(t)/9000
    Y=lambda v:340-(float(v)+300)*204/1000
    for v in (-240,0,300,600):
        ln(X(0),Y(v),X(9000),Y(v),"#dee6e5"); txt(74,Y(v)+5,str(v),13,"end")
    txt(86,120,"模型轴速 (r/min)"); txt(913,365,"时间 (s)",13,"end")
    f.append(f'<rect x="{X(1600):.2f}" y="131" width="{X(1850)-X(1600):.2f}" height="210" fill="#eca243" opacity=".18"/>')
    for t in [0,1000,2000,4000,6000,8000]:
        ln(X(t),340,X(t),344,"#71818b");txt(X(t),362,str(t//1000),13,"middle")
    for series,colour in ((legacy,"#aa4829"),(gate,"#096968")):
        points=" ".join(f"{X(r['ms']):.2f},{Y(r['shaft_rpm']):.2f}" for r in series)
        f.append(f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="2.8"/>')
    for series,t,color in ((legacy,1930,"#aa4829"),(gate,7730,"#096968")):
        r=next(r for r in series if int(r["ms"])==t)
        f.append(f'<circle cx="{X(t):.2f}" cy="{Y(r["shaft_rpm"]):.2f}" r="5" stroke="white" stroke-width="1.6" fill="{color}"/>')
    ln(85,93,120,93,"#aa4829",3);txt(127,98,"原主站：不检查低速")
    ln(352,93,387,93,"#096968",3);txt(394,98,"新主站：授权后检查连续五条低速反馈")
    txt(50,407,"●  1.930 s 原主站以零给定使能，模型轴速仍为 532.42 r/min。",16,color="#aa4829")
    txt(50,444,"●  7.730 s 新主站以零给定使能，此时模型轴速为 29.29 r/min。",16,color="#096968")
    txt(50,486,"2.000 s 的反向指令被新主站拒绝；8.500 s 重新提交后才接受。曲线是模型轴速，不是节点速度指令。",14)
    f.append("</g></svg>")
    Path(dst).write_text("\n".join(f)+"\n",encoding="utf8")
if __name__=="__main__": main(*sys.argv[1:])
