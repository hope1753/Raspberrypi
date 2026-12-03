#!/usr/bin/env python3
"""실습 7 과제 3: onnx_run*.csv, native_run*.csv로 "성능 측정 방법" 표를 만든다.

    python summarize_runs.py results/

측정 범위는 "파이프라인"이다. (/status의 fps = 캡처-디코딩-축소-추론-그리기-인코딩 전체)
- 평균 fps: 모든 측정의 1초 표본 평균
- 관측 범위: 각 측정 평균의 최솟값~최댓값 (측정 사이의 흔들림)
- 시작·종료 온도: 각 측정의 첫 표본~마지막 표본 온도 범위
"""

import csv
import sys
from pathlib import Path


def load(path):
    rows = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["fps"] in ("", "None"):
                continue
            rows.append((float(row["fps"]), float(row["temp_c"]), float(row["cpu_percent"]),
                         float(row["rss_mb"]), row.get("throttled", "")))
    return rows


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    print("| 모드 | 측정 범위 | 평균 fps | 관측 범위 (측정별 평균) | 시작·종료 온도 | CPU | RSS |")
    print("|---|---|---|---|---|---|---|")
    for mode in ("onnx", "native"):
        runs = sorted(folder.glob(f"{mode}_run*.csv"))
        if not runs:
            continue
        means, starts, ends, all_fps, cpus, rss = [], [], [], [], [], []
        for path in runs:
            rows = load(path)
            fps = [r[0] for r in rows]
            means.append(sum(fps) / len(fps))
            starts.append(rows[0][1])
            ends.append(rows[-1][1])
            all_fps += fps
            cpus += [r[2] for r in rows]
            rss += [r[3] for r in rows]
            flags = sorted({r[4] for r in rows if r[4]})
            print(f"<!-- {path.name}: mean {means[-1]:.2f} fps, min {min(fps):.2f}, max {max(fps):.2f}, "
                  f"temp {rows[0][1]:.1f}->{rows[-1][1]:.1f}, throttled {flags} -->")
        print(f"| {mode} | 파이프라인 | {sum(all_fps) / len(all_fps):.2f} | "
              f"{min(means):.2f} ~ {max(means):.2f} ({len(runs)}회) | "
              f"{min(starts):.1f}~{max(starts):.1f} ℃ → {min(ends):.1f}~{max(ends):.1f} ℃ | "
              f"{sum(cpus) / len(cpus):.0f}% | {sum(rss) / len(rss):.0f} MB |")


if __name__ == "__main__":
    main()
