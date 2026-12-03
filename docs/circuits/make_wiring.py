"""기말프로젝트 실제 배선도(브레드보드·핀 위치 기준)를 SVG로 그린다.

회로도(make_circuits.py)는 '무엇이 무엇과 연결되는가'를 보여 주고,
이 그림은 '라즈베리파이의 몇 번 핀에 어떤 색 선을 꽂는가'를 보여 준다.
핀 번호는 access_monitor/config.py와 같다.

    python make_wiring.py      -> final_project_wiring.svg
"""

FONT = "'Malgun Gothic','Noto Sans KR',sans-serif"
INK, MUTED, BG = "#1f2937", "#6b7280", "#ffffff"
RED, ORANGE, BLACK, BLUE = "#dc2626", "#ea580c", "#111827", "#2563eb"
YELLOW, GREEN, PURPLE, CYAN, BROWN = "#ca8a04", "#16a34a", "#9333ea", "#0891b2", "#7c4a1e"

# 헤더 핀 좌표: 홀수 핀은 왼쪽 열, 짝수 핀은 오른쪽 열(보드 가장자리)
XL, XR, Y0, DY = 640, 680, 170, 30


def pin_xy(n):
    row = (n - 1) // 2
    return (XL if n % 2 else XR), Y0 + row * DY


PIN_NAMES = {
    1: "3.3V", 2: "5V", 3: "GPIO2", 4: "5V", 5: "GPIO3", 6: "GND", 7: "GPIO4", 8: "GPIO14",
    9: "GND", 10: "GPIO15", 11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22",
    16: "GPIO23", 17: "3.3V", 18: "GPIO24", 19: "GPIO10", 20: "GND", 21: "GPIO9", 22: "GPIO25",
    23: "GPIO11", 24: "GPIO8", 25: "GND", 26: "GPIO7", 27: "ID_SD", 28: "ID_SC", 29: "GPIO5",
    30: "GND", 31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16",
    37: "GPIO26", 38: "GPIO20", 39: "GND", 40: "GPIO21",
}

# 사용하는 핀: 번호 -> (선 색, 헤더 옆 설명)
USED = {
    1: (ORANGE, "3.3V"), 3: (GREEN, "GPIO2 SDA"), 5: (BLUE, "GPIO3 SCL"), 9: (BLACK, "GND"),
    11: (YELLOW, "GPIO17"), 13: (PURPLE, "GPIO27"), 17: (ORANGE, "3.3V"), 25: (BLACK, "GND"),
    33: (CYAN, "GPIO13"), 39: (BLACK, "GND"),
    2: (RED, "5V"), 6: (BLACK, "GND"), 32: (CYAN, "GPIO12"),
}


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=14, color=INK, anchor="start", weight="400"):
        s = s.replace("&", "&amp;").replace("<", "&lt;")
        self.add(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{color}" '
                 f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')

    def line(self, pts, color, width=4):
        d = " ".join(f"{x},{y}" for x, y in pts)
        self.add(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')

    def path(self, d, color, width=4):
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    def dot(self, x, y, color, r=6):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" stroke="#fff" stroke-width="1.5"/>')

    def box(self, x, y, w, h, title, sub=None, fill="#f8fafc", stroke=INK, align="middle"):
        """align: 핀이 오른쪽에 있으면 "left"(제목을 왼쪽에), 핀이 왼쪽에 있으면 "right"."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        tx, anchor = {"middle": (x + w / 2, "middle"), "left": (x + 14, "start"), "right": (x + w - 14, "end")}[align]
        self.text(tx, y + 24, title, 15, anchor=anchor, weight="700")
        if sub:
            self.text(tx, y + 43, sub, 12, MUTED, anchor=anchor)

    def save(self, path):
        body = "\n".join(self.parts)
        open(path, "w", encoding="utf-8").write(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}"><rect width="100%" height="100%" fill="{BG}"/>\n{body}\n</svg>\n')
        print("wrote", path)


def module_pin(s, x, y, label, color, side):
    """모듈 상자 가장자리의 핀 표시와 이름."""
    s.dot(x, y, color, 5)
    if side == "right":   # 상자 오른쪽 가장자리 -> 글자는 상자 안쪽(왼쪽)
        s.text(x - 10, y + 5, label, 13, anchor="end")
    else:
        s.text(x + 10, y + 5, label, 13)


def main():
    s = Svg(1400, 1380)
    s.text(40, 50, "기말프로젝트 실제 배선도 - 라즈베리파이 핀 기준", 26, weight="700")
    s.text(40, 78, "라즈베리파이를 USB 포트가 아래로 오게 놓으면 GPIO 헤더가 오른쪽 가장자리에 세로로 온다. "
           "1번 핀(네모 패드)이 맨 위 안쪽이다.", 13, MUTED)
    s.text(40, 98, "모듈의 핀 순서는 제품마다 다르므로, 그림의 위치가 아니라 모듈 기판에 인쇄된 글자(VCC, GND ...)를 보고 꽂는다.",
           13, RED)

    # ---------------- GPIO 헤더 ----------------
    s.add(f'<rect x="{XL - 30}" y="{Y0 - 30}" width="{XR - XL + 60}" height="{19 * DY + 60}" rx="8" '
          f'fill="#14532d" stroke="#052e16" stroke-width="2"/>')
    s.text((XL + XR) / 2, Y0 - 40, "GPIO 헤더", 14, anchor="middle", weight="700")
    s.text((XL + XR) / 2, Y0 + 19 * DY + 50, "↓ USB 포트 쪽", 12, MUTED, anchor="middle")
    for n in range(1, 41):
        x, y = pin_xy(n)
        used = n in USED
        fill = USED[n][0] if used else "#9ca3af"
        if n == 1:
            s.add(f'<rect x="{x - 9}" y="{y - 9}" width="18" height="18" fill="{fill}" stroke="#fff" stroke-width="1.5"/>')
        else:
            s.add(f'<circle cx="{x}" cy="{y}" r="9" fill="{fill}" stroke="#fff" stroke-width="1.5"/>')
        s.text(x, y + 4, str(n), 9, "#fff", anchor="middle", weight="700")
        if used:
            label = f"{USED[n][1]} ({n})"
            if n % 2:
                s.text(XL - 36, y - 6, label, 12, USED[n][0], anchor="end", weight="700")
            else:
                s.text(XR + 36, y - 6, label, 12, USED[n][0], weight="700")

    # ---------------- OLED (왼쪽 위) ----------------
    ox = 470
    s.box(200, 140, 270, 170, "SSD1315 OLED", "0.96인치 I2C, 4핀", align="left")
    for n, label in [(1, "VCC"), (3, "SDA"), (5, "SCL"), (9, "GND")]:
        x, y = pin_xy(n)
        s.line([(ox, y), (x, y)], USED[n][0])
        module_pin(s, ox, y, label, USED[n][0], "right")
        s.dot(x, y, USED[n][0], 4)

    # ---------------- 버저 (왼쪽 가운데) ----------------
    s.box(200, 325, 270, 230, "능동 버저 모듈", "LOW 트리거, 3핀", align="left")
    for n, label in [(13, "I/O"), (17, "VCC"), (25, "GND")]:
        x, y = pin_xy(n)
        s.line([(ox, y), (x, y)], USED[n][0])
        module_pin(s, ox, y, label, USED[n][0], "right")
        s.dot(x, y, USED[n][0], 4)
    s.text(214, 545, "VCC는 꼭 3.3V(17번)에", 12, RED)

    # ---------------- PIR (오른쪽 위) ----------------
    px = 860
    s.box(860, 140, 290, 225, "HC-SR501 PIR", "돔을 떼면 VCC/OUT/GND 글자", align="right")
    for n, label in [(2, "VCC"), (6, "GND")]:
        x, y = pin_xy(n)
        s.line([(x, y), (px, y)], USED[n][0])
        module_pin(s, px, y, label, USED[n][0], "left")
        s.dot(x, y, USED[n][0], 4)
    x, y = pin_xy(11)   # 왼쪽 열 핀이라 12번 핀 위를 넘어서 오른쪽으로 간다.
    s.path(f"M {x} {y} Q {XR} {y - 46} {XR + 40} {y} L {px} {y}", YELLOW)
    s.dot(x, y, YELLOW, 4)
    module_pin(s, px, y, "OUT", YELLOW, "left")
    s.text(XR + 50, y + 22, "12번 위로 넘어감", 11, MUTED)
    s.text(1136, 355, "점퍼: H(반복) · 지연 노브 최소", 11, MUTED, anchor="end")

    # ---------------- 웹캠 ----------------
    s.box(1110, 420, 230, 80, "로지텍 C270", "Pi USB 2.0 포트(검은색)에 꽂기")

    # ---------------- 서보 2개 ----------------
    s.box(210, 800, 260, 95, "틸트 서보 MG90S", "상하 · 팬 서보 위에 얹힘", align="left")
    s.box(860, 800, 260, 95, "팬 서보 MG90S", "좌우 · 브라켓 바닥", align="right")
    # 신호선 (주황선 = 서보의 신호선)
    x, y = pin_xy(33)
    s.line([(x, y), (530, y), (530, 845), (470, 845)], CYAN)
    s.dot(x, y, CYAN, 4)
    module_pin(s, 470, 845, "신호(주황)", CYAN, "right")
    x, y = pin_xy(32)
    s.line([(x, y), (800, y), (800, 845), (860, 845)], CYAN)
    s.dot(x, y, CYAN, 4)
    module_pin(s, 860, 845, "신호(주황)", CYAN, "left")

    # ---------------- 브레드보드 전원 레일 ----------------
    rp, rm = 970, 1010           # + 레일, - 레일 높이
    s.add(f'<rect x="240" y="945" width="960" height="90" rx="8" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="2"/>')
    s.text(250, 1058, "브레드보드 전원 레일: 외부 5V 전용 (Pi의 5V 핀과 연결하지 않는다)", 13, INK, weight="700")
    s.line([(260, rp), (1180, rp)], RED, 3)
    s.line([(260, rm), (1180, rm)], BLUE, 3)
    s.text(1190, rp + 5, "+", 18, RED, weight="700")
    s.text(1190, rm + 5, "−", 18, BLUE, weight="700")
    # 서보 전원선
    for bx in (250, 880):
        s.line([(bx + 70, 895), (bx + 70, rp)], RED)
        s.dot(bx + 70, rp, RED)
        s.text(bx + 78, 920, "빨강", 12, RED)
        s.line([(bx + 140, 895), (bx + 140, rm)], BROWN)
        s.dot(bx + 140, rm, BROWN)
        s.text(bx + 148, 920, "갈색", 12, BROWN)
    # 공통 GND: Pi 39번 -> - 레일
    x, y = pin_xy(39)
    s.line([(x, y), (590, y), (590, rm)], BLACK)
    s.dot(x, y, BLACK, 4)
    s.dot(590, rm, BLACK)
    s.text(598, 925, "공통 GND (39번 → − 레일)", 12, BLACK, weight="700")
    # 커패시터 (선택)
    s.line([(1120, rp), (1120, 985)], RED, 2)
    s.line([(1120, 995), (1120, rm)], INK, 2)
    s.add('<rect x="1106" y="985" width="28" height="10" fill="#334155"/>')
    s.text(1195, 1058, "전해 커패시터 470~1000µF (선택): 긴 다리 +", 12, MUTED, anchor="end")

    # ---------------- 외부 전원 ----------------
    s.box(40, 940, 170, 100, "DC잭 터미널", "어댑터 플러그를 꽂음", fill="#fff7ed", stroke=ORANGE)
    s.line([(210, 975), (240, 975), (260, rp)], RED)
    s.line([(210, 1005), (240, 1005), (260, rm)], BLUE)
    s.text(222, 965, "+", 15, RED, weight="700")
    s.text(222, 1027, "−", 15, BLUE, weight="700")
    s.box(40, 1075, 170, 60, "5V 2A 어댑터", "넷메이트 NMX-P5251A", fill="#fff7ed", stroke=ORANGE)
    s.line([(125, 1075), (125, 1040)], INK, 3)

    # ---------------- 연결표 ----------------
    ty = 1170
    s.text(40, ty, "연결표", 18, weight="700")
    rows = [
        ("SSD1315 OLED", "VCC → 1번(3.3V) · SDA → 3번 · SCL → 5번 · GND → 9번"),
        ("HC-SR501 PIR", "VCC → 2번(5V) · OUT → 11번(GPIO17) · GND → 6번"),
        ("능동 버저 (LOW 트리거)", "VCC → 17번(3.3V) · I/O → 13번(GPIO27) · GND → 25번"),
        ("서보 2개 신호(주황)", "팬 → 32번(GPIO12) · 틸트 → 33번(GPIO13)"),
        ("서보 2개 전원", "빨강 → + 레일 · 갈색 → − 레일 (외부 5V 2A)"),
        ("공통 GND", "Pi 39번 → − 레일 (빠뜨리면 서보가 떨리거나 안 움직임)"),
        ("C270 웹캠", "USB 2.0 포트"),
    ]
    for i, (a, b) in enumerate(rows):
        y = ty + 28 + i * 26
        s.text(60, y, a, 14, weight="700")
        s.text(300, y, b, 14)

    s.save("final_project_wiring.svg")


if __name__ == "__main__":
    main()
