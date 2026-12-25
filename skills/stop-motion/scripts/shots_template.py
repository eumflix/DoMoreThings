"""새 작품의 shots.py 로 복사해서 쓴다. 시트 이름·번호·좌표만 바꾼다. 그림체와는 무관하다.
python shots.py test | seq 3 7 | part 40 60 | draft | final"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / ".claude/skills/stop-motion/scripts"))
from stopmotion import *

setup(root=Path(__file__).parent, bg="backgrounds", assets="assets", music=None, fps=8)   # 기본 8. 필요한 컷만 @shot(초, fps=10)

NIGHT, WARM = (0.78, 0.82, 0.95), (1.0, 0.93, 0.87)
WALK = range(1, 9)    # 걷기 한 바퀴 8포즈 (3포즈뿐이면 [1,2,3,2], HOLD 0.5)
DANCE = range(1, 9)   # 춤 8포즈
WING = [1, 2, 3, 2]   # 날개 3포즈 (5포즈면 [1,2,3,4,5,4,3,2])
HOLD = 0.25           # 포즈 하나를 붙드는 시간(초). 8포즈 걷기: 느긋 0.25, 보통 0.125


@shot(5, fps=10)      # 인물 없는 풍경 + 옆으로 훑기 (카메라 이동 → 10)
def street_pan(s, p, t):
    c = bg("street", t, zoom=1.28, focus=(480 + 330 * ease(p), 330))
    drift(c, s, "leaves", range(1, 13), n=11, vx=230, y=(430, 780))
    return c


@shot(5)              # 옆에서 따라가기: 인물은 제자리, 배경이 흐른다
def tracking(s, p, t):
    c = bg("street", t, zoom=1.8, focus=(400 + 45 * s, 330), blur=5)
    puppet(c, "walk_side", step(t, WALK, HOLD), 600, 745, 520, t, shadow=False)
    return c


@shot(4)              # 바람: 얼굴 옆모습 + 카메라 앞을 스치는 큰 잎
def wind_face(s, p, t):
    c = bg("street", t, zoom=1.7, focus=(760, 330), blur=8)
    puppet(c, "walk_side", 1, 520, 1230, 1180, t, shadow=False, rot=2 + 2.5 * math.sin(s * 2.4))
    drift(c, s, "leaves", range(1, 13), n=12, seed=4, vx=-560, vy=40, size=(22, 46))
    drift(c, s, "leaves", range(1, 13), n=3, seed=5, vx=-900, vy=60, size=(90, 130), blur=7)
    return c


@shot(4)              # 올려다보기: 낮은 앵글 + 새 떼
def look_up(s, p, t):
    c = bg("sky_low", t)
    flyers(c, s, t, "birds", WING, [(-60, 300, 250, -28, 90), (-200, 380, 250, -34, 78), (-330, 270, 250, -20, 70)])
    puppet(c, "stand", 3, 640, 1130, 800, t, shadow=False)
    return c


@shot(4)              # 낮→밤 (같은 구도의 낮·밤 배경 두 장)
def nightfall(s, p, t):
    return Image.blend(bg("gate_day", t), bg("gate_night", t), ramp(s, 0.6, 2.6))


@shot(10, fps=10)     # 벽 그림자들이 친구가 되어 무대로: 컷 없이 한 번에
def wall_to_stage(s, p, t):
    Q = ramp(s, 4.0, 4.0)
    c = light_pool(bg("wall", t), bg("stage", t), Q)
    n = step(t, DANCE, HOLD)
    a = 0.72 * (1 - ramp(s, 4.1, 1.6))
    if a > 0.01:
        L = new()
        place(L, sil(asset("dance", n), (50, 34, 50), a), 690, 565, 460, shadow=False)
        c.alpha_composite(L.filter(ImageFilter.GaussianBlur(4)))
    A = [(1, 210, 420), (2, 420, 390), (3, 900, 400), (1, 1110, 430)]
    B = [(330, 640, 240), (470, 610, 210), (820, 610, 210), (960, 640, 240)]
    for i in (1, 2, 0, 3):
        k, x, h = A[i]
        shadow_to_puppet(c, t, "friends", k, (x, 560, h), B[i], tint=ramp(s, 4.1 + i * .25, 1.5),
                         move=ramp(s, 4.5 + i * .25, 2.4), show=ramp(s, 0.5 + i * .5, 0.9), i=i, light=WARM)
    puppet(c, "dance", n, 640, 690 - 12 * Q * beat(t, 0.25), 330 + 30 * Q, t, light=WARM)
    return c


if __name__ == "__main__":
    run()
