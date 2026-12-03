#!/usr/bin/env bash
# 실습 7 과제 5 반복 측정: 이미 빌드된 두 모드를 다시 빌드하지 않고(--skip-build) N번 더 잰다.
# 매번 CPU 온도가 50℃ 아래로 내려간 뒤 시작하고, 리포트를 run 번호별 폴더에 보관한다.
#
#   nohup ~/repeat_compare_on_pi.sh 2 > ~/lab7_compare_repeat.log 2>&1 &
set -u
N=${1:-2}
for i in $(seq 1 "$N"); do
	waited=0
	while [ "$(vcgencmd measure_temp | sed 's/[^0-9.]//g' | awk '{print ($1>=50)}')" = 1 ] && [ $waited -lt 900 ]; do
		sleep 10; waited=$((waited + 10))
	done
	echo "[repeat $i] waited ${waited}s"
	~/run_compare_on_pi.sh --skip-build --out "$HOME/mep-cctv/bench/reports/repeat$i" | grep -E "^\| (onnx|native) |^start|^end"
done
echo "all done $(date)"
