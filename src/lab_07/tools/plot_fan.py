#!/usr/bin/env python3
"""실습 7 과제 4: fps_logger.py CSV로 5분간 프레임률·온도 그래프를 그린다.

노트북에서 실행한다. (pip install matplotlib)

    python plot_fan.py fan_off.csv fan_on.csv -o fan_compare.png
    python plot_fan.py fan_off.csv -o fan_off.png          # 한 쪽만 있어도 된다

범례 이름은 파일 이름(확장자 제외)을 쓴다. 위 그래프는 프레임률, 아래는 CPU 온도이고
가로축(경과 시간)이 같아서 "온도가 오른 시점에 프레임률이 떨어졌는가"를 한눈에 비교할 수 있다.
"""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt

COLORS = ["tab:red", "tab:blue", "tab:green", "tab:orange"]


def load(path):
    """CSV에서 경과 시간, fps, 온도, throttled 기록을 읽는다. 빈 값(null)은 건너뛴다."""
    t, fps, temp, throttled = [], [], [], []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["fps"] in ("", "None") or row["temp_c"] in ("", "None"):
                continue
            t.append(float(row["elapsed_s"]))
            fps.append(float(row["fps"]))
            temp.append(float(row["temp_c"]))
            if row.get("throttled"):
                throttled.append(row["throttled"])
    return t, fps, temp, throttled


def summary(name, fps, temp, throttled):
    """보고서 표에 옮겨 적을 값: 평균, 최솟값~최댓값, 시작·종료 온도, 처음/마지막 1분 평균."""
    mean = sum(fps) / len(fps)
    first = fps[:60]
    last = fps[-60:]
    return (f"{name}: 평균 {mean:.2f} fps, 범위 {min(fps):.2f}~{max(fps):.2f} fps, "
            f"처음 1분 {sum(first) / len(first):.2f} -> 마지막 1분 {sum(last) / len(last):.2f} fps, "
            f"온도 {temp[0]:.1f} -> {temp[-1]:.1f} C (최고 {max(temp):.1f}), "
            f"throttled {sorted(set(throttled))}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csvs", nargs="+", help="fps_logger.py가 만든 CSV (1~4개)")
    parser.add_argument("-o", "--out", default="fan_compare.png")
    parser.add_argument("--title", default="Pipeline FPS over 5 minutes (native mode)")
    args = parser.parse_args()

    fig, (ax_fps, ax_temp) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for path, color in zip(args.csvs, COLORS):
        name = Path(path).stem
        t, fps, temp, throttled = load(path)
        ax_fps.plot(t, fps, color=color, label=name)
        ax_temp.plot(t, temp, color=color, label=name)
        print(summary(name, fps, temp, throttled))

    ax_fps.set_ylabel("Pipeline FPS")
    ax_fps.set_title(args.title)
    ax_fps.set_ylim(bottom=0)
    ax_fps.grid(alpha=0.3)
    ax_fps.legend()
    ax_temp.axhline(80, color="gray", linestyle="--", linewidth=1)  # Pi 4 소프트 스로틀링 시작 온도
    ax_temp.text(2, 80.5, "80 C soft throttle", color="gray", fontsize=8)
    ax_temp.set_ylabel("CPU temp (C)")
    ax_temp.set_xlabel("Elapsed time (s)")
    ax_temp.grid(alpha=0.3)
    ax_temp.legend()
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(f"저장: {args.out}")


if __name__ == "__main__":
    main()
