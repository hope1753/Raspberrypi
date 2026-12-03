#!/usr/bin/env bash
# 실습 7 과제 2의 1~3단계(모델 내보내기, TVM 컴파일)를 Linux 컨테이너 안에서 실행한다.
# Windows에는 TVM 0.26 휠이 없어서 python:3.11 Linux 컨테이너를 쓴다.
#
# 사용 (Git Bash, src/lab_07 폴더에서):
#   ./tools/convert_in_docker.sh
#
# 변환 환경(PyTorch, TVM 등 수 GB)은 Docker 볼륨 mep-convert-venv에 저장되어
# 두 번째 실행부터는 다시 받지 않는다. 지우려면: docker volume rm mep-convert-venv
set -euo pipefail

# Docker Desktop에는 Windows 경로(C:/...)를 넘긴다. Git Bash가 아니면 일반 경로를 쓴다.
repo_dir="$(cd "$(dirname "$0")/../mep-cctv" && pwd)"
repo="$( (cd "${repo_dir}" && pwd -W) 2>/dev/null || echo "${repo_dir}")"

MSYS_NO_PATHCONV=1 docker run --rm \
  -v "${repo}:/work" -v mep-convert-venv:/venv -w /work \
  python:3.11-bookworm bash -euo pipefail -c '
    # ultralytics가 불러오는 OpenCV는 libGL이 필요하다. (슬림하지 않은 이미지에도 없다)
    apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0 >/dev/null
    if [ ! -x /venv/bin/python ]; then python -m venv /venv; fi
    # PyTorch는 CPU 버전만 받는다. (기본 버전은 GPU 라이브러리까지 수 GB를 더 받는다)
    /venv/bin/pip install -q --extra-index-url https://download.pytorch.org/whl/cpu \
      -r models/convert/requirements.txt
    # 1) YOLOv8n 가중치를 320x320 입력의 ONNX로 내보낸다.
    ./models/download.sh --venv /venv
    # 2) Pi 4 튜닝 DB를 적용해 aarch64용 연산 커널(.o)과 가중치를 만든다.
    /venv/bin/python models/convert/tvm_compile.py \
      --onnx models/onnx/yolov8n.onnx \
      --input-name images --input-shape 1,3,320,320 \
      --out yolov8n_tuned --target arm64 \
      --emit-embed src/backend_native/generated \
      --tune-db models/tuning/rpi4
    ls -la models/onnx src/backend_native/generated
  '
