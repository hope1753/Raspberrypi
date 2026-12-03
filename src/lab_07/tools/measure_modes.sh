#!/usr/bin/env bash
# 실습 7 과제 3(+과제 4의 팬 없음 측정)을 Pi에서 자동으로 실행한다.
#
#   nohup ./measure_modes.sh > measure.log 2>&1 &
#
# - 두 모드를 번갈아(onnx, native, onnx, ...) RUNS번씩 SECONDS초 측정한다.
#   번갈아 재면 시간이 지나며 생기는 환경 변화(실내 온도 등)가 한쪽 모드에만 몰리지 않는다.
# - 매 측정 전에 CPU 온도가 START_TEMP 아래로 내려갈 때까지 기다린다. (조건 고정)
# - 앱을 켠 뒤 WARMUP초는 버린다. (카메라 자동 노출, fps 평균값이 자리 잡는 시간)
# - 결과는 ~/lab7_results/ 에 CSV로 남는다.
set -u

RUNS=${RUNS:-3}
SECONDS_PER_RUN=${SECONDS_PER_RUN:-60}
WARMUP=${WARMUP:-10}
START_TEMP=${START_TEMP:-50}
MAX_COOL_WAIT=${MAX_COOL_WAIT:-600}
FAN_OFF_RUN=${FAN_OFF_RUN:-1}   # 1이면 마지막에 native로 5분 '팬 없음' 측정
AUDIO="plughw:CARD=WEBCAM,DEV=0"
OUT=~/lab7_results
mkdir -p "$OUT"

temp() { vcgencmd measure_temp | sed 's/[^0-9.]//g'; }

cool_down() {
	local waited=0
	while [ "$(awk -v t="$(temp)" -v s="$START_TEMP" 'BEGIN{print (t>=s)}')" = 1 ] && [ $waited -lt $MAX_COOL_WAIT ]; do
		sleep 10; waited=$((waited + 10))
	done
	echo "  start temp $(temp)C (waited ${waited}s)"
}

run_one() { # mode csv seconds
	local mode=$1 csv=$2 secs=$3
	pkill -x cctv_app 2>/dev/null; sleep 2
	cool_down
	( cd ~/pi4-$mode && exec ./cctv_app --port 8080 --audio "$AUDIO" > "$OUT/${csv%.csv}.app.log" 2>&1 ) &
	local pid=$!
	sleep "$WARMUP"
	python3 ~/fps_logger.py "$OUT/$csv" --seconds "$secs" > "$OUT/${csv%.csv}.logger.log" 2>&1
	kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
	echo "  done $csv  end temp $(temp)C  throttled=$(vcgencmd get_throttled)"
}

echo "start $(date)  throttled=$(vcgencmd get_throttled)"
for i in $(seq 1 "$RUNS"); do
	for mode in onnx native; do
		echo "[$mode run $i]"
		run_one "$mode" "${mode}_run${i}.csv" "$SECONDS_PER_RUN"
	done
done
if [ "$FAN_OFF_RUN" = 1 ]; then
	echo "[native fan_off 300s]"
	run_one native fan_off.csv 300
fi
echo "all done $(date)"
