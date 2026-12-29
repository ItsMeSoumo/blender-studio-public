import math
FPS = 30
END = 46.7
CUT = 38.05
W, H = (1080, 1920)
SHORE_Y = -15.0

def beach_z(x, y):
    d = y - SHORE_Y
    return 1.55 * (1 - math.exp(-max(d, 0) / 9.0)) + (0.1 * d if d < 0 else 0) + 0.02 * math.sin(x * 0.35) * math.cos(y * 0.3) * (1 if d > 2 else 0)
P0, P1, P2 = ((0, 0, 1.15), (-0.9, 1.1, 8.5), (0.5, -0.6, 17.2))

def trunk(s):
    a, b, c = ((1 - s) ** 2, 2 * s * (1 - s), s * s)
    return tuple((a * p + b * q + c * r for p, q, r in zip(P0, P1, P2)))

def trunk_r(s):
    return 0.25 * (1 - s) + 0.125 * s + 0.13 * math.exp(-s * 30)
CROWN = P2
MAN_BEACH = (-1.7, -4.2)
CRAB = (1.6, -3.4)
MORNING = (3.0, -13.4)
SUN = dict(day=(-0.22, -0.72, 0.8), sunset=(-0.92, -0.38, 0.16), morning=(0.93, -0.3, 0.24))
L = [(0, 5.17, ''), (5.47, 11.08, ''), (11.46, 14.86, ''), (15.66, 18.65, ''), (19.15, 22.53, ''), (22.75, 27.96, ''), (28.08, 32.9, ''), (33.35, 35.29, ''), (35.84, 37.04, ''), (38.19, 41.58, ''), (41.98, 43.95, ''), (44.8, 45.81, '')]
BPM = 112.0
MUSIC0 = 27.55
SUNSET_FROM = 27.9
