#!/usr/bin/env python3
"""실습 7 과제 4: cctv_app의 /status를 1초마다 읽어서 프레임률과 온도를 CSV로 남긴다.

라즈베리파이에서 cctv_app을 실행해 둔 상태로, 같은 Pi의 다른 터미널에서 실행한다.
표준 라이브러리만 쓰므로 Pi에 따로 설치할 것이 없다.

    python3 fps_logger.py fan_on.csv               # 기본 300초(5분) 기록
    python3 fps_logger.py fan_off.csv --seconds 300
    python3 fps_logger.py x.csv --token 비밀값      # cctv_app을 --token으로 실행했을 때

[측정 조건 맞추기] (실습 자료 "성능 측정 방법")
  - 두 번의 측정은 같은 모드(native 또는 onnx), 같은 해상도로 한다.
  - 시작 온도를 비슷하게 맞춘다. 앞 측정 뒤 Pi가 식을 때까지 기다린다.
  - 기록이 끝나면 vcgencmd get_throttled 값도 함께 적어 둔다.
"""

import argparse
import csv
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request


def read_status(url):
    """/status JSON을 읽는다. 서버가 응답하지 않으면 None."""
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def read_throttled():
    """vcgencmd get_throttled 결과(예: 0x0). Pi가 아니면 빈 문자열."""
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2)
        return out.stdout.strip().split("=")[-1]
    except (OSError, subprocess.SubprocessError):
        return ""


def main():
    parser = argparse.ArgumentParser(description="cctv_app 프레임률/온도 기록")
    parser.add_argument("csv_path", help="저장할 CSV 파일 이름 (예: fan_on.csv)")
    parser.add_argument("--seconds", type=int, default=300, help="기록 시간(초), 기본 300")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--token", help="cctv_app의 --token 값")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}/status"
    if args.token:
        url += "?" + urllib.parse.urlencode({"token": args.token})

    first = read_status(url)
    if first is None:
        sys.exit(f"{url} 에 연결할 수 없습니다. cctv_app이 실행 중인지 확인하세요.")
    print(f"backend={first.get('backend')} video={first.get('video_source')} "
          f"start temp={first.get('temp_c')}C throttled={read_throttled()}")

    started = time.monotonic()
    with open(args.csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["elapsed_s", "fps", "temp_c", "cpu_percent", "rss_mb", "throttled"])
        # 1초 간격을 정확히 지키려고, 매번 "다음 목표 시각"까지만 잔다.
        for tick in range(args.seconds + 1):
            target = started + tick
            time.sleep(max(0.0, target - time.monotonic()))
            status = read_status(url)
            if status is None:
                print(f"\n{tick}s: 응답 없음 (건너뜀)")
                continue
            # throttled는 10초마다만 읽는다. (vcgencmd 호출도 CPU를 조금 쓴다)
            throttled = read_throttled() if tick % 10 == 0 else ""
            writer.writerow([tick, status.get("fps"), status.get("temp_c"),
                             status.get("cpu_percent"), status.get("rss_mb"), throttled])
            f.flush()
            print(f"\r{tick:3d}/{args.seconds}s  fps={status.get('fps')}  temp={status.get('temp_c')}C",
                  end="", flush=True)

    print(f"\n저장: {args.csv_path}  (끝 throttled={read_throttled()})")


if __name__ == "__main__":
    main()
