"""主机 CANopen 失联恢复示波器。录像、单帧与窗口使用同一原生 2560×1440 缓冲。"""
from __future__ import annotations

import argparse
from bisect import bisect_right
import csv
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw
DEMO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DEMO))
from 仿真示波器 import W, H, txt, ln, rawframes

BG, PANEL, INK = "#0B181F", "#14252F", "#F1F4F4"
GRID, QUIET, LABEL = "#344A54", "#9DB2BD", "#CAD6DB"
AQUA, AMBER, RED, BLUE = "#64E8CF", "#FFD287", "#FF9696", "#A3B9FF"
FPS = 30
STATE = {"0040": "已禁用", "0021": "就绪", "0023": "已接通", "0027": "已使能", "0008": "故障"}
STAGE = {"locked": "闭锁", "reset": "复位", "ready": "等待就绪", "on": "等待接通",
         "enable_zero": "准备零给定使能", "await_command": "等待新指令", "running": "执行给定"}
CHAPTERS = (
    ("drop_rpdo", "速度给定中断", 0, 800),
    ("drop_tpdo", "状态反馈中断", 240, 690),
    ("no_permission", "两组恢复对照", 550, 800),
)
NOTES = {
    "drop_rpdo": [(0, "等待握手", "主从站在 10 ms 周期交换报文。", "波形只显示给定，不含转轴转速。"),
                  (60, "节点接受 +600", "速度给定经同步帧生效。", "其后每个周期都下发同一给定。"),
                  (300, "速度指令断开", "同步与状态反馈仍在往返。", "短时间内，节点仍保留旧给定。"),
                  (391, "节点看门狗置故障", "距上次应用给定 101 ms。", "故障码 0x8130，节点给定清零。"),
                  (400, "主站读到故障", "收到故障状态后进入闭锁。", "反馈仍通，不等于速度指令已送达。"),
                  (550, "通信恢复，给定仍为零", "三种报文恢复交换。", "主站不复位，也不重发原有速度。"),
                  (620, "收到重新授权", "复位 → 就绪 → 接通 → 使能。", "每一步都要等到预期状态。"),
                  (650, "以零给定使能", "此时节点已进入使能状态。", "没有新速度，就继续给零。"),
                  (700, "收到新给定 −240", "新速度由独立接口提交。", "同步帧到达后节点才采用它。")],
    "drop_tpdo": [(0, "节点已接受 +600", "本段从 240 ms 开始回放。", "此时速度给定和同步均能送达。"),
                  (300, "状态反馈断开", "速度给定和同步仍能送达。", "主站等待下一条状态反馈。"),
                  (330, "主站主动禁用", "反馈已经过 40 ms 未更新。", "零控制字送达，节点未报码。"),
                  (550, "反馈回来，节点仍禁用", "链路恢复不会改变闭锁状态。", "旧给定未被重新发出。"),
                  (620, "收到重新授权", "节点本来就没报码，直接握手。", "仍需等到节点确认每个状态。"),
                  (640, "以零给定使能", "比需要复位的工况早一个周期。", "从这里到新命令之间仍给零。")],
    "no_permission": [(0, "两组对照都已恢复通信", "两组均只切断过速度给定。", "恢复通信以后，给定仍是零。"),
                      (620, "只给其中一组重新授权", "上图没有授权，继续保持原故障。", "下图已授权，开始零给定握手。"),
                      (650, "已使能，还需要新给定", "下图已使能，但旧给定不会回来。", "上图等待有效重新授权。"),
                      (700, "缺任一条件，给定都不变", "上图的新 −240 指令被拒绝。", "下图没有新指令，在零给定等待。")],
}


def write(d, x, y, value, size=30, color=INK, *, right=False, bold=False, mono=False):
    txt(d, (x, y), value, size, color, bold, mono, anchor="rt" if right else "lt")


def box(d, xy, fill=PANEL, rim=None):
    d.rounded_rectangle(xy, 20, fill=fill, outline=rim, width=2)


def rows_from(path):
    grouped = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            name = row.pop("case")
            for key in ("ms", "target_rpm", "authorize_accepted", "command_accepted",
                        "tx_controlword", "rpdo_received", "sync_received", "tpdo_received"):
                row[key] = int(row[key])
            grouped.setdefault(name, []).append(row)
    for key in ("drop_rpdo", "drop_tpdo", "no_permission", "no_new_command"):
        seq = grouped[key]
        if seq[0]["ms"] != 0 or seq[-1]["ms"] != 800 or not all(
            a["ms"] < b["ms"] for a, b in zip(seq, seq[1:])
        ):
            raise ValueError(f"记录不完整: {key}")
    return grouped


class Viewer:
    left, right = 238, 1646
    baseline = 627
    chart_height = 292

    def __init__(self, grouped):
        self.groups = grouped
        self.times = {k: [r["ms"] for r in v] for k, v in grouped.items()}
        self.bg = [self.prepare(i) for i in range(3)]

    def at_row(self, key, ms):
        return self.groups[key][max(0, bisect_right(self.times[key], ms) - 1)]

    def xp(self, ms, start, end):
        return self.left + (self.right - self.left) * (ms - start) / (end - start)

    def yp(self, rpm):
        return self.baseline - rpm / 800 * self.chart_height

    def prepare(self, chapter):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        key, title, start, end = CHAPTERS[chapter]
        d.rectangle((64, 55, 69, 173), fill=AQUA)
        write(d, 92, 51, "无刷伺服  /  第 5 版原生仿真", 28, AQUA)
        write(d, 92, 96, title, 63, bold=True)
        write(d, 2495, 59, f"0{chapter + 1} / 03", 41, AQUA, right=True, mono=True)
        write(d, 2495, 121, "20 倍慢放 · 节点与总线记录", 29, LABEL, right=True)
        box(d, (65, 221, 1700, 1179))
        box(d, (1723, 221, 2495, 1179))
        write(d, 1770, 262, "当前事件", 30, QUIET)
        ln(d, [(1770, 624), (2444, 624)], GRID, 2)
        write(d, 1770, 665, "节点状态" if chapter < 2 else "未授权的节点", 28, QUIET)
        write(d, 1770, 801, "主站状态" if chapter < 2 else "已授权的主站", 28, QUIET)
        write(d, 1770, 935, "节点故障码" if chapter < 2 else "两组恢复条件", 28, QUIET)
        if chapter < 2:
            write(d, 106, 264, "节点给定", 41, bold=True)
            write(d, 1648, 274, "单位：r/min", 26, LABEL, right=True)
            for v in (-240, 0, 300, 600):
                y = self.yp(v)
                ln(d, [(self.left, y), (self.right, y)], "#607C87" if v == 0 else GRID, 2)
                txt(d, (216, y), f"{v:+d}" if v else "0", 28, LABEL, False, True, anchor="rm")
            for t in ([0, 100, 200, 300, 400, 500, 600, 700, 800] if not chapter
                      else [250, 300, 350, 400, 450, 500, 550, 600, 650]):
                x = self.xp(t, start, end)
                ln(d, [(x, 363), (x, 740)], GRID, 2)
                txt(d, (x, 754), f"{t:g}", 23, QUIET, False, True, anchor="mt")
            for i, (color, label) in enumerate(((AMBER, "速度给定"), (BLUE, "同步触发"), (AQUA, "状态反馈"))):
                y = 875 + i * 88
                write(d, 105, y - 36, label, 29, color)
                write(d, 105, y, ["RPDO", "SYNC", "TPDO"][i], 21, QUIET, mono=True)
                ln(d, [(self.left + 16, y), (self.right, y)], GRID, 3)
            write(d, 1646, 807, "实心：收到帧     空心：中断", 24, QUIET, right=True)
        else:
            write(d, 106, 264, "恢复链路后的两组对照", 42, bold=True)
            for i, (label, caption) in enumerate((
                ("无重新授权", "700 ms 提交新指令"), ("授权，但不给新速度", "620 ms 调用重新授权"),
            )):
                y = 345 + i*330
                box(d, (107, y, 1657, y+293), "#10202A", GRID)
                write(d, 143, y+32, label, 37, bold=True)
                write(d, 143, y+91, caption, 27, LABEL)
                ln(d, [(self.left, y+195), (self.right, y+195)], GRID, 2)
                for t in (550, 600, 650, 700, 750, 800):
                    x = self.xp(t, start, end)
                    ln(d, [(x, y+183), (x, y+210)], GRID, 2)
                    txt(d, (x, y+223), f"{t}", 23, QUIET, False, True, anchor="mt")
            write(d, 107, 1060, "两条线都为零；状态不同。", 31, LABEL)
        ln(d, [(65, 1225), (2495, 1225)], GRID, 2)
        write(d, 66, 1289, "试验时刻", 26, QUIET)
        write(d, 586, 1289, "节点给定", 26, QUIET)
        write(d, 1216, 1289, "数据来源", 26, QUIET)
        write(d, 1216, 1336, "虚拟 CAN 总线记录 · 无实测轴速", 34, LABEL)
        return im

    def at(self, chapter, t):
        key, _, start, end = CHAPTERS[chapter]
        t = max(start, min(t, end))
        im = self.bg[chapter].copy()
        d = ImageDraw.Draw(im)
        r = self.at_row(key, t)
        x = self.xp(t, start, end)
        if chapter < 2:
            rs = [p for p in self.groups[key] if start < p["ms"] <= t]
            p = self.at_row(key, start)
            pts = [(self.left, self.yp(p["target_rpm"]))]
            for s in rs:
                sx, sy = self.xp(s["ms"], start, end), self.yp(s["target_rpm"])
                pts.extend(((sx, pts[-1][1]), (sx, sy)))
            pts.append((x, pts[-1][1]))
            ln(d, pts, AMBER, 6)
            ln(d, [(x, 349), (x, 1101)], INK, 2)
            y = self.yp(r["target_rpm"])
            d.ellipse((x-8, y-8, x+8, y+8), fill=AMBER)
            for i, (col, flag) in enumerate(((AMBER, "rpdo_received"),
                                             (BLUE, "sync_received"), (AQUA, "tpdo_received"))):
                y = 875 + i*88
                for q in self.groups[key]:
                    qtime = q["ms"]
                    if not (start <= qtime <= t and qtime % 10 == 0):
                        continue
                    qx = self.xp(qtime, start, end)
                    bounds = qx-4, y-14, qx+4, y+14
                    if q[flag]:
                        d.rounded_rectangle(bounds, 3, fill=col)
                    else:
                        d.rounded_rectangle(bounds, 3, outline=RED, width=2)
        else:
            for i,k in enumerate(("no_permission", "no_new_command")):
                c = self.at_row(k, t)
                y = 345 + i*330
                color = RED if c["node_fault_hex"] != "0000" else AQUA
                line_color = BLUE if i else RED
                height = lambda rpm: y+194-max(-1,min(1,rpm/800))*54
                seq = [(self.left, height(self.at_row(k, start)["target_rpm"]))]
                for q in self.groups[k]:
                    if start < q["ms"] <= t:
                        qx = self.xp(q["ms"], start, end)
                        seq.extend(((qx, seq[-1][1]), (qx, height(q["target_rpm"]))))
                seq.append((x, seq[-1][1]))
                ln(d, seq, line_color, 6)
                ln(d, [(x, y+149), (x, y+211)], INK, 2)
                d.ellipse((x-8, seq[-1][1]-8, x+8, seq[-1][1]+8), fill=line_color)
                write(d, 1609, y+31, STATE[c["node_status_hex"]], 38, color, right=True, bold=True)
                note = ["保持闭锁", "尚未收到新速度给定"][i] if t < 700 else [
                    "新给定被拒绝", "未提交新给定，节点给零"
                ][i]
                write(d, 1609, y+87, note, 27, LABEL, right=True)
        events = NOTES[key]
        evt = events[bisect_right([e[0] for e in events], t)-1]
        write(d, 1770, 320, evt[1], 44, AQUA if evt[0] >= 550 else AMBER, bold=True)
        write(d, 1770, 443, evt[2], 29, LABEL)
        write(d, 1770, 501, evt[3], 29, LABEL)
        write(d, 1770, 704, STATE[r["node_status_hex"]], 44, RED if r["node_fault_hex"] != "0000" else INK, bold=True)
        write(d, 2444, 721, "0x" + r["node_status_hex"].upper(), 29, LABEL, mono=True, right=True)
        if chapter < 2:
            write(d, 1770, 840, STAGE[r["master_stage"]], 44, bold=True)
            write(d, 1770, 980, "0x" + r["node_fault_hex"].upper(), 43,
                  RED if r["node_fault_hex"] != "0000" else QUIET, mono=True)
        else:
            q = self.at_row("no_new_command", t)
            write(d, 1770, 840, STAGE[q["master_stage"]], 44, bold=True)
            write(d, 1770, 980, "重新授权 → 提交新指令", 39, LABEL, bold=True)
        write(d, 66, 1331, f"{t:05.1f} ms", 42, INK, mono=True, bold=True)
        write(d, 586, 1331, f"{r['target_rpm']:+d} r/min" if r["target_rpm"] else "0 r/min", 42, AMBER, mono=True, bold=True)
        return im


def times():
    # 从仿真时间推进，关键状态停留；注释时间仍取逐次记录。
    pauses = ({300: 18, 391: 39, 400: 18, 550: 18, 620: 24, 650: 24, 700: 24},
              {330: 36, 550: 18, 640: 18}, {700: 30})
    for i, (_, _, start, end) in enumerate(CHAPTERS):
        for _ in range(24):
            yield i, start
        n = round((end - start) * 20 / 1000 * FPS)
        marks = iter(pauses[i].items())
        mark = next(marks, None)
        for f in range(n):
            ms = start + (end-start)*f/n
            while mark is not None and ms >= mark[0]:
                for _ in range(mark[1]):
                    yield i, mark[0]
                mark = next(marks, None)
            yield i, ms
        for _ in range(24):
            yield i, end


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", type=Path, help="不填则重新运行 make recovery-test")
    p.add_argument("--out", type=Path)
    p.add_argument("--image", type=Path)
    p.add_argument("--chapter", choices=(1, 2, 3), type=int, default=1)
    p.add_argument("--at", type=float, default=391)
    p.add_argument("--window", action="store_true")
    a = p.parse_args()
    if not (a.out or a.image or a.window):
        p.error("请指定 --out、--image 或 --window")
    root = DEMO.parent
    if a.csv is None:
        subprocess.run(["make", "recovery-test"], cwd=root, check=True)
        a.csv = root / "build/失联恢复/逐次记录.csv"
    v = Viewer(rows_from(a.csv))
    if a.image:
        v.at(a.chapter-1, a.at).save(a.image)
    if a.out:
        proc = rawframes(a.out, fps=FPS)
        try:
            for chapter, t in times():
                proc.stdin.write(v.at(chapter, t).tobytes())
        finally:
            proc.stdin.close()
            code = proc.wait()
        if code:
            raise RuntimeError("FFmpeg 编码失败")
    if a.window:
        import tkinter as tk
        from PIL import ImageTk
        g = tk.Tk()
        g.title("失联恢复示波器")
        label = tk.Label(g)
        label.pack()
        i = a.chapter-1
        def show(t):
            im = v.at(i, float(t))
            im.thumbnail((min(W, g.winfo_screenwidth()-48), min(H, g.winfo_screenheight()-154)))
            label.image = ImageTk.PhotoImage(im)
            label.configure(image=label.image)
        scale = tk.Scale(g, from_=CHAPTERS[i][2], to=CHAPTERS[i][3], orient="horizontal",
                         command=show, length=960, label="试验时间 / ms")
        scale.pack(fill="x")
        scale.set(a.at)
        show(scale.get())
        g.mainloop()


if __name__ == "__main__":
    main()
