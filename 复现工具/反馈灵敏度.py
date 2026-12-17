"""Fixed sensitivity matrix. All values measure the true plant, not reported feedback."""
import argparse
import csv
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DT = 0.00005
MASK = 0xffffffff
SEEDS = (17, 41, 127)
LIMITS = {
    "steady_abs_error_rpm": 10.0, "load_dip_rpm": 90.0,
    "max_step_overshoot_pct": 10.0, "max_settle_or_observation_s": 0.85, "peak_true_current_A": 3.5,
}

@dataclass(frozen=True)
class Case:
    name: str
    group: str
    offset: int = 0
    jitter: int = 0
    angle_ms: int = 0
    speed_ms: int = 0
    seed: int = 41

def cases():
    yield Case("ideal", "ideal")
    for deg in (-75,-60,-45,-30,-15,15,30,45,60,75,100):
        yield Case(f"zero{deg:+d}", "zero", offset=deg)
    for deg in (2,8,20):
        for seed in SEEDS:
            yield Case(f"jitter{deg}_s{seed}", "jitter",jitter=deg,seed=seed)
    for ms in (1,2,4,8,16,32):
        yield Case(f"angle{ms}", "angle_latency",angle_ms=ms)
        yield Case(f"speed{ms}", "speed_latency",speed_ms=ms)
    for profile,(offset,jitter,angle,speed) in zip(
        ("light","medium","heavy"), ((15,2,2,2),(30,8,4,4),(45,20,8,8))
    ):
        for seed in SEEDS:
            yield Case(f"{profile}_s{seed}", "combined",offset,jitter,angle,speed,seed)

def audit_observer(rows, c):
    """Recompute delayed histories and the noise sequence without controller internals."""
    state = c.seed
    for i,row in enumerate(rows):
        ticks = 1 if i == 0 else 10
        for _ in range(ticks):
            state ^= (state << 13) & MASK
            state ^= state >> 17
            state ^= (state << 5) & MASK
        noise = c.jitter * ((state >> 8)/8388607.5 - 1)
        a = rows[max(0, i-2*c.angle_ms)]["theta_m_rad"]
        d = (a-row["theta_m_rad"]) * 4 * 180/math.pi + c.offset + noise
        v = rows[max(0, i-2*c.speed_ms)]["speed_rpm"]
        # Angles are logged to 7 decimal digits before reconstructing degrees.
        if abs(row["theta_e_error_deg"]-d)>0.00004 or abs(row["rpm_feedback"]-v)>1e-6:
            raise RuntimeError(f"{c.name}: feedback audit failed at {i} (expected {d:.7f}, {v:.6f})")

def score(rows):
    spans = [(0.2,1.5,600,600,1),(2.55,4.0,-450,1050,-1),(4.0,5.0001,0,450,1)]
    over,settle=[],[]
    censored=0
    for lo,hi,goal,delta,sign in spans:
        diffs = [(r["time_s"],r["speed_rpm"]-goal) for r in rows if lo<=r["time_s"]<hi]
        over.append(max(0.0,max(sign*d for _,d in diffs))*100/delta)
        censored+=int(abs(diffs[-1][1])>max(5,delta/100))
        settle.append(max((t-lo+0.0005 for t,d in diffs if abs(d)>max(5,delta/100)),default=0.0))
    steady=max(abs(r["speed_rpm"]-r["target_rpm"]) for r in rows
               if any(a<=r["time_s"]<b for a,b in ((1.35,1.5),(1.95,2.10),(3.75,4.0),(4.85,5.0001))))
    dip=max(0.0,600-min(r["speed_rpm"] for r in rows if 1.5<=r["time_s"]<2.1))
    current=max(math.hypot(r["id_A"],r["iq_A"]) for r in rows)
    return dict(steady_abs_error_rpm=steady,load_dip_rpm=dip,max_step_overshoot_pct=max(over),
                max_settle_or_observation_s=max(settle),peak_true_current_A=current),censored

def run(c,args):
    f=args.output/"逐次轨迹"/(c.name+".csv")
    bus=args.output/"逐次轨迹"/(c.name+"-CAN.csv")
    p=subprocess.run([str(args.sim),str(f),str(bus),"--feedback",*map(str,(
        c.offset,c.jitter,c.angle_ms*20,c.speed_ms*20,c.seed))],capture_output=True,text=True)
    row={"case":c.name,"group":c.group,"angle_offset_elec_deg":c.offset,"angle_noise_peak_elec_deg":c.jitter,
         "angle_delay_ms":c.angle_ms,"speed_delay_ms":c.speed_ms,"seed":c.seed}
    if p.returncode==3:
        # The process may leave a short trace for diagnosis, not for a pass metric.
        return {**row,"result":"integration_range",**dict.fromkeys(LIMITS),"unsettled_at_stage_end":None,"failed_checks":"integration_range"}
    if p.returncode:
        raise RuntimeError(f"{c.name}: simulator exit {p.returncode}: {p.stderr}")
    with f.open() as fp:
        trace=[{k:float(v) for k,v in x.items()} for x in csv.DictReader(fp)]
    if len(trace)!=10001 or any(abs(r['time_s']-i*.0005)>1e-8 for i,r in enumerate(trace)):
        raise RuntimeError(f"{c.name}: invalid trace timestamps")
    if not all(math.isfinite(v) for r in trace for v in r.values()):
        raise RuntimeError(f"{c.name}: nonfinite telemetry")
    audit_observer(trace,c)
    m,censored=score(trace)
    failures=[k for k,v in m.items() if v>LIMITS[k]]
    return {**row,"result":"fail" if failures else "pass",
            **{k:round(v,6) for k,v in m.items()},"unsettled_at_stage_end":censored,"failed_checks":";".join(failures)}

def table(path, rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description="反馈偏差、噪声与延迟灵敏度")
    p.add_argument("--output",type=Path,default=ROOT/"build/反馈灵敏度")
    p.add_argument("--sim",type=Path,default=ROOT/"build/servo_sim")
    p.add_argument("--jobs",type=int,default=2)
    a=p.parse_args()
    (a.output/"逐次轨迹").mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(lambda c:run(c,a),cases()))
    by_group={}
    for r in rows:
        d=by_group.setdefault(r["group"],{"pass":0,"fail":0,"integration_range":0})
        d[r["result"]]+=1
    if rows[0]["result"]!="pass" or all(r["result"]=="pass" for r in rows):
        raise RuntimeError("标称组须通过，且扫描须包含失败点")
    table(a.output/"逐次结果.csv", rows)
    summary={"sample_s":.0005,"integration_s":DT,"cases":len(rows),"criteria":LIMITS,
             "groups":by_group,"baseline_error_rpm":rows[0]["steady_abs_error_rpm"]}
    (a.output/"试验摘要.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
