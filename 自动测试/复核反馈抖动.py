"""Read the recorded virtual-bus experiment; checks can also be run on the archived CSV."""
import csv
import itertools
import sys

def require(ok, what):
    if not ok:
        raise SystemExit("不符：" + str(what))

with open(sys.argv[1], encoding="utf-8", newline="") as f:
    groups = {case: list(rows) for case, rows in itertools.groupby(csv.DictReader(f), key=lambda row: row["case"])}
require(set(groups) == {"jitter_pass", "burst_short", "burst_equal_span", "over_interval",
                        "feedback_loss", "no_permission", "no_new_command", "strict_jitter", "strict_nominal"}, "工况")
for name, rows in groups.items():
    require([int(r["ms"]) for r in rows] == list(range(156)), (name, "时间轴"))
    events = [r for r in rows if r["rx_ms"] != ""]
    timing = {"burst_short":[20,28,36,44,52], "burst_equal_span":[20,32,44,56,60],
              "over_interval":[20,29,42,51,60], "strict_nominal":[20,30,40,50,60]}.get(name,[20,29,40,49,60])
    require([int(r["rx_ms"]) for r in events[1:6]] == timing, (name, "本机到帧"))
    require([int(r["source_ms"]) for r in events[1:6]] == [10,20,30,40,50], (name, "源端采样"))
    old = None
    for r in events:
        t, src = int(r["rx_ms"]), int(r["source_ms"])
        require(t == int(r["ms"]) and src < t and r["accepted"] == "1", (name, t, "接收"))
        require(int(r["tpdo_rpm"]) == round(float(rows[src]["model_rpm"])), (name,t,"源时刻模型量化"))
        require(r["gap_ms"] == ("" if old is None else str(t-old)), (name, t, "间隔"))
        old = t
    permits = [int(r["ms"]) for r in rows if r["permit"] == "1"]
    require(permits == ([] if name == "no_permission" else [10]), (name,"授权"))
    require(rows[55]["command_result"] == "0", (name,"过早命令"))
    reached = [int(r["ms"]) for r in rows if r["gate_state"] == "handshake"]
    allow = name in {"jitter_pass", "strict_nominal", "no_new_command", "feedback_loss"}
    require(bool(reached) == allow and (not reached or reached[0] == 60), (name,"首轮握手"))
    released = [int(r["ms"]) for r in rows if r["gate_state"] == "released"]
    require(released == (list(range(120,156)) if name in {"jitter_pass", "strict_nominal", "no_new_command"} else []),
            (name,"完成握手"))
    require(all(r["node_target_rpm"] == "0" and r["demand_rpm"] == "0" for r in rows if int(r["ms"]) < 125),
            (name,"提前施加给定"))
    if name in {"jitter_pass", "strict_nominal"}:
        require(rows[125]["command_result"] == "1" and rows[125]["demand_rpm"] == "-240", (name,"新命令"))
        require(all(r["node_target_rpm"] == ("0" if int(r["ms"]) < 130 else "-240") for r in rows), (name,"节点应用"))
    else:
        require(all(r["demand_rpm"] == r["node_target_rpm"] == "0" for r in rows), (name,"未放行"))
    for r in rows:
        if r["rx_ms"] == "":
            require(all(r[k] == "" for k in ["source_ms","tpdo_rpm","accepted","gap_ms"]), (name,r["ms"],"缺帧为空"))
require(groups["burst_short"][52]["low_count"] == "5" and groups["burst_short"][52]["span_ms"] == "32", "压缩")
require(groups["burst_equal_span"][60]["low_count"] == "1" and groups["burst_equal_span"][60]["span_ms"] == "0", "末间隔4")
require(groups["over_interval"][42]["low_count"] == "1" and groups["over_interval"][42]["gap_ms"] == "13", "间隔13")
require(groups["feedback_loss"][72]["gate_state"] == "handshake" and groups["feedback_loss"][73]["gate_state"] == "idle", "握手中断")
require(groups["strict_jitter"][60]["low_count"] == "1", "严格模式拒绝抖动")
require(groups["no_new_command"][125]["command_rpm"] == "" and groups["no_new_command"][155]["master_stage"] == "await_command", "无新命令")
print("通过：9 组 × 156 个本机时刻；源端采样、低速窗口、握手顺序和给定逐项相符。")
