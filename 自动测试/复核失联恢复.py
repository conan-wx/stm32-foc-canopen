"""从事件记录核对失联、握手和新命令的因果顺序。"""
import csv
import sys
from collections import defaultdict
from pathlib import Path


def require(test, message):
    if not test:
        raise ValueError(message)


def verify(path):
    cases = defaultdict(dict)
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            case, t = row["case"], int(row["ms"])
            require(t not in cases[case], f"{case} 重复时间 {t}")
            cases[case][t] = {k: (v if k == "master_stage" else int(v, 16 if k.endswith("_hex") else 10))
                              for k, v in row.items() if k not in {"case", "ms"}}
    masks = {"baseline": 0, "drop_rpdo": 1, "drop_sync": 2, "drop_tpdo": 4, "drop_all": 7,
             "no_permission": 1, "no_new_command": 1}
    require(cases.keys() == masks.keys(), "缺少工况")
    for name, mask in masks.items():
        rs = cases[name]
        rf = name not in ("baseline", "drop_tpdo")
        require(set(rs) == set(range(0, 801, 10)) | ({391} if rf else set()), name + " 时间缺失")
        require(all(rs[t]["target_rpm"] == 600 for t in range(60, 300, 10)), name + " 初始给定不符")
        for t in range(300, 550, 10):
            r = rs[t]
            expect = (not mask & 1, not mask & 2, not mask & 6)
            require(tuple(r[k] for k in ("rpdo_received","sync_received","tpdo_received")) == expect,
                    f"{name} {t} 报文与中断脚本不符")
        if name == "baseline":
            require(all(rs[t]["target_rpm"] == 600 and rs[t]["node_fault_hex"] == 0
                        for t in range(60, 801, 10)), "基线中断")
            continue
        t_lock = 400 if mask == 1 else 330
        require(min(t for t, r in rs.items() if t >= 300 and r["master_stage"] == "locked") == t_lock,
                name + " 主站闭锁")
        t_zero = 391 if rf else 330
        require(min(t for t,r in rs.items() if t>=300 and r["target_rpm"]==0) == t_zero,
                name + " 目标归零")
        require(all(r["node_fault_hex"] == (0x8130 if rf and t>=391 and
                     (t<620 or name=="no_permission") else 0) for t,r in rs.items()), name + " 故障码")
        require(all(r["target_rpm"] == 0 for t,r in rs.items() if t_zero <= t < 700),
                name + " 未指令重启")
        if name == "no_permission":
            require(rs[620]["authorize_accepted"] == -1 and rs[700]["command_accepted"] == 0 and
                    all(r["node_status_hex"]==8 and r["target_rpm"]==0 for t,r in rs.items() if t>=391),
                    name + " 缺少授权")
            continue
        expected = [(0x80,0x40)] if rf else []
        expected += [(6,0x21),(7,0x23),(15,0x27)]
        require(rs[620]["authorize_accepted"] == 1, name + " 授权")
        for i,(cw,status) in enumerate(expected):
            r=rs[620+i*10]
            require((r["tx_controlword"],r["node_status_hex"],r["target_rpm"])==(cw,status,0),
                    f"{name} 握手步骤 {i}")
        new = name != "no_new_command"
        require(rs[700]["command_accepted"] == (1 if new else -1), name + " 新目标")
        require(all(rs[t]["target_rpm"]==(-240 if new else 0) for t in range(700,801,10)), name)
    print("7 组主机链路记录通过：4 种中断、2 组缺少恢复条件、1 组无中断。")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
