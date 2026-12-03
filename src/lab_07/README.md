# 실습 7 - 웹캠 기반 CCTV (mep-cctv)

강의 자료 16.pdf의 실습이다. 코드는 교수님 저장소 `github.com/RyanJeong/mep-cctv`를 그대로 쓰고,
이 폴더에는 저장소 복제본(`mep-cctv/`)과 과제용 보조 스크립트(`tools/`)를 둔다.

| 경로 | 내용 |
|---|---|
| `mep-cctv/` | 교수님 저장소 (LF 줄바꿈으로 받아 둠. Windows에서 다시 받으면 아래 "주의" 참고) |
| `mep-cctv/dist/x86-placeholder/` | 과제 1에서 만든 PC용(x86_64) 자리표시자 빌드 |
| `task1_build.log` | 과제 1 빌드·테스트 전체 로그 (177개 테스트 통과) |
| `tools/fps_logger.py` | 과제 4: Pi에서 `/status`를 1초마다 읽어 CSV로 저장 |
| `tools/plot_fan.py` | 과제 4: 팬 있음/없음 CSV 두 개로 그래프 그리기 (노트북) |

## 전체 흐름

```
노트북(호스트)                                   라즈베리파이 4
-----------------------------------------       ----------------------------
1) 모델 내보내기   yolov8n.pt -> yolov8n.onnx
2) TVM 컴파일     .onnx -> 연산 커널 .o + 가중치 (Pi4 튜닝 DB 적용)
3) Docker 크로스 빌드 -> dist/pi4-onnx, dist/pi4-native
4) scp로 폴더째 복사  ----------------------->  실행만 한다 (컴파일 없음)
                                                ./cctv_app --port 8080
```

- 라즈베리파이에는 Python, Docker, TVM을 설치하지 않는다. 폴더 안의 라이브러리를 `$ORIGIN` 런패스로 찾는다.
- 노트북 명령은 **Git Bash**에서 실행한다. 저장소의 `.sh` 스크립트가 bash용이다.

## 주의: Windows 줄바꿈

Windows Git은 기본으로 `.sh` 파일을 CRLF로 바꿔서 받는다. 그러면 Docker 안에서 `bash\r: not found` 같은 에러가 난다.
이 복제본은 이미 LF로 다시 받아 두었다. 새로 받을 때는 아래처럼 받는다.

```bash
git clone -c core.autocrlf=false https://github.com/RyanJeong/mep-cctv
```

## 과제 1. 빌드·테스트 통과와 자리표시자 확인 (완료)

PC에 CMake 4.0이 없어서 저장소의 Docker 빌드로 x86_64 자리표시자 버전을 만들었다. 테스트는 빌드 안에서 자동으로 돈다.

```bash
cd src/lab_07/mep-cctv
docker buildx build --file docker/Dockerfile.crossbuild --target artifact \
  --build-arg TARGET_ARCH=x86_64 --build-arg MODE=native --build-arg MODEL=placeholder \
  --output type=local,dest=dist/x86-placeholder .
```

결과:
- `100% tests passed out of 177`
- 실행 배너: `backend : native (simd=on)`, `video source : synthetic`, `audio source : silent`
- `/status`: `"detections":0` (모델이 없어서 검출 0개), `/stream`: HTTP 200, MJPEG 영상 전송

보고서에는 "자리표시자는 검출 결과를 항상 0개로 돌려주므로 파이프라인(캡처-전처리-그리기-인코딩-HTTP)만 확인되고,
객체 검출은 확인되지 않는다"는 점을 적는다.

## 과제 2. 두 모드 아티팩트 만들고 폴더 크기 비교

실제로 돌려서 성공한 절차다. (Git Bash, `src/lab_07` 폴더 기준)

```bash
# 1~3단계: Linux 컨테이너 안에서 모델 내보내기 + TVM 컴파일 (Windows용 TVM 0.26 휠이 없음)
./tools/convert_in_docker.sh

# 4단계: Pi용 크로스 빌드 (mep-cctv 폴더에서)
cd mep-cctv
docker buildx build --file docker/Dockerfile.crossbuild --target artifact \
  --build-arg TARGET_ARCH=aarch64 --build-arg MODE=onnx --output type=local,dest=dist/pi4-onnx .
cp models/onnx/yolov8n.onnx dist/pi4-onnx/
docker buildx build --file docker/Dockerfile.crossbuild --target artifact \
  --build-arg TARGET_ARCH=aarch64 --build-arg MODE=native --build-arg MODEL=real \
  --output type=local,dest=dist/pi4-native .
du -sh dist/pi4-*
```

원래 저장소 그대로는 빌드가 안 돼서 `docker/Dockerfile.crossbuild`를 고쳤다(`[LOCAL PATCH]` 주석).

| 문제 | 원인 | 수정 |
|---|---|---|
| onnx 빌드 실패 (wget 404) | GitHub의 ONNX Runtime 1.18.1 배포 파일이 사라짐 | 같은 버전의 Microsoft 공식 NuGet 패키지(해시 검증)에서 aarch64 라이브러리와 헤더를 꺼내 같은 구조의 tgz로 만듦 (`tools/make_ort_tarball.py` → `docker/ort-local/`) |
| CMake가 ONNX Runtime을 다시 받으려다 404 | Dockerfile이 `ONNXRUNTIME_ROOT`를 넘기지 않음 | `ONNXRUNTIME_ROOT`, `ONNXRUNTIME_LIB`, `ONNXRUNTIME_INCLUDE_DIR` 지정 |
| native 링크 실패 (`file in wrong format`) | TVM 런타임이 x86-64용으로 빌드됨 | TVM CMake에 aarch64 크로스 컴파일러 지정 |
| 모델 내보내기 실패 (`libGL.so.1`) | ultralytics가 쓰는 OpenCV의 의존성 | 컨테이너에 `libgl1` 설치 |

결과 (2026-12-01):

| 폴더 | 전체 크기 | 구성 |
|---|---|---|
| `dist/pi4-onnx` | **27M** | `libcctv.so` 0.14MB + ONNX Runtime 12.7MB + `yolov8n.onnx` 12.7MB + `cctv_app` 1.9MB |
| `dist/pi4-native` | **20M** | `libcctv.so` 19.4MB (TVM 런타임 + 커널 + 가중치가 모두 들어 있음) + `cctv_app` 1.2MB |

TVM 컴파일 출력: `applied tuned schedules: 87 parallel, 158 vectorized loops` (튜닝 DB 적용됨)

- `--input-shape 1,3,320,320`을 빠뜨리면 640×640으로 만들어져서 라이브러리와 맞지 않는다.
- 컴파일 출력의 `applied tuned schedules` 숫자가 0에 가까우면 튜닝 DB가 적용되지 않은 것이다.
- `du -sh` 결과는 **폴더 전체** 크기로 비교한다. native는 파일 수가 적지만 가중치가 `libcctv.so` 안에 들어가 있다.

## 과제 3. Pi에서 두 모드 차례로 실행해 표 채우기

```bash
# 노트북에서 (Pi 계정은 admin)
scp -r dist/pi4-onnx dist/pi4-native admin@<Pi IP>:~/
scp tools/fps_logger.py admin@<Pi IP>:~/

# Pi에서 (처음 한 번, 그 뒤 로그아웃했다 다시 로그인)
sudo usermod -aG video,audio "$USER"

cd ~/pi4-native && ./cctv_app --port 8080        # 터미널 1
python3 ~/fps_logger.py native_run1.csv --seconds 60   # 터미널 2
```

- 시작 배너에 `video source : v4l2:/dev/video0`이 보여야 한다. `synthetic`이면 카메라를 못 연 것이다(video 그룹 확인).
- 두 모드는 **동시에 실행하지 않는다**(같은 카메라와 포트).
- 표의 측정 범위는 "파이프라인"이다. 평균과 최솟값~최댓값, 시작·종료 온도를 적는다.
- 브라우저: `http://<Pi IP>:8080/`

## 과제 4. 팬 유무에 따른 5분간 프레임률 그래프

```bash
# Pi에서: 같은 모드로 팬을 켜고 5분, Pi를 식힌 뒤 팬을 끄고 5분
python3 ~/fps_logger.py fan_on.csv
python3 ~/fps_logger.py fan_off.csv

# 노트북에서: CSV를 가져와 그래프 그리기
scp admin@<Pi IP>:~/fan_*.csv .
python tools/plot_fan.py fan_on.csv fan_off.csv -o fan_compare.png
```

`plot_fan.py`가 보고서 표에 쓸 평균, 범위, 시작·종료 온도도 함께 출력한다.
두 측정의 **시작 온도를 비슷하게** 맞춰야 비교가 공정하다.

## 과제 5. bench/compare.py --real-model

`compare.py`는 실행하는 컴퓨터에서 CMake로 두 모드를 직접 빌드해서 측정한다. 과제 2를 끝낸 뒤 진행한다.
결과는 `bench/reports/comparison.md`에 저장되고, 이 파일을 보고서에 첨부한다.

## 문제 해결 (강의 자료 18쪽)

| 증상 | 확인 |
|---|---|
| `cannot execute binary file` | Pi에서 `uname -m`이 `aarch64`인지 |
| 공유 라이브러리를 못 찾음 | 아티팩트 폴더를 **통째로** 복사했는지 |
| `video source : synthetic` | `groups`에 video가 있는지, 다른 프로그램이 카메라를 쓰는지 |
| 시간이 지나며 fps 하락 | `vcgencmd measure_temp`, `vcgencmd get_throttled` (0x0이 정상) |
| native만 느림 | 컴파일 출력의 튜닝 스케줄 수 |
