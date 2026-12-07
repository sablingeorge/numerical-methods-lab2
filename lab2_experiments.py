from dataclasses import asdict
from decimal import Decimal, localcontext
import json
from pathlib import Path
import sys

from lab2 import brent_search, dichotomy, fibonacci_search, golden_search, grid_search


C, R = 0.37, 0.4
A, B = -2.0, 2.0
FUNCTIONS = {
    "f0": lambda x: 1.0,
    "f1": lambda x: x,
    "f2": lambda x: -x,
    "f3": lambda x: (x - C)**2,
    "f4": lambda x: abs(x - C),
    "f5": lambda x: (x - C)**4,
    "f6": lambda x: max(abs(x - C) - R, 0.0)**2,
    "edge": lambda x: (x - 2)**2,
    "g": lambda x: min((x - 1.2)**2, (x + 0.8)**2 + 0.15),
}
REFERENCES = {
    "f0": (A, B, 1.0),
    "f1": (A, A, A),
    "f2": (B, B, -B),
    "f3": (C, C, 0.0),
    "f4": (C, C, 0.0),
    "f5": (C, C, 0.0),
    "f6": (C - R, C + R, 0.0),
    "edge": (B, B, 0.0),
    "g": (1.2, 1.2, 0.0),
}
METHODS = {
    "grid": grid_search,
    "dichotomy": dichotomy,
    "golden": golden_search,
    "fibonacci": fibonacci_search,
    "brent": brent_search,
}
BASE_METHODS = tuple(METHODS)[:4]
TOLERANCES = (1e-2, 1e-4, 1e-6)
BUDGETS = (10, 20, 40)
BUDGET_EPS = 1e-12


def calculate(name, method, eps, *, bounds=(A, B), budget=None, objective=None, **kwargs):
    f = FUNCTIONS[name] if objective is None else objective
    evaluated = set()

    def counted(x):
        assert x not in evaluated
        evaluated.add(x)
        return f(x)

    options = kwargs if budget is None else {**kwargs, "budget": budget}
    result = METHODS[method](counted, *bounds, eps, **options)
    data = asdict(result)
    data.update(function=name, method=method, eps=eps, budget=budget, bounds=bounds)
    assert len(evaluated) == result.nf
    if budget is not None:
        assert result.nf <= budget
    if result.x is None:
        assert result.reason == "grid_limit" and result.nf == 0
        data.update(length=None, ex=None, ef=None)
        return data
    a, b = result.interval
    low, high, f_min = REFERENCES[name]
    length = b - a
    assert a <= result.x <= b and result.iterations == len(result.history)
    assert result.reason != "tolerance" or length <= 2 * eps
    assert bounds[0] in evaluated and bounds[1] in evaluated and result.x in evaluated
    data.update(length=length, ex=max(low - result.x, 0.0, result.x - high),
                ef=FUNCTIONS[name](result.x) - f_min)
    if name != "g" and objective is None:
        assert a <= high + 1e-12 and b >= low - 1e-12, (name, method, eps, (a, b))
        assert data["ex"] <= length / 2 + 1e-12
    if name == "g":
        data["first_exclusion"] = next(
            (k for k, step in enumerate(result.history, 1)
             if not step["after"][0] <= low <= step["after"][1]), None
        )
    return data


def relation(x, y):
    return (x > y) - (x < y)


def decimal_comparison(step, name, scale, shift):
    degree = 2 if name == "f3" else 4
    with localcontext() as context:
        context.prec = 80
        center = Decimal("0.37")
        a, b = map(Decimal.from_float, step["points"])
        multiplier, offset = Decimal(str(scale)), Decimal(str(shift))
        fa = multiplier * (a - center)**degree + offset
        fb = multiplier * (b - center)**degree + offset
        return {"values": [str(fa), str(fb)], "relation": relation(fa, fb),
                "difference": str(fa - fb)}


def scaling_runs():
    rows = []
    for name in ("f3", "f5"):
        for scale in (1e-12, 1.0, 1e12):
            for shift in (0.0, 1e16):
                def transformed(x):
                    return scale * FUNCTIONS[name](x) + shift

                row = calculate(name, "golden", 1e-6, objective=transformed)
                changes = []
                for k, step in enumerate(row["history"], 1):
                    exact = decimal_comparison(step, name, scale, shift)
                    observed = relation(*step["values"])
                    if exact["relation"] != observed:
                        changes.append({"step": k, "float": observed, "decimal": exact})
                row.update(scale=scale, shift=shift, changed_comparisons=len(changes),
                           first_change=changes[0] if changes else None,
                           first_changed_branch=next((change for change in changes
                                                     if (change["float"] <= 0)
                                                     != (change["decimal"]["relation"] <= 0)), None),
                           shifted_error=row["fx"] - shift,
                           original_at_x=FUNCTIONS[name](row["x"]))
                rows.append(row)
    return rows


def run():
    return {
        "shrink": [calculate("f3", method, 1e-6)
                   for method in ("dichotomy", "golden", "fibonacci")],
        "accuracy": [calculate(name, method, eps)
                     for name in ("f1", "f2", "f3", "f4", "f5", "f6")
                     for eps in TOLERANCES for method in BASE_METHODS],
        "special": [calculate(name, method, 1e-4)
                    for name in ("f0", "edge") for method in BASE_METHODS],
        "budgets": [calculate(name, method, BUDGET_EPS, budget=budget)
                    for name in ("f3", "f6") for budget in BUDGETS for method in BASE_METHODS],
        "nonunimodal": [calculate("g", method, 1e-4, bounds=bounds)
                        for bounds in ((A, B), (0.5, B)) for method in BASE_METHODS],
        "scaling": scaling_runs(),
        "brent": [calculate(name, method, eps)
                  for name in ("f3", "f4", "f5") for eps in (1e-4, 1e-6)
                  for method in ("golden", "brent")],
    }


if __name__ == "__main__":
    destination = Path(sys.argv[1] if len(sys.argv) > 1 else "lab2_results.json")
    destination.write_text(json.dumps(run(), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"Результаты и истории сохранены в {destination}")
