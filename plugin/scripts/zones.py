"""Time zones for a computer that has none of its own (Windows, and Python 3.8). Today's rules only, from zones.txt."""
import os, re
from datetime import datetime, timedelta, tzinfo


def _span(s):
    m = re.fullmatch(r"([+-]?)(\d+)(?::(\d+))?(?::(\d+))?", s)
    d = timedelta(hours=int(m[2]), minutes=int(m[3] or 0), seconds=int(m[4] or 0))
    return -d if m[1] == "-" else d


class Rule(tzinfo):
    """A rule like EST5EDT,M3.2.0,M11.1.0: how far from UTC, and between which Sundays that moves."""

    def __init__(self, name, rule):
        m = re.fullmatch(r"(<[^>]+>|[A-Za-z]+)([+-]?[\d:]+)(?:(<[^>]+>|[A-Za-z]+)([+-]?[\d:]+)?,([^,]+),([^,]+))?", rule)
        self.key, self.names = name, [str(x or "").strip("<>") for x in (m[1], m[3])]
        self.std = -_span(m[2])
        self.extra = (-_span(m[4]) if m[4] else self.std + timedelta(hours=1)) - self.std if m[3] else timedelta(0)
        self.turns = m[3] and (m[5], m[6])

    def _turn(self, year, s):
        d, _, t = s.partition("/")
        t = _span(t) if t else timedelta(hours=2)
        if d[0] == "J":  # a day of the year that skips 29 February
            n, leap = int(d[1:]), datetime(year, 3, 1) - datetime(year, 2, 1) == timedelta(29)
            return datetime(year, 1, 1) + timedelta(n - 1 + (leap and n > 59)) + t
        mo, w, wd = map(int, d[1:].split("."))
        first = datetime(year, mo, 1)
        x = first + timedelta((wd - (first.weekday() + 1)) % 7 + 7 * (w - 1))
        while x.month != mo:
            x -= timedelta(7)
        return x + t

    def _on(self, wall, a_moves, b_moves):
        """Is the clock moved? The start is told in standard time, the end in moved time."""
        a, b = (self._turn(wall.year, s) for s in self.turns)
        a, b = a + a_moves, b + b_moves
        return a <= wall < b if a < b else not b <= wall < a

    def dst(self, dt):
        if not self.turns or dt is None:
            return timedelta(0)
        w = dt.replace(tzinfo=None)
        on = self._on(w, timedelta(0), timedelta(0))
        # the hour that never happens is read as before it, and the hour that comes twice as the first of the two
        if on and not dt.fold and not self._on(w - self.extra, timedelta(0), timedelta(0)) and self._turn(w.year, self.turns[0]) <= w < self._turn(w.year, self.turns[0]) + self.extra:
            on = False
        if on and dt.fold and self._turn(w.year, self.turns[1]) - self.extra <= w < self._turn(w.year, self.turns[1]):
            on = False
        return self.extra if on else timedelta(0)

    def utcoffset(self, dt):
        return self.std + self.dst(dt)

    def tzname(self, dt):
        return self.names[bool(self.dst(dt))]

    def fromutc(self, dt):
        w = dt.replace(tzinfo=None) + self.std  # in standard time, where both turns are single moments
        on = bool(self.turns) and self._on(w, timedelta(0), -self.extra)
        out = dt + self.std + (self.extra if on else timedelta(0))
        again = bool(self.turns) and not on and self._on(w - self.extra, timedelta(0), -self.extra)
        return out.replace(fold=1 if again else 0)


def find(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zones.txt"), encoding="utf-8") as f:
        for line in f:
            rule, *names = line.split()
            if name in names:
                return Rule(name, rule)
    return None
