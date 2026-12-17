"""Select on named development cases, freeze the winner, then run the hold-out once."""
import argparse,csv,itertools,json,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KEYS="overshoot_pos_pct overshoot_rev_pct overshoot_stop_pct settle_pos_s settle_rev_s settle_stop_s load_return_s load_error_rpm iq_limit_s".split()
# (id, inertia in kg*m^2, viscous friction, load torque N*m); listed before fitting.
TRAIN=[("T1",.00020,.00010,.055),("T2",.00012,.00016,.040),("T3",.00032,.00006,.075)]
HOLD=[("H1",.00015,.00008,.035),("H2",.00027,.00017,.063),("H3",.00036,.00013,.087),("H4",.00010,.00020,.064)]
BASE=(.085,4.5)
GRID=list(itertools.product((.065,.09,.13,.18,.25,.32),(.40,.80,1.30,2.10,3.20,4.50)))
def run(item):
    gains,case=item
    tag,j,b,load=case;kp,ki=gains
    cmd=[str(ROOT/'build/servo_sim'),'--sweep',*map(str,(j,b,load,kp,ki))]
    vals=list(map(float,subprocess.check_output(cmd,text=True).strip().split(',')))
    assert len(vals)==len(KEYS)
    return dict(case=tag,kp=kp,ki=ki,J=j,B=b,load_Nm=load,**dict(zip(KEYS,vals)))
def worst(rows):
    return dict(overshoot=max(r[k] for r in rows for k in KEYS[:3]),settling=max(r[k] for r in rows for k in KEYS[3:6]),load_return=max(r['load_return_s'] for r in rows),load_dip=max(r['load_error_rpm'] for r in rows),sat=max(r['iq_limit_s'] for r in rows))
def rank(g):
    # Hard accept bandwidth and load rejection; then minimize worst overshoot, settle, load error.
    within=g['settling']<=.8 and g['load_return']<=.50 and g['load_dip']<=100
    return (not within, round(g['overshoot'],3),round(g['settling'],3),round(g['load_dip'],3))
def dump(path,rows):
    with path.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=ROOT/'build/速度环整定');ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        dev=list(ex.map(run,itertools.product([BASE,*GRID],TRAIN)))
        breakdown={g:worst([r for r in dev if (r['kp'],r['ki'])==g]) for g in [BASE,*GRID]}
        winner=min([BASE,*GRID],key=lambda g:(rank(breakdown[g]),g))
        if rank(breakdown[winner])[0]: raise SystemExit("开发组没有满足响应约束的参数")
        final=list(ex.map(run,itertools.product([BASE,winner],HOLD)))
    dump(a.output/'开发组.csv',dev);dump(a.output/'留出组.csv',final)
    report={'units':{'overshoot':'% of step','settling':'s','load_return':'s','load_dip':'rpm','sat':'s'},'grid_candidates':len(GRID),'training_cases':len(TRAIN),'heldout_cases':len(HOLD),'baseline':BASE,'selected':winner,'train_baseline':breakdown[BASE],'train_selected':breakdown[winner],'heldout_baseline':worst(final[:len(HOLD)]),'heldout_selected':worst(final[len(HOLD):])}
    (a.output/'整定摘要.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
