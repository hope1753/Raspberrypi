"""실시간 화면 공유: main.py(감지 프로그램)가 쓰고 dashboard.py(웹 대시보드)가 읽는다.

웹캠은 한 프로그램만 열 수 있어서 대시보드가 직접 카메라를 열 수 없다.
그래서 감지 프로그램이 웹캠이 켜져 있는 동안 사각형을 그린 최신 프레임을
메모리 폴더(/dev/shm)에 계속 덮어쓰고, 대시보드는 그 파일을 브라우저에 보내 준다.

    frame.jpg   가장 최근 프레임 (사람이 있으면 초록 사각형 포함)
    state.json  상태, 웹캠 켜짐 여부, 사람 검출 여부, 팬·틸트 각도, 기록 시각

/dev/shm은 RAM 위의 폴더라 SD 카드에 쓰지 않는다. (카드 수명에 영향 없음)
"""

import json
import logging
import os
import time
from pathlib import Path

import cv2

import config
from vision import draw_detection


log = logging.getLogger(__name__)


def _atomic_write(path, data):
    """임시 파일에 다 쓴 뒤 이름을 바꾼다. 대시보드가 반쯤 쓴 파일을 읽는 일이 없다.

    실시간 화면은 부가 기능이라, 쓰기에 실패해도(디스크 가득 참, 윈도우의 파일 잠금 등)
    감지 프로그램이 멈추면 안 된다. 그 한 번만 건너뛰고 False를 돌려준다.
    """
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
        return True
    except OSError as error:
        log.debug("실시간 화면 기록 건너뜀: %s", error)
        return False


def _number(value):
    """팬·틸트 각도가 숫자일 때만 기록한다. (시험용 가짜 추적기는 숫자가 아니다)"""
    return round(float(value), 1) if isinstance(value, (int, float)) else None


class LiveView:
    def __init__(self, folder=None, interval=None):
        self._dir = Path(folder or config.LIVE_DIR)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._interval = config.LIVE_INTERVAL_SECONDS if interval is None else interval
        self._last_frame = 0.0
        self._last_state = 0.0
        self.status = "STARTING"
        self.camera_on = False
        self._person = False
        self._pan = None
        self._tilt = None

    @property
    def frame_path(self):
        return self._dir / "frame.jpg"

    @property
    def state_path(self):
        return self._dir / "state.json"

    def set_status(self, status, camera_on=None):
        self.status = status
        if camera_on is not None:
            self.camera_on = camera_on
            if not camera_on:
                self._person = False
        self._write_state()

    def heartbeat(self):
        """대기 중에도 가끔 기록해서, 대시보드가 '감지 프로그램이 살아 있다'는 것을 알게 한다."""
        if time.monotonic() - self._last_state >= config.LIVE_HEARTBEAT_SECONDS:
            self._write_state()

    def frame(self, frame, person=None, pan=None, tilt=None):
        """프레임 한 장을 공유한다. 너무 자주 쓰지 않도록 interval 간격으로만 기록한다."""
        now = time.monotonic()
        if now - self._last_frame < self._interval:
            return
        self._last_frame = now
        image = draw_detection(frame, person) if person is not None else frame
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if ok:
            _atomic_write(self.frame_path, encoded.tobytes())
        self._person = person is not None
        self._pan, self._tilt = _number(pan), _number(tilt)
        self._write_state()

    def _write_state(self):
        self._last_state = time.monotonic()
        state = {
            "status": self.status,
            "camera_on": self.camera_on,
            "person": self._person,
            "pan": self._pan,
            "tilt": self._tilt,
            "time": time.time(),
        }
        _atomic_write(self.state_path, json.dumps(state).encode("utf-8"))


class NullLive:
    """실시간 화면을 쓰지 않을 때(시험 등) 대신 쓰는 빈 객체."""

    def set_status(self, status, camera_on=None):
        pass

    def heartbeat(self):
        pass

    def frame(self, frame, person=None, pan=None, tilt=None):
        pass


def read_state(folder=None):
    """대시보드용: 상태를 읽고, 기록된 지 몇 초 지났는지(age)를 붙여 돌려준다."""
    path = Path(folder or config.LIVE_DIR) / "state.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"status": "OFF", "camera_on": False, "person": False, "pan": None, "tilt": None, "age": None}
    state["age"] = round(time.time() - state.get("time", 0), 1)
    if state["age"] > config.LIVE_STALE_SECONDS:
        # 감지 프로그램이 꺼졌거나 멈췄다. 예전 상태를 그대로 보여 주지 않는다.
        state.update(status="OFF", camera_on=False, person=False)
    return state
