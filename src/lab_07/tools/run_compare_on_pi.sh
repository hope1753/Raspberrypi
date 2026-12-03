#!/usr/bin/env bash
# 실습 7 과제 5: Pi에서 bench/compare.py --real-model 실행.
#
#   nohup ~/run_compare_on_pi.sh [추가 compare.py 옵션] > ~/lab7_compare.log 2>&1 &
#
# - CMake 4.x는 ~/lab7_venv(pip 설치)에 있다. Pi OS의 기본 CMake는 4.0보다 낮다.
# - ~/lab7_deps/cmake 래퍼가 ONNX Runtime / TVM 런타임 경로를 덧붙여 진짜 cmake에 넘긴다.
# - onnx 모드 벤치마크는 CCTV_YOLO_MODEL 환경 변수로 모델 파일을 찾는다.
set -euo pipefail
export REAL_CMAKE="$HOME/lab7_venv/bin/cmake"
export PATH="$HOME/lab7_deps:$HOME/lab7_venv/bin:$PATH"
export CCTV_YOLO_MODEL="$HOME/mep-cctv/models/onnx/yolov8n.onnx"
cd ~/mep-cctv
echo "start $(date)  temp=$(vcgencmd measure_temp)  $(vcgencmd get_throttled)"
python bench/compare.py --real-model "$@"
echo "end $(date)  temp=$(vcgencmd measure_temp)  $(vcgencmd get_throttled)"
