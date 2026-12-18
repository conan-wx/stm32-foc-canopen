"""从主机逐拍表重算判据，不调用控制器内部函数。"""
import csv, math, sys
from itertools import groupby
from pathlib import Path

def require(ok, detail):
    if not ok:
        raise SystemExit("验收失败：" + str(detail))

def main(trace, output):
    with Path(trace).open(encoding="utf8",newline="") as f:
        groups={k:list(g) for k,g in groupby(csv.DictReader(f),key=lambda x:x["case"])}
    require(set(groups)==set("v5_baseline gated no_new_command external_drive missing_feedback no_permission".split()),"工况")
    summary=[]
    for k,rows in groups.items():
        by={int(r["ms"]):r for r in rows}
        require(list(by)==sorted(by) and len(by)==len(rows) and len(rows)==902,k)
        require(all(math.isfinite(float(r["shaft_rpm"])) for r in rows),k)
        require(all((r["tpdo_rpm"]!="")==bool(int(r["tpdo_received"])) for r in rows),k)
        for r in rows:
            if r["tpdo_rpm"]!="":
                require(abs(float(r["shaft_rpm"])-int(r["tpdo_rpm"])) <= .500001,(k,r["ms"],"TPDO量化"))
            if r["node_status_hex"]!="0027":
                require(int(r["target_rpm"])==0,(k,r["ms"],"未使能"))
        require(all(not int(by[t]["tpdo_received"]) for t in range(1600,1850,10)),(k,"断链"))
        require(by[1691]["node_fault_hex"]=="8130" and float(by[1691]["shaft_rpm"])>599,(k,"滑行起点"))
        during=[r for r in rows if int(r["ms"])>=1850]
        first=lambda pred:next((r for r in during if pred(r)),None)
        qualified=first(lambda r:r["gate_state"]=="handshake")
        enabled=first(lambda r:r["node_status_hex"]=="0027")
        reverse=first(lambda r:int(r["target_rpm"])<0)
        if k in ("gated","no_new_command"):
            times=[int(r["ms"]) for r in during if int(r["tpdo_received"]) and abs(int(r["tpdo_rpm"]))<=30]
            first5=next(t for t in times if all(t-i*10 in times for i in range(5)))
            require(qualified and int(qualified["ms"])==first5,(k,"5个连续反馈"))
            require(enabled and int(enabled["ms"])==first5+40 and int(enabled["target_rpm"])==0,(k,"逐步使能"))
            require(by[2000]["command_result"]=="0" and 0<float(enabled["shaft_rpm"])<30.5,k)
            require(all(int(r["target_rpm"])==0 for r in during if int(r["ms"])<8500),k)
            require((reverse and reverse["ms"]=="8500") if k=="gated" else reverse is None,k)
        elif k=="v5_baseline":
            require(enabled and enabled["ms"]=="1930" and float(enabled["shaft_rpm"])>500,k)
            require(reverse and reverse["ms"]=="2000",k)
        else:
            require(qualified is None and enabled is None and reverse is None,k)
            if k=="external_drive":
                require(min(float(r["shaft_rpm"]) for r in during)>590,k)
            elif k=="missing_feedback":
                require(by[3520]["gate_state"]=="observing" and by[3530]["gate_state"]=="idle",k)
                require(all(r["gate_state"]=="idle" for r in during if int(r["ms"])>=3530),k)
            else:
                require(all(r["authorize_result"]=="-1" for r in during),k)
        summary.append([k,by[1691]["shaft_rpm"],qualified["ms"] if qualified else "",
                        enabled["ms"] if enabled else "",enabled["shaft_rpm"] if enabled else "",
                        enabled["tpdo_rpm"] if enabled else "",by[2000]["command_result"],
                        reverse["ms"] if reverse else "",by[9000]["target_rpm"],by[9000]["shaft_rpm"]])
    # Before the shared input discontinuity both comparison groups have identical shaft and target.
    for x,y in zip(groups["v5_baseline"],groups["gated"]):
        if 300<=int(x["ms"])<=1900:
            require(x["shaft_rpm"]==y["shaft_rpm"] and x["target_rpm"]==y["target_rpm"],("不同起点",x["ms"]))
    with Path(output).open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("case fault_shaft_rpm qualified_ms enabled_ms enabled_shaft_rpm enabled_tpdo_rpm early_command_accepted first_reverse_target_ms final_target_rpm final_shaft_rpm".split())
        w.writerows(summary)
    print("通过：6 组 5412 行，核对实际速度、量化反馈、连续五拍、逐步使能与独立新给定。")
if __name__=="__main__":
    main(*sys.argv[1:])
