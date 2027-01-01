from dataclasses import dataclass
from math import exp, pi, sin


@dataclass(eq=False)
class String:
    a: complex
    b: complex
    note: int
    hit: float = -100.0
    strength: float = 0.0
    contact: float = 0.5
    bend: float = 0.0
    released: float = 0.0
    live_pitch: float | None = None

    def local(self, p):
        """Fraction along the string and signed distance normal to it."""
        z = (p - self.a) / (self.b - self.a)
        return z.real, z.imag * abs(self.b - self.a)

    def point(self, u, offset=0):
        d = self.b - self.a
        return self.a + d * u + 1j * d / abs(d) * offset

    def displacement(self, u, now):
        if self.bend:
            return self.bend * min(u / self.contact, (1 - u) / (1 - self.contact))
        t = max(0, now - self.hit)
        if t > 1.3:
            return 0.0
        # Display frequencies kept low enough to see at desktop frame rates.
        freq = 5 + (self.note - 48) * 0.105
        if self.released:
            # Damped, reflected travelling waves from a triangular initial pull.
            def wave(z):
                x = 1 - abs((z % 2) - 1)
                return (1 if z % 2 <= 1 else -1) * min(
                    x / self.contact, (1 - x) / (1 - self.contact)
                )

            delta = 2 * freq * t
            return (
                0.5
                * self.released
                * exp(-4.4 * t)
                * (wave(u - delta) + wave(u + delta))
            )
        return (
            self.strength
            * exp(-3.9 * t)
            * sum(
                sin(k * pi * u)
                * sin(k * pi * self.contact)
                * sin(2 * pi * k * freq * t)
                / (k * k)
                for k in range(1, 5)
            )
        )
