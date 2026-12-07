from dataclasses import dataclass, field
from math import ceil, isfinite, sqrt, ulp


GOLD = (sqrt(5) - 1) / 2
GRID_LIMIT = 100_000
FIB_MARGIN = 0.01


@dataclass
class Result:
    x: float | None
    fx: float | None
    interval: tuple[float, float]
    iterations: int
    nf: int
    reason: str
    history: list = field(default_factory=list)
    planned_nodes: int | None = None


class Search:
    def __init__(self, f, a, b, eps, budget=None):
        self.f = f
        self.a, self.b = a, b
        self.eps = eps
        self.internal_limit = None if budget is None else budget - 1
        self.cache = {}
        self.history = []
        self.value(a)
        self.value(b)

    def value(self, x):
        if x not in self.cache:
            value = self.f(x)
            if not isfinite(value):
                raise ValueError("Значение функции должно быть конечным")
            self.cache[x] = value
        return self.cache[x]

    def fits(self, points):
        new = set(points) - self.cache.keys()
        return self.internal_limit is None or len(self.cache) + len(new) <= self.internal_limit

    def record(self, points, values, interval, kind):
        self.history.append({
            "before": (self.a, self.b),
            "points": points,
            "values": values,
            "after": interval,
            "kind": kind,
        })
        self.a, self.b = interval

    def compare(self, c, d, kind):
        fc, fd = self.value(c), self.value(d)
        interval = (self.a, d) if fc <= fd else (c, self.b)
        self.record((c, d), (fc, fd), interval, kind)
        return fc <= fd

    def accurate(self):
        return self.b - self.a <= 2 * self.eps

    def finish(self, reason):
        x = self.a + (self.b - self.a) / 2
        return Result(x, self.value(x), (self.a, self.b), len(self.history),
                      len(self.cache), reason, self.history)


def validate(a, b, eps, budget):
    if not (isfinite(a) and isfinite(b) and a < b and isfinite(b - a)):
        raise ValueError("Нужны конечные границы a < b")
    if not (isfinite(eps) and eps > 0):
        raise ValueError("Точность должна быть положительной")
    if budget is not None and (not isinstance(budget, int) or budget < 3):
        raise ValueError("Бюджет должен быть целым и не меньше 3")


def grid_search(f, a, b, eps, budget=None):
    validate(a, b, eps, budget)
    ratio = (b - a) / eps if budget is None else 0
    if budget is None and not isfinite(ratio):
        raise ValueError("Отношение длины к точности слишком велико")
    size = ceil(ratio) + 1 if budget is None else budget - 1
    while True:
        if budget is None and size + 1 > GRID_LIMIT:
            return Result(None, None, (a, b), 0, 0, "grid_limit", planned_nodes=size)
        nodes = [a + (b - a) * (i / (size - 1)) for i in range(size)]
        nodes[-1] = b
        if any(x >= y for x, y in zip(nodes, nodes[1:])):
            return Search(f, a, b, eps, budget).finish("rounding")
        spans = zip(nodes, nodes[2:]) if size > 2 else [(a, b)]
        if budget is not None or all(right - left <= 2 * eps for left, right in spans):
            break
        size += 1
    state = Search(f, a, b, eps, budget)
    values = [state.value(x) for x in nodes]
    best = min(range(size), key=values.__getitem__)
    interval = (nodes[max(0, best - 1)], nodes[min(size - 1, best + 1)])
    state.record(nodes, values, interval, "grid")
    if state.accurate():
        reason = "tolerance"
    elif budget is not None:
        reason = "budget"
    else:
        reason = "rounding"
    result = state.finish(reason)
    result.planned_nodes = size
    return result


def dichotomy(f, a, b, eps, budget=None, *, delta=None):
    validate(a, b, eps, budget)
    delta = eps / 4 if delta is None else delta
    if not (0 < delta < eps):
        raise ValueError("Для дихотомии нужно 0 < delta < eps")
    state = Search(f, a, b, eps, budget)
    while not state.accurate():
        middle = state.a + (state.b - state.a) / 2
        c, d = middle - delta, middle + delta
        if not state.a < c < d < state.b:
            return state.finish("rounding")
        if not state.fits((c, d)):
            return state.finish("budget")
        state.compare(c, d, "dichotomy")
    return state.finish("tolerance")


def golden_search(f, a, b, eps, budget=None):
    validate(a, b, eps, budget)
    state = Search(f, a, b, eps, budget)
    c = a + (1 - GOLD) * (b - a)
    d = a + GOLD * (b - a)
    while not state.accurate():
        if not state.a < c < d < state.b:
            return state.finish("rounding")
        if not state.fits((c, d)):
            return state.finish("budget")
        left = state.compare(c, d, "golden")
        length = state.b - state.a
        if left:
            c, d = state.a + (1 - GOLD) * length, c
        else:
            c, d = d, state.a + GOLD * length
    return state.finish("tolerance")


def fibonacci_numbers(a, b, eps, budget):
    numbers = [0, 1, 1, 2, 3]
    if budget is None:
        target = (b - a) / (2 * eps) * (1 + FIB_MARGIN)
        if not isfinite(target):
            raise ValueError("Отношение длины к точности слишком велико")
        while numbers[-1] < target:
            numbers.append(numbers[-1] + numbers[-2])
    else:
        while len(numbers) - 1 < budget - 2:
            numbers.append(numbers[-1] + numbers[-2])
    return numbers


def fibonacci_search(f, a, b, eps, budget=None):
    validate(a, b, eps, budget)
    state = Search(f, a, b, eps, budget)
    if state.accurate():
        return state.finish("tolerance")
    if budget is not None and budget < 6:
        return state.finish("budget")
    fib = fibonacci_numbers(a, b, eps, budget)
    m = len(fib) - 1
    c = a + fib[m - 2] / fib[m] * (b - a)
    d = a + fib[m - 1] / fib[m] * (b - a)
    while m >= 4 and not state.accurate():
        if not state.a < c < d < state.b:
            return state.finish("rounding")
        if not state.fits((c, d)):
            return state.finish("budget")
        left = state.compare(c, d, "fibonacci")
        m -= 1
        middle = c if left else d
        length = state.b - state.a
        if left:
            c, d = state.a + fib[m - 2] / fib[m] * length, c
        else:
            c, d = d, state.a + fib[m - 1] / fib[m] * length
    if not state.accurate():
        c = middle
        d = c + FIB_MARGIN * (state.b - state.a) / 2
        if not state.a < c < d < state.b:
            return state.finish("rounding")
        if not state.fits((c, d)):
            return state.finish("budget")
        state.compare(c, d, "fibonacci_final")
    if state.accurate():
        return state.finish("tolerance")
    return state.finish("budget" if budget is not None else "rounding")


def parabola_vertex(x, fx, w, fw, v, fv):
    if len({x, w, v}) < 3:
        return None
    u, t = w - x, v - x
    if u == 0 or t == 0 or t == u:
        return None
    slope_w = (fw - fx) / u
    slope_v = (fv - fx) / t
    quadratic = (slope_v - slope_w) / (t - u)
    if not isfinite(quadratic) or quadratic <= 0:
        return None
    linear = slope_w - quadratic * u
    return x - (linear / 2) / quadratic


def brent_search(f, a, b, eps):
    validate(a, b, eps, None)
    state = Search(f, a, b, eps)
    if state.accurate():
        return state.finish("tolerance")
    x = a + (1 - GOLD) * (b - a)
    fx = state.value(x)
    w = v = x
    fw = fv = fx
    previous_step = b - a
    while not state.accurate():
        a, b = state.a, state.b
        separation = max(eps / 16, 4 * ulp(x))
        candidate = parabola_vertex(x, fx, w, fw, v, fv)
        accept = (
            candidate is not None and a + separation < candidate < b - separation
            and separation <= abs(candidate - x) < previous_step / 2
            and min(min(x, candidate) - a, b - max(x, candidate)) >= (b - a) / 32
            and candidate not in state.cache
        )
        if accept:
            u = candidate
            kind = "parabolic"
        else:
            edge = a if x - a > b - x else b
            u = x + (1 - GOLD) * (edge - x)
            kind = "golden"
        if not a < u < b or u == x:
            return state.finish("rounding")
        fu = state.value(u)
        previous_step = abs(u - x)
        if u < x:
            interval = (a, x) if fu <= fx else (u, b)
        else:
            interval = (a, u) if fx <= fu else (x, b)
        state.record((min(x, u), max(x, u)), (fx, fu) if x < u else (fu, fx), interval, kind)
        if interval[0] <= u <= interval[1] and (fu < fx or (fu == fx and u < x)):
            v, fv, w, fw, x, fx = w, fw, x, fx, u, fu
        elif u != x and (w == x or fu <= fw):
            v, fv, w, fw = w, fw, u, fu
        elif u != x and u != w and (v == x or v == w or fu <= fv):
            v, fv = u, fu
    return state.finish("tolerance")
