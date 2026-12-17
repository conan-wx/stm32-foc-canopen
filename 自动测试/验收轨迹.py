import csv,json,math,sys
from pathlib import Path
folder=Path(sys.argv[1])
def rows(p):
    with p.open() as f: return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
def require(condition, explanation):
    if not condition: raise SystemExit(explanation)
a=rows(folder/'转速与负载.csv'); b=rows(folder/'失联轨迹.csv')
def span(lo,hi): return [r for r in a if lo<=r['time_s']<hi]
require(len(a)==10001 and all(abs(r['time_s']-i*.0005)<1e-8 for i,r in enumerate(a)),'样本数或步长不符')
require(all(math.isfinite(v) for r in a for v in r.values()),'非有限数值')
zero_sum=max(abs(r['ia_A']+r['ib_A']+r['ic_A']) for r in a)
require(zero_sum<3e-6,'三相电流不平衡')
require(all(-1e-6<=r[k]<=1.000001 for r in a for k in ['duty_a','duty_b','duty_c']),'占空比越界')
require(all(abs(r['iq_ref_A'])<=3 for r in a),'电流指令超限')
error=[max(abs(r['speed_rpm']-rpm) for r in span(lo,hi)) for lo,hi,rpm in [(1.35,1.5,600),(1.95,2.10,600),(3.75,3.99,-450),(4.85,5.001,0)]]
require(max(error)<1,'稳定窗口误差超过 1 rpm')
dip=600-min(r['speed_rpm'] for r in span(1.5,2.1))
require(5<dip<70,'未出现可分辨的负载扰动或下跌过大')
trip=next(r for r in b if r['statusword']==8)
require(abs(trip['time_s']-1.891)<0.0001,'失联故障锁存时间不符')
require(all(r['target_rpm']==0 and r['iq_ref_A']==0 and r['statusword']==8 for r in b if r['time_s']>=trip['time_s']),'失联后给定未清空或故障未锁存')
report={'duration_s':a[-1]['time_s'],'trace_samples':len(a),'load_step_Nm':.055,'load_speed_dip_rpm':round(dip,6),'initial_overshoot_rpm':round(max(r['speed_rpm'] for r in span(.2,1.5))-600,6),'max_abs_measured_iq_A':round(max(abs(r['iq_A']) for r in a),6),'steady_windows_max_abs_error_rpm':error,'rpdo_watchdog_fault_s':trip['time_s'],'last_rpdo_s':1.79,'max_abs_three_phase_sum_A':zero_sum}
(folder/'验证结果.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
