"""Independent 2 kHz telemetry check for the 20 kHz online score, including sign and window boundaries."""
import csv,itertools,math,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=Path(sys.argv[1]);records=list(csv.DictReader((out/'留出组.csv').open()));data=out/'复核过程';data.mkdir(exist_ok=True)
def near(a,b,tol,key):
    if abs(a-b)>tol: raise AssertionError(f'{key}: raw={a}, online={b}, tol={tol}')
for scenario in records:
    prefix=scenario['case']+'_'+scenario['kp']+'_'+scenario['ki']
    fp=data/(prefix+'.csv');bp=data/(prefix+'_bus.csv')
    args=[str(root/'build/servo_sim'),str(fp),str(bp),'--case',*[scenario[k] for k in ('J','B','load_Nm','kp','ki')]]
    subprocess.run(args,check=True)
    with fp.open() as f: trace=list(csv.DictReader(f))
    for label,t0,t1,goal,delta,sgn in [('pos',.2,1.5,600,600,1),('rev',2.55,4,-450,1050,-1),('stop',4.,5.00001,0,450,1)]:
        seg=[(float(x['time_s']),float(x['speed_rpm'])-goal) for x in trace if t0<=float(x['time_s'])<t1]
        overshoot=max(0,max(sgn*v for _,v in seg))*100/delta
        settle=max((t-t0+.0005 for t,v in seg if abs(v)>max(5,.01*delta)),default=0)
        near(overshoot,float(scenario['overshoot_'+label+'_pct']),.015,'overshoot')
        near(settle,float(scenario['settle_'+label+'_s']),.00055,'settle')
    lo=[(float(r['time_s']),abs(float(r['speed_rpm'])-600)) for r in trace if 1.5<=float(r['time_s'])<2.1]
    near(max(err for _,err in lo),float(scenario['load_error_rpm']),.035,'load error')
print(f'{len(records)} 组留出轨迹验证通过：2 kHz 记录复算超调、稳定时间和加载偏差。')
