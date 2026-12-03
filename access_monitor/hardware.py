"""PIR 센서, 버저, OLED, 서보모터를 다루는 모듈.

실제 장치용 클래스와, 장치 없이 시험할 때 쓰는 가짜(Sim/Null) 클래스가 함께 있다.
두 쪽의 함수 이름이 같아서 monitor.py는 어느 쪽을 받든 똑같이 동작한다.

라이브러리는 함수 안에서 import한다. 그래야 gpiozero나 pigpio가 없는 PC에서도
--sim 모드로 프로그램을 실행할 수 있다.
"""

import logging
import threading
import time
from pathlib import Path

import config

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PIR 모션 센서
# ---------------------------------------------------------------------------
class PirSensor:
    """HC-SR501 PIR 센서. 움직임이 감지되는 순간 인터럽트처럼 알려 준다."""

    def __init__(self, pin=config.PIR_PIN):
        from gpiozero import MotionSensor

        self._triggered = threading.Event()
        self._sensor = MotionSensor(pin)
        # 신호가 LOW에서 HIGH로 바뀌는 순간 gpiozero가 이 함수를 자동으로 불러 준다.
        # 메인 프로그램은 잠들어 있다가 Event가 켜지면 깨어나므로 CPU를 거의 쓰지 않는다.
        self._sensor.when_motion = self._triggered.set

    def wait_for_trigger(self, timeout):
        """감지가 있으면 True, timeout 초 안에 없으면 False.

        PIR 출력이 이미 HIGH인 채로 기다리기 시작하면 LOW→HIGH로 바뀌는 순간이 다시 오지 않는다.
        (반복 트리거 모드에서 사람이 계속 움직이거나, 이벤트가 끝났는데 출력 유지 시간이 남은 경우)
        그래서 지금 HIGH인지도 함께 확인한다.
        """
        fired = self._triggered.wait(timeout)
        self._triggered.clear()
        return fired or self._sensor.motion_detected

    def clear(self):
        """지금까지 쌓인 감지를 지운다. (안정화 시간의 오감지를 버릴 때 사용)"""
        self._triggered.clear()

    def close(self):
        self._sensor.close()


class SimPir:
    """가짜 PIR. Enter 키를 누르거나, 정해진 간격마다 감지된 것으로 처리한다."""

    def __init__(self, every_seconds=None):
        self._triggered = threading.Event()
        target = self._auto_loop if every_seconds else self._keyboard_loop
        self._every = every_seconds
        threading.Thread(target=target, daemon=True).start()

    def _keyboard_loop(self):
        print("[SIM] Enter 키를 누르면 PIR이 감지한 것으로 처리합니다.")
        try:
            while True:
                input()
                self._triggered.set()
        except EOFError:
            pass

    def _auto_loop(self):
        while True:
            time.sleep(self._every)
            self._triggered.set()

    def wait_for_trigger(self, timeout):
        fired = self._triggered.wait(timeout)
        self._triggered.clear()
        return fired

    def clear(self):
        self._triggered.clear()

    def close(self):
        pass


# ---------------------------------------------------------------------------
# 버저
# ---------------------------------------------------------------------------
class ActiveBuzzer:
    """능동 버저. 전기만 주면 소리가 나는 종류다. (수동 버저는 소리가 다르게 난다)"""

    def __init__(self, pin=config.BUZZER_PIN):
        from gpiozero import Buzzer

        self._buzzer = Buzzer(pin, active_high=config.BUZZER_ACTIVE_HIGH)

    def alert(self):
        # background=True: 삑삑 소리가 나는 동안에도 프로그램은 멈추지 않고 계속 돈다.
        self._buzzer.beep(on_time=0.2, off_time=0.2, n=3, background=True)

    def close(self):
        self._buzzer.off()
        self._buzzer.close()


class NullBuzzer:
    def alert(self):
        log.info("[SIM] 삐삐삐 (버저)")

    def close(self):
        pass


# ---------------------------------------------------------------------------
# OLED 디스플레이
# ---------------------------------------------------------------------------
class OledDisplay:
    """SSD1306 OLED (I2C)에 상태와 오늘의 감지 횟수를 표시한다. 주소는 config에서 바꾼다."""

    def __init__(self):
        from luma.core.interface.serial import i2c
        from luma.oled.device import ssd1306

        self._device = ssd1306(i2c(port=1, address=config.OLED_I2C_ADDRESS))

    def show(self, status, today_count):
        from luma.core.render import canvas

        # canvas 안에서 그린 내용이 블록이 끝날 때 화면에 한 번에 나타난다.
        # 기본 글꼴에는 한글이 없어서 영어로 표시한다.
        with canvas(self._device) as draw:
            draw.text((0, 0), "Access Monitor", fill="white")
            draw.text((0, 20), f"Status: {status}", fill="white")
            draw.text((0, 40), f"Today : {today_count}", fill="white")

    def close(self):
        self._device.cleanup()


class I2cCharLcd:
    """PCF8574 변환 보드가 달린 HD44780 문자 LCD를 smbus2로 직접 제어한다.

    따로 설치할 라이브러리 없이(smbus2는 Pi OS에 기본으로 있다) 가상 환경 안팎 어디서든 동작한다.
    PCF8574의 8비트 출력이 LCD 핀에 이렇게 연결되어 있다.
        P0=RS(0:명령, 1:글자)  P1=RW  P2=E(펄스로 값 전달)  P3=백라이트  P4~P7=데이터 4비트
    한 바이트를 상위 4비트, 하위 4비트로 나눠 두 번 보낸다. (4비트 모드)
    """

    _RS, _ENABLE, _BACKLIGHT = 0x01, 0x04, 0x08
    _ROW_OFFSETS = (0x00, 0x40, 0x14, 0x54)

    def __init__(self, address, bus=1):
        from smbus2 import SMBus

        self._bus = SMBus(bus)
        self._address = address
        try:
            self._bus.write_byte(address, self._BACKLIGHT)  # 장치가 없으면 여기서 OSError
        except OSError:
            self._bus.close()
            raise
        time.sleep(0.05)
        # 전원 직후 LCD 상태를 모르므로 8비트 모드 명령을 세 번 보낸 뒤 4비트 모드로 바꾼다. (데이터시트 절차)
        for _ in range(3):
            self._pulse(0x30)
            time.sleep(0.005)
        self._pulse(0x20)
        self._command(0x28)   # 4비트, 2줄, 5x8 글꼴
        self._command(0x0C)   # 화면 켜기, 커서 끄기
        self._command(0x06)   # 글자를 쓰면 커서가 오른쪽으로
        self.clear()

    def _pulse(self, data):
        """E 핀을 HIGH->LOW로 바꿔 4비트를 LCD에 전달한다."""
        self._bus.write_byte(self._address, data | self._BACKLIGHT | self._ENABLE)
        time.sleep(0.0005)
        self._bus.write_byte(self._address, data | self._BACKLIGHT)
        time.sleep(0.0001)

    def _send(self, value, mode):
        self._pulse(mode | (value & 0xF0))
        self._pulse(mode | ((value << 4) & 0xF0))

    def _command(self, value):
        self._send(value, 0)

    def clear(self):
        self._command(0x01)
        time.sleep(0.002)  # 화면 지우기는 다른 명령보다 오래 걸린다.

    def write_line(self, row, text):
        self._command(0x80 | self._ROW_OFFSETS[row])  # 커서를 그 줄 맨 앞으로
        for ch in text:
            self._send(ord(ch) if 32 <= ord(ch) < 127 else ord("?"), self._RS)

    def close(self):
        try:
            self.clear()
            self._bus.write_byte(self._address, 0)  # 백라이트 끄기
        finally:
            self._bus.close()


class LcdDisplay:
    """I2C 문자 LCD(16x2)에 상태와 오늘의 감지 횟수를 표시한다.

        Status: ALERT
        Today : 3

    LCD는 글자를 다시 쓸 때 깜빡이므로, 내용이 바뀐 줄만 다시 쓴다.
    """

    def __init__(self, addresses=None):
        last_error = None
        for address in addresses or config.LCD_I2C_ADDRESSES:
            try:
                self._lcd = I2cCharLcd(address)
                break
            except OSError as error:
                last_error = error
        else:
            raise RuntimeError(f"I2C LCD를 찾을 수 없습니다: {last_error}")
        self._lines = [None] * config.LCD_ROWS

    def _write(self, row, text):
        text = text[:config.LCD_COLS].ljust(config.LCD_COLS)  # 남은 칸은 공백으로 지운다.
        if self._lines[row] == text:
            return
        self._lcd.write_line(row, text)
        self._lines[row] = text

    def show(self, status, today_count):
        self._write(0, f"Status: {status}")
        if config.LCD_ROWS > 1:
            self._write(1, f"Today : {today_count}")

    def close(self):
        self._lcd.close()


class NullDisplay:
    """OLED가 없을 때 대신 쓰는 가짜 화면. 상태를 로그로 남긴다."""

    def show(self, status, today_count):
        log.info("[화면] %s, 오늘 %d건", status, today_count)

    def close(self):
        pass


def create_display():
    """설정한 표시 장치(LCD 또는 OLED)를 연결해 본다.

    추가 과제라서 실패해도 프로그램은 계속 돌아간다.
    """
    kind = getattr(config, "DISPLAY_TYPE", "oled")
    try:
        return LcdDisplay() if kind == "lcd" else OledDisplay()
    except Exception as error:  # 라이브러리 없음, I2C 꺼짐, 배선 문제 등 원인이 다양하다.
        log.warning("%s 없이 실행합니다: %s", kind.upper(), error)
        return NullDisplay()


# ---------------------------------------------------------------------------
# 서보모터 2개 (팬, 틸트)
# ---------------------------------------------------------------------------
def angle_to_pulse(angle):
    """각도(0~180도)를 서보 펄스 폭(마이크로초)으로 바꾼다."""
    span = config.SERVO_MAX_PULSE_US - config.SERVO_MIN_PULSE_US
    return int(config.SERVO_MIN_PULSE_US + span * angle / 180.0)


class PigpioServos:
    """pigpio 데몬으로 SG90 2개를 제어한다.

    pigpio는 CPU 대신 DMA 하드웨어로 펄스를 만들어서, 소프트웨어 PWM보다 떨림이 적다.
    먼저 pigpiod가 실행 중이어야 한다: sudo systemctl start pigpiod
    """

    def __init__(self, pan_pin=config.PAN_SERVO_PIN, tilt_pin=config.TILT_SERVO_PIN):
        import pigpio

        self._pi = pigpio.pi()
        if not self._pi.connected:
            raise RuntimeError("pigpiod에 연결할 수 없습니다")
        self._pan_pin = pan_pin
        self._tilt_pin = tilt_pin

    def set_angles(self, pan, tilt):
        self._pi.set_servo_pulsewidth(self._pan_pin, angle_to_pulse(pan))
        self._pi.set_servo_pulsewidth(self._tilt_pin, angle_to_pulse(tilt))

    def release(self, keep_tilt=False):
        # 펄스 폭 0은 "신호 끊기"다. 대기 중 서보의 떨림과 소음이 사라진다.
        self._pi.set_servo_pulsewidth(self._pan_pin, 0)
        if not keep_tilt:
            self._pi.set_servo_pulsewidth(self._tilt_pin, 0)

    def close(self):
        self.release()
        self._pi.stop()


class HardwarePwmServos:
    """커널의 하드웨어 PWM(/sys/class/pwm)으로 서보 2개를 제어한다.

    pigpio를 설치할 수 없는 OS에서 쓰는 대안이다. 펄스를 PWM 하드웨어가 만들어서 떨림이 없다.
    라즈베리파이 4에서 GPIO12는 PWM0(채널 0), GPIO13은 PWM1(채널 1)이라 이 두 핀에서만 된다.

    준비: /boot/firmware/config.txt 맨 아래에 다음 줄을 넣고 재부팅한다.
        dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4
    """

    _PERIOD_NS = 20_000_000  # 서보 신호 주기 20ms (50Hz)
    _CHANNEL_OF_PIN = {12: 0, 13: 1}

    def __init__(self, pan_pin=config.PAN_SERVO_PIN, tilt_pin=config.TILT_SERVO_PIN,
                 chip_dir=Path("/sys/class/pwm/pwmchip0")):
        if {pan_pin, tilt_pin} != {12, 13}:
            raise RuntimeError("하드웨어 PWM은 GPIO12, GPIO13에서만 쓸 수 있습니다")
        if not chip_dir.exists():
            raise RuntimeError(f"{chip_dir}가 없습니다 (config.txt에 pwm-2chan 오버레이 필요)")
        self._chip = chip_dir
        self._pan = self._open_channel(self._CHANNEL_OF_PIN[pan_pin])
        self._tilt = self._open_channel(self._CHANNEL_OF_PIN[tilt_pin])

    def _open_channel(self, channel):
        path = self._chip / f"pwm{channel}"
        if not path.exists():
            (self._chip / "export").write_text(str(channel))
        # export 직후에는 권한 설정(udev)이 끝날 때까지 잠깐 쓰기가 안 될 수 있다.
        for _ in range(20):
            try:
                (path / "period").write_text(str(self._PERIOD_NS))
                break
            except (FileNotFoundError, PermissionError):
                time.sleep(0.05)
        else:
            raise RuntimeError(f"{path}를 설정할 수 없습니다")
        (path / "duty_cycle").write_text("0")
        (path / "enable").write_text("1")
        return path

    @staticmethod
    def _write_pulse(path, pulse_us):
        (path / "duty_cycle").write_text(str(pulse_us * 1000))  # 마이크로초 -> 나노초

    @staticmethod
    def _ensure_enabled(path):
        """출력이 꺼져 있으면 다시 켠다.

        PWM 출력은 Pi에 하나뿐이라 모든 프로그램이 함께 쓴다. 다른 서보 프로그램(예전 main.py,
        servo_test.py)이 끝나면서 출력을 끄면 이 프로그램의 서보도 멈추므로, 보낼 때마다 확인한다.
        """
        enable = path / "enable"
        if enable.read_text().strip() != "1":
            log.warning("서보 PWM 출력이 꺼져 있어 다시 켭니다 (%s)", path.name)
            enable.write_text("1")

    def set_angles(self, pan, tilt):
        for path, angle in ((self._pan, pan), (self._tilt, tilt)):
            self._write_pulse(path, angle_to_pulse(angle))
            self._ensure_enabled(path)

    def release(self, keep_tilt=False):
        # 펄스 폭 0은 신호가 계속 LOW라는 뜻이라 서보가 힘을 뺀다.
        self._write_pulse(self._pan, 0)
        if not keep_tilt:
            self._write_pulse(self._tilt, 0)

    def close(self):
        self.release()
        for path in (self._pan, self._tilt):
            (path / "enable").write_text("0")


class NullServos:
    """서보가 없을 때 대신 쓰는 가짜 서보. 움직임을 로그로 남긴다."""

    def set_angles(self, pan, tilt):
        log.debug("[서보] pan=%.1f tilt=%.1f", pan, tilt)

    def release(self, keep_tilt=False):
        pass

    def close(self):
        pass


def create_servos():
    """서보를 연결해 본다. 추가 과제라서 실패해도 기본 기능은 계속 돌아간다."""
    if not config.USE_TRACKING:
        return NullServos()
    try:
        return PigpioServos()
    except Exception as error:
        log.info("pigpio를 쓸 수 없어 하드웨어 PWM을 시도합니다: %s", error)
    try:
        return HardwarePwmServos()
    except Exception as error:
        log.warning("서보 없이 실행합니다: %s", error)
        return NullServos()
