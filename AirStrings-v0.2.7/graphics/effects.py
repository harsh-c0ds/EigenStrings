"""Small bounded particle and fingertip histories. Times are monotonic seconds."""

from collections import deque
from math import cos, sin, tau
from random import uniform


class Effects:
    def __init__(self):
        self.trails = {}
        self.bursts = deque(maxlen=32)
        self.sparks = deque(maxlen=140)

    def follow(self, hands, now):
        for h in hands:
            for i, landmark in enumerate((4, 8, 12, 16, 20)):
                self.trails.setdefault((h.id, i), deque(maxlen=12)).append(
                    (h.points[landmark], now)
                )

    def pluck(self, p, now, color, v):
        self.bursts.append((p, now, color, v))
        for _ in range(int(7 + 10 * v)):
            a = uniform(0, tau)
            speed = uniform(60, 360) * (0.5 + v)
            self.sparks.append(
                (p, now, color, complex(cos(a), sin(a)) * speed, uniform(0.22, 0.62))
            )

    def expire(self, t):
        for k, trail in list(self.trails.items()):
            while trail and t - trail[0][1] > 0.255:
                trail.popleft()
            if not trail:
                del self.trails[k]
        for q in (self.sparks, self.bursts):
            while q and t - q[0][1] > 0.7:
                q.popleft()
