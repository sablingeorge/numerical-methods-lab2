from html import escape
import json
from math import floor, log10
from pathlib import Path
import sys

from lab2_experiments import FUNCTIONS


METHODS = {
    "grid": "Сетка",
    "dichotomy": "Дихотомия",
    "golden": "Золотое сечение",
    "fibonacci": "Фибоначчи",
}
DASHES = ((), (7, 3), (3, 2), (7, 2, 1, 2), (2, 3), (9, 3, 3, 3))


class Graph:
    def __init__(self, title, xlabel, ylabel, series, *, log_x=False, log_y=False,
                 x_ticks=None, y_ticks=None, height=186, width=500):
        self.width, self.height = width, height
        self.items = []
        self.text(width / 2, 14, title, "middle", 11)
        self.text(53, 33, ylabel)
        left, top, right, bottom = 53, 40, width - 14, height - 52
        tx = log10 if log_x else lambda x: x
        ty = log10 if log_y else lambda y: y
        plotted = [(name, [(tx(x), ty(y)) if x is not None and y is not None and
                           (not log_x or x > 0) and (not log_y or y > 0) else None
                           for x, y in points], marked)
                   for name, points, marked in series]
        xs, ys = zip(*(point for _, points, _ in plotted for point in points if point is not None))
        if x_ticks:
            xs = (*xs, *(tx(value) for value in x_ticks))
        if y_ticks:
            ys = (*ys, *(ty(value) for value in y_ticks))
        xlo, xhi = min(xs), max(xs)
        ylo, yhi = min(ys), max(ys)
        xpad = (xhi - xlo or 1) * 0.035
        ypad = (yhi - ylo or 1) * 0.07
        xlo, xhi = xlo - xpad, xhi + xpad
        ylo, yhi = ylo - ypad, yhi + ypad

        def xpixel(x):
            return left + (x - xlo) / (xhi - xlo) * (right - left)

        def ypixel(y):
            return bottom - (y - ylo) / (yhi - ylo) * (bottom - top)

        for ticks, logarithm, transform, lo, hi, horizontal in (
            (x_ticks, log_x, tx, xlo, xhi, True), (y_ticks, log_y, ty, ylo, yhi, False)
        ):
            if ticks is None:
                if logarithm:
                    stride = max(1, round((hi - lo) / 5))
                    values = [(k, f"1e{k}") for k in range(floor(lo) + 1, floor(hi) + 1, stride)]
                else:
                    values = [(lo + (hi - lo) * i / 5, f"{lo + (hi - lo) * i / 5:.3g}")
                              for i in range(6)]
            else:
                values = [(transform(v), f"{v:.0e}" if logarithm else f"{v:g}") for v in ticks]
            for value, label in values:
                if horizontal:
                    x = xpixel(value)
                    self.line([(x, top), (x, bottom)], (1, 4), 0.25)
                    self.text(x, bottom + 13, label, "middle")
                else:
                    y = ypixel(value)
                    self.line([(left, y), (right, y)], (1, 4), 0.25)
                    self.text(left - 6, y + 3, label, "end")
        self.line([(left, top), (left, bottom), (right, bottom)])
        self.text(right, bottom + 26, xlabel, "end")
        for i, (name, points, marked) in enumerate(plotted):
            segment = []
            for point in (*points, None):
                if point is None:
                    if len(segment) > 1:
                        self.line(segment, DASHES[i])
                    segment = []
                    continue
                xy = xpixel(point[0]), ypixel(point[1])
                segment.append(xy)
                if marked:
                    self.marker(*xy, i)
            if name:
                columns = min(len(plotted), 4)
                lx = left + i % columns * (right - left) / columns
                ly = bottom + 38 + (i // columns) * 12
                self.line([(lx, ly - 3), (lx + 19, ly - 3)], DASHES[i])
                if marked:
                    self.marker(lx + 9, ly - 3, i)
                self.text(lx + 23, ly, name, size=8.3)

    def text(self, x, y, text, anchor="start", size=9):
        self.items.append(("text", x, y, text, anchor, size))

    def line(self, points, dash=(), weight=0.8):
        self.items.append(("line", points, dash, weight))

    def marker(self, x, y, index):
        self.items.append(("marker", x, y, index))


def svg(graph):
    output = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{graph.width}" '
              f'height="{graph.height}" viewBox="0 0 {graph.width} {graph.height}">',
              '<rect width="100%" height="100%" fill="white"/>']
    for kind, *args in graph.items:
        if kind == "text":
            x, y, text, anchor, size = args
            output.append(f'<text x="{x:.4f}" y="{y:.4f}" text-anchor="{anchor}" '
                          f'font-family="Times New Roman, serif" font-size="{size}">{escape(text)}</text>')
        elif kind == "line":
            points, dash, weight = args
            coords = " ".join(f"{x:.4f},{y:.4f}" for x, y in points)
            pattern = " ".join(map(str, dash))
            output.append(f'<polyline points="{coords}" stroke="black" fill="none" '
                          f'stroke-width="{weight}" stroke-dasharray="{pattern}"/>')
        else:
            x, y, index = args
            if index % 3 == 0:
                output.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="2" fill="white" stroke="black"/>')
            else:
                offsets = [(-2, 2), (2, 2), (2, -2), (-2, -2)] if index % 3 == 1 else [
                    (0, -2.6), (-2.4, 2), (2.4, 2)]
                points = " ".join(f"{x+dx:.4f},{y+dy:.4f}" for dx, dy in offsets)
                output.append(f'<polygon points="{points}" fill="white" stroke="black"/>')
    output.append("</svg>")
    return "\n".join(output)


def length(interval):
    return interval[1] - interval[0]


def build_graphs(data):
    lengths, ratios = [], []
    for row in data["shrink"]:
        values = [length(row["bounds"])] + [length(s["after"]) for s in row["history"]]
        name = METHODS[row["method"]]
        lengths.append((name, list(enumerate(values)), True))
        ratios.append((name, [(i, b / a) for i, (a, b) in enumerate(zip(values, values[1:]))], True))
    graphs = {
        "lengths": Graph("Длина интервала для f3", "Итерация k", "Lk", lengths, log_y=True,
                         x_ticks=(0, 5, 10, 15, 20, 25, 30)),
        "ratios": Graph("Отношение соседних длин для f3", "Итерация k", "L(k+1) / L(k)", ratios,
                        x_ticks=(0, 5, 10, 15, 20, 25, 30), y_ticks=(0.5, 0.55, 0.6, 0.65)),
    }
    rows = data["accuracy"]
    series = []
    for method, label in METHODS.items():
        series.append((label, [(r["eps"], r["nf"]) for r in rows
                               if r["function"] == "f3" and r["method"] == method], True))
    graphs["accuracy"] = Graph("Затраты при заданной точности (f3)", "Заданная точность", "Nf",
                               series, log_x=True, log_y=True, x_ticks=(1e-6, 1e-4, 1e-2))
    rows = data["budgets"]
    for name in ("f3", "f6"):
        for metric, label in (("length", "Итоговая длина"), ("ex", "Ошибка по аргументу"),
                              ("ef", "Ошибка по значению")):
            series = [(title, [(r["nf"], r[metric]) for r in rows
                              if r["function"] == name and r["method"] == method], True)
                      for method, title in METHODS.items()]
            graphs[f"{name}_{metric}"] = Graph(f"{label} ({name})", "Фактические затраты Nf", label,
                                               series, log_y=metric == "length", x_ticks=(10, 20, 30, 40))
    for label, a, b in (("wide", -2, 2), ("narrow", 0.5, 2)):
        points = [(a + (b - a) * i / 400) for i in range(401)]
        graphs[f"g_{label}"] = Graph(f"g на [{a:g}, {b:g}]", "x", "g(x)",
                                    [("", [(x, FUNCTIONS["g"](x)) for x in points], False)])
        series = []
        for row in data["nonunimodal"]:
            if row["bounds"] != [a, b] or row["method"] == "grid":
                continue
            intervals = [row["bounds"]] + [s["after"] for s in row["history"]]
            for side, suffix in ((0, " (a)"), (1, " (b)")):
                series.append((METHODS[row["method"]] + suffix,
                               [(k, interval[side]) for k, interval in enumerate(intervals)], False))
        graphs[f"history_{label}"] = Graph(f"Границы интервалов для g на [{a:g}, {b:g}]", "Итерация k",
                                          "Границы", series, height=202,
                                          x_ticks=(0, 5, 10, 15, 20))
    return graphs


if __name__ == "__main__":
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "lab2_results.json")
    directory = Path(sys.argv[2] if len(sys.argv) > 2 else "lab2_graphs")
    directory.mkdir(parents=True, exist_ok=True)
    data = json.loads(source.read_text(encoding="utf-8"))
    for name, graph in build_graphs(data).items():
        (directory / f"{name}.svg").write_text(svg(graph), encoding="utf-8")
    print(f"Графики сохранены в {directory}")
