"""读取固件主机试验日志；时间、门状态与速度指令取自同一行。"""
import csv,math
from pathlib import Path
from bisect import bisect_right
ROOT=Path(__file__).resolve().parents[2]
DEFAULT=ROOT/'试验记录/反馈抖动/逐毫秒.csv'
CASES=('jitter_pass','burst_short')
FPS=12; BFRAMES=288
def bcases(frame):return CASES if frame<=216 else (CASES[0],'burst_equal_span')
def integer(k,j):return int(float(k[j]))
def bt(frame):
    """镜头用慢动作扫过 15–65 ms；随后定格仿真时钟，摄影机继续运动。"""
    keys=((0,15),(1.0,19),(2.0,20),(4.2,29),(6.9,40),(9.1,49),(10.5,52),(13.9,60),(15.0,65),(18.0,65))
    if frame>216:
        return min(63,20+int((frame-217)*43/57))
    sec=(frame-1)/FPS
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if sec<=b:return math.floor(1e-7+x+(y-x)*(sec-a)/(b-a))
    return 65
class Trial:
    def __init__(self,path=DEFAULT):
        self.rows={};self.events={};self.T={}
        with open(path,encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                case=r['case']
                self.rows.setdefault(case,[]).append(r)
        for case,rs in self.rows.items():
            rs.sort(key=lambda r:integer(r,'ms'));self.T[case]=[integer(r,'ms') for r in rs]
            assert len(set(self.T[case]))==len(rs),(case,'重复时刻；请按策略分组')
            self.events[case]=[r for r in rs if r['rx_ms'].strip() not in ('','-')]
        self.first={k:[r for r in self.events[k] if 10 <= integer(r,'source_ms') <= 50] for k in (*CASES,'burst_equal_span')}
        for k in CASES:
            assert len(self.first[k])==5,(k,'不到五帧')
    def at(self,case,ms):return self.rows[case][max(0,bisect_right(self.T[case],ms)-1)]
    def firstms(self,k):return [integer(r,'rx_ms') for r in self.first[k]]
