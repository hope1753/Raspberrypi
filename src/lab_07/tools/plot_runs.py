#!/usr/bin/env python3
"""실습 7 과제 3: onnx_run*.csv / native_run*.csv의 1초 단위 fps를 한 그래프에 그린다.

    python plot_runs.py results/ -o results/task3_runs.png

저전압이 '지금 발생 중'(throttled 하위 비트 1)으로 기록된 시점은 x 표시로 함께 그린다.
"""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("-o", "--out", default="task3_runs.png")
    args = p.parse_args()
    folder = Path(args.folder)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    styles = {"onnx": ("tab:blue", "-"), "native": ("tab:orange", "--")}
    marked = False
    for mode, (color, ls) in styles.items():
        for i, path in enumerate(sorted(folder.glob(f"{mode}_run*.csv")), 1):
            t, fps, ut, uf = [], [], [], []
            with open(path, newline="") as f:
                for row in csv.DictReader(f):
                    if row["fps"] in ("", "None"):
                        continue
                    t.append(float(row["elapsed_s"]))
                    fps.append(float(row["fps"]))
                    thr = row.get("throttled", "")
                    if thr and int(thr, 16) & 0x1:  # 지금 저전압
                        ut.append(t[-1])
                        uf.append(fps[-1])
            ax.plot(t, fps, color=color, linestyle=ls, alpha=0.4 + 0.2 * i, label=f"{mode} run{i}")
            if ut:
                ax.scatter(ut, uf, color="red", marker="x", zorder=5,
                           label=None if marked else "under-voltage now")
                marked = True
    ax.set_xlabel("Elapsed time (s)")
    ax.set_ylabel("Pipeline FPS")
    ax.set_title("Task 3: onnx vs native, 3 runs x 60 s each (Raspberry Pi 4)")
    ax.set_ylim(0, 8)
    ax.grid(alpha=0.3)
    ax.legend(ncol=3, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(f"저장: {args.out}")


if __name__ == "__main__":
    main()
