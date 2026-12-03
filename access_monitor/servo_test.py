"""서보모터만 따로 시험하고, 카메라가 정면을 보는 각도를 맞추는 스크립트.

    python servo_test.py adjust     # 키보드로 각도를 조금씩 바꿔 '정면' 각도를 찾고 저장한다
    python servo_test.py            # 저장된 정면 -> 좌우 -> 상하 -> 정면 순서로 천천히 움직인다

[adjust 모드 명령] 명령을 입력하고 Enter를 누른다.
    a / d      팬(좌우)  -2도 / +2도        A / D  -10도 / +10도
    s / w      틸트(상하) -2도 / +2도        S / W  -10도 / +10도
    p 75       팬을 75도로 바로 이동         t 40   틸트를 40도로 바로 이동
    save       지금 각도를 config.py의 PAN_HOME, TILT_HOME에 저장하고 끝내기
    q          저장하지 않고 끝내기
w/s 중 어느 쪽이 고개를 드는지는 서보 방향에 따라 다르다. 눌러 보면서 확인한다.

혼을 다시 끼우지 않고 코드로만 맞추는 방법이라 서보와 브라켓에 무리가 없다.
"""

import re
import sys
import time
from pathlib import Path

import config
import hardware

CONFIG_PATH = Path(__file__).resolve().parent / "config.py"


def clamp(value):
    return max(0.0, min(180.0, value))


def sweep(servos, axis, start, end, fixed, step=5.0, delay=0.08):
    """한 축을 step도씩 천천히 움직인다. 한 번에 크게 움직이면 브라켓이 흔들린다."""
    direction = 1 if end >= start else -1
    angle = start
    while (angle - end) * direction <= 0:
        if axis == "pan":
            servos.set_angles(angle, fixed)
        else:
            servos.set_angles(fixed, angle)
        time.sleep(delay)
        angle += step * direction


def save_home(pan, tilt):
    """config.py의 PAN_HOME, TILT_HOME 줄만 바꾼다. 나머지 내용은 그대로 둔다."""
    text = CONFIG_PATH.read_text(encoding="utf-8")
    text, n1 = re.subn(r"^PAN_HOME = .*$", f"PAN_HOME = {pan:.1f}", text, flags=re.M)
    text, n2 = re.subn(r"^TILT_HOME = .*$", f"TILT_HOME = {tilt:.1f}", text, flags=re.M)
    if n1 != 1 or n2 != 1:
        raise RuntimeError("config.py에서 PAN_HOME / TILT_HOME 줄을 찾지 못했습니다")
    CONFIG_PATH.write_text(text, encoding="utf-8")


def adjust(servos):
    pan, tilt = config.PAN_HOME, config.TILT_HOME
    steps = {"a": ("pan", -2), "d": ("pan", 2), "A": ("pan", -10), "D": ("pan", 10),
             "s": ("tilt", -2), "w": ("tilt", 2), "S": ("tilt", -10), "W": ("tilt", 10)}
    print(__doc__.split("[adjust 모드 명령]")[1].split("혼을 다시")[0])
    while True:
        servos.set_angles(pan, tilt)
        try:
            cmd = input(f"[pan={pan:5.1f}  tilt={tilt:5.1f}] > ").strip()
        except EOFError:
            cmd = "q"
        if cmd in steps:
            axis, delta = steps[cmd]
            if axis == "pan":
                pan = clamp(pan + delta)
            else:
                tilt = clamp(tilt + delta)
        elif re.fullmatch(r"[pt]\s+\d+(\.\d+)?", cmd):
            value = clamp(float(cmd.split()[1]))
            if cmd[0] == "p":
                pan = value
            else:
                tilt = value
        elif cmd == "save":
            save_home(pan, tilt)
            print(f"저장했습니다: PAN_HOME = {pan:.1f}, TILT_HOME = {tilt:.1f}")
            if min(tilt, 180 - tilt) < 30 or min(pan, 180 - pan) < 30:
                print("참고: 정면 각도가 0도나 180도에 가까워서 한쪽 방향으로는 많이 돌 수 없습니다.")
            return
        elif cmd == "q":
            print("저장하지 않고 끝냅니다.")
            return
        else:
            print("명령: a d A D (팬), s w S W (틸트), p 각도, t 각도, save, q")


def full_test(servos):
    pan0, tilt0 = config.PAN_HOME, config.TILT_HOME
    print(f"  정면  pan={pan0}  tilt={tilt0}")
    servos.set_angles(pan0, tilt0)
    time.sleep(2.0)
    # 실제 추적 범위(config의 LIMITS)보다 좁게, 정면 기준 ±30도 / ±20도만 시험한다.
    p_lo, p_hi = max(config.PAN_LIMITS[0], pan0 - 30), min(config.PAN_LIMITS[1], pan0 + 30)
    t_lo, t_hi = max(config.TILT_LIMITS[0], tilt0 - 20), min(config.TILT_LIMITS[1], tilt0 + 20)
    print(f"팬(좌우) 시험 {p_lo:.0f}~{p_hi:.0f}도")
    sweep(servos, "pan", pan0, p_lo, tilt0)
    sweep(servos, "pan", p_lo, p_hi, tilt0)
    sweep(servos, "pan", p_hi, pan0, tilt0)
    time.sleep(0.5)
    print(f"틸트(상하) 시험 {t_lo:.0f}~{t_hi:.0f}도")
    sweep(servos, "tilt", tilt0, t_lo, pan0)
    sweep(servos, "tilt", t_lo, t_hi, pan0)
    sweep(servos, "tilt", t_hi, tilt0, pan0)
    servos.set_angles(pan0, tilt0)
    time.sleep(1.0)
    print("끝. 정면으로 돌아왔습니다.")


def main():
    servos = hardware.create_servos()
    print("서보 제어 방식:", type(servos).__name__)
    if isinstance(servos, hardware.NullServos):
        print("서보를 열 수 없습니다. 위 경고 메시지를 확인하세요.")
        return 1
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "adjust":
            adjust(servos)
        else:
            full_test(servos)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        servos.close()   # 신호를 끊고 PWM을 끈다.


if __name__ == "__main__":
    sys.exit(main())
