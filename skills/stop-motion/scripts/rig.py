"""관절 인형: 머리·몸·팔·다리 부품 그림을 관절로 움직여 포즈를 원하는 만큼 만든다 (그림체 무관).
각도: + = 화면에서 시계방향. 오른쪽을 보는 인물이면 다리·팔의 '앞'은 −, 고개 들기도 −."""
import math
import cv2
import numpy as np
from PIL import Image


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def rot(p, piv, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    q = np.asarray(p, float) - piv
    return np.stack([c * q[..., 0] - s * q[..., 1], s * q[..., 0] + c * q[..., 1]], -1) + piv


def warp(im, fn, size, nx=8, ny=16):
    """im(RGBA)을 격자로 나눠 fn(점들)->점들 로 휘어 size 판에 그린다. 천처럼 부드럽게 굽고 이음매가 없다"""
    a = np.asarray(im).astype(np.float32)
    a = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3]])          # 가장자리 색 번짐 방지
    h, w = a.shape[:2]
    gx, gy = np.meshgrid(np.linspace(0, w - 1, nx + 1), np.linspace(0, h - 1, ny + 1))
    src = np.stack([gx, gy], -1).astype(np.float32)
    dst = np.asarray(fn(src.astype(float)), np.float32)
    W, H = size
    mx = np.full((H, W), -9, np.float32)
    my = mx.copy()
    for j in range(ny):
        for i in range(nx):
            for t in (((j, i), (j, i + 1), (j + 1, i)), ((j + 1, i + 1), (j, i + 1), (j + 1, i))):
                d, s = np.array([dst[k] for k in t]), np.array([src[k] for k in t])
                x0, y0 = np.maximum(np.floor(d.min(0)).astype(int) - 1, 0)
                x1, y1 = np.minimum(np.ceil(d.max(0)).astype(int) + 2, (W, H))
                if x1 <= x0 or y1 <= y0 or abs(np.linalg.det(np.c_[d, np.ones(3)])) < 1e-3:
                    continue
                M = cv2.getAffineTransform(d, s)
                X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
                bc = np.c_[X.ravel(), Y.ravel(), np.ones(X.size)] @ np.linalg.inv(np.c_[d, np.ones(3)])
                m = (bc > -0.02).all(1).reshape(X.shape)
                sx = M[0, 0] * X + M[0, 1] * Y + M[0, 2]
                sy = M[1, 0] * X + M[1, 1] * Y + M[1, 2]
                mx[y0:y1, x0:x1][m], my[y0:y1, x0:x1][m] = sx[m], sy[m]
    o = cv2.remap(a, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    al = np.clip(o[..., 3:], 0, 255)
    rgb = np.where(al > 1, o[..., :3] * 255 / np.maximum(al, 1), 0)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al]).astype(np.uint8), "RGBA")


def chain(p, joints, degs, soft):
    """관절 사슬(허벅지-정강이-발, 위팔-아래팔). joints=그림 속 관절 점(위→아래), degs=각 마디의 절대 각도.
    관절 위아래 soft px 를 부드럽게 섞어 굽힌다. 반환: 휜 점들(첫 관절이 원점)"""
    J = [np.array(j, float) for j in joints]
    pos = [np.zeros(2)]
    for a, b, d in zip(J, J[1:], degs):
        pos.append(pos[-1] + rot(b - a, np.zeros(2), d))
    out = [rot(p - j, np.zeros(2), d) + q for j, d, q in zip(J, degs, pos)]
    r = out[0]
    for k in range(1, len(J)):
        w = smooth((p[..., 1] - J[k][1] + soft) / (2 * soft))[..., None]
        r = r * (1 - w) + out[k] * w
    return r


def ik(dx, dy, l1, l2):
    """엉덩이→발목 (dx 앞, dy 아래)에 닿는 허벅지·정강이 각도. 무릎은 앞으로 굽는다"""
    d = min(math.hypot(dx, dy), l1 + l2 - 0.01)
    a = math.atan2(dx, dy)
    th = a + math.acos(np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1))
    kx, ky = l1 * math.sin(th), l1 * math.cos(th)
    sh = math.atan2(d * math.sin(a) - kx, d * math.cos(a) - ky)
    return -math.degrees(th), -math.degrees(sh)


def foot(ph, A, lift):
    """걷기 한 발. ph 0~1: 앞절반 디딤(발이 일정한 속도로 뒤로) / 뒤절반 들어 앞으로.
    반환 (앞뒤 위치, 들린 높이, 발 각도). 디딘 발이 안 미끄러지려면 배경이 한 바퀴에 4*A 만큼 흘러야 한다"""
    ph %= 1.0
    k = min(1.0, A / max(lift, 1e-6)) if lift else 0
    if ph < 0.5:
        q = ph / 0.5
        heel = float(smooth((q - 0.7) / 0.3))
        toe = 1 - float(smooth(q / 0.18))
        return A * (1 - 2 * q), 0.3 * lift * heel, (22 * heel - 14 * toe) * k
    q = (ph - 0.5) / 0.5
    e = float(smooth(q))
    return A * (2 * e - 1), lift * (0.3 * (1 - q) + math.sin(math.pi * q) ** 1.0 * 0.85), (22 * (1 - e) - 14 * e) * k
