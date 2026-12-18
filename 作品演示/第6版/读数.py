"""从低速再使能逐次记录选取画面；时钟均为输入 CSV 的毫秒值。"""
import csv,bisect,math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
DEFAULT=ROOT/'试验记录/低速再使能/逐次记录.csv'

def status(r): return int(str(r['node_status_hex']),16)&0x6f
def val(r,k,default=0):
    v=r.get(k)
    return float(v) if v not in (None,'','NA','nan') else default
def integer(r,k):return int(val(r,k))
def received(r):return bool(integer(r,'tpdo_received'))
def target(r):return integer(r,'target_rpm')
def shaft(r):return val(r,'shaft_rpm')
def low(r):return integer(r,'low_count')
def tm(r):return integer(r,'ms')
def smooth(x):
    x=max(0,min(1,x));return x*x*(3-2*x)
def lerp(a,b,x):return a+(b-a)*x
class Data:
    def __init__(self,p=DEFAULT):
        self.groups={}
        with open(p,encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f): self.groups.setdefault(r['case'],[]).append(r)
        self.ts={k:[tm(r) for r in v] for k,v in self.groups.items()}
        assert set(('gated','v5_baseline','external_drive','missing_feedback','no_new_command','no_permission'))<=set(self.groups)
        for k,ts in self.ts.items():assert ts==sorted(set(ts)) and len(ts)>=20,k
        g=self.groups['gated']
        self.end=tm(g[-1])
        auth=[tm(r) for r in g if tm(r)>0 and r['authorize_result'] in ('1','accepted')]
        self.auth=auth[-1]
        adv=[tm(r) for r in g if tm(r)>=self.auth and r['request_rpm'] and val(r,'request_rpm')<0]
        self.early=adv[0]
        self.new=next(tm(r) for r in g if tm(r)>self.auth and target(r)<0)
        self.ready=next(tm(r) for r in g if tm(r)>self.auth and low(r)>=5)
        self.ena=next(tm(r) for r in g if tm(r)>=self.ready and status(r)==0x27)
        self.fault=next(tm(r) for r in g if status(r)==8)
        self.zero=next(tm(r) for r in g if tm(r)>self.auth and low(r)>0)
        assert self.ready<=self.ena<=self.new<=self.end
    def at(self,case,t):
        return self.groups[case][max(0,bisect.bisect_right(self.ts[case],t+1e-6)-1)]
    def cut(self,frame,n):
        # 同一组关键镜头，秒表跳跃时使用硬切；逐段明确标注试验和时钟。
        f=frame/max(1,n-1)
        intervals=(0,.23,.51,.79,1.)
        j=min(3,max(0,bisect.bisect_right(intervals,f+1e-9)-1))
        u=(f-intervals[j])/(intervals[j+1]-intervals[j])
        if j==0: a,b=max(0,self.fault-220),self.early+85
        elif j==1:a,b=self.early+85,max(self.early+100,self.zero-30)
        elif j==2:a,b=self.zero-15,self.ena+15
        else:a,b=self.new-75,min(self.end,self.new+450)
        return j,max(0,min(1,u)),lerp(a,b,max(0,min(1,u)))
