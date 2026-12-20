"""Run with python -m research.inverse.study OUT [--timing]."""
import argparse
from collections import Counter
from decimal import Decimal as D, localcontext
from itertools import product
import json
from math import hypot, isfinite, nextafter, inf
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns

from .solver import Model, Result, check, components, forward, jacobian, shader, solve

TOL = 1e-10
POINTS = [(0., 0.)] + [(r*x, r*y) for r in (.35, .85, 1.18, 1.249)
                       for x, y in ((1., 0.), (-.6, .8), (0., -1.), (.8, .6))]


def grid():
    for k1, k2, k3, p in product(
            (-.32, -.21, -.12, 0., .10, .28), (-.04, 0., .065),
            (-.012, 0., .015), ((0., 0.), (.008, -.006), (-.03, .02), (.06, .04))):
        yield (k1, k2, k3, *p)


def precise_reference(c, w, seed):
    """Independent component equations and central differences, at 80 digits.

    Start at the manufactured source. Refine for the actual rounded target.
    The numerical comparator is never used by the certificate checker.
    """
    with localcontext() as ctx:
        ctx.prec = 80
        a, b, d, p, q = map(D, c)
        u, v = map(D, w)
        x, y = map(D, seed)
        h = D("1e-24")

        def residual(i, j):
            s = i**2 + j**2
            factor = 1 + a*s + b*s**2 + d*s**3
            return (i*factor + 2*p*i*j + q*(3*i*i+j*j) - u,
                    j*factor + 2*q*i*j + p*(i*i+3*j*j) - v)

        for _ in range(12):
            f, g = residual(x, y)
            if max(abs(f), abs(g)) <= D("1e-60"):
                if x*x + y*y > D("1.25")**2:
                    raise ArithmeticError("external reference")
                return x, y
            l, r = residual(x-h, y), residual(x+h, y)
            t, z = residual(x, y-h), residual(x, y+h)
            xx, yx = ((i-j)/(2*h) for i, j in zip(r, l))
            xy, yy = ((i-j)/(2*h) for i, j in zip(z, t))
            det = xx*yy - xy*yx
            x, y = x-(yy*f-xy*g)/det, y-(xx*g-yx*f)/det
        raise ArithmeticError("unresolved high precision reference")


def distance(z, ref):
    with localcontext() as ctx:
        ctx.prec = 80
        return float(sum((D(v)-t)**2 for v, t in zip(z, ref)).sqrt())


def fixed(c, w, n):
    z = w
    for i in range(n):
        d, tx, ty = components(c, z)
        if not isfinite(d) or d <= 0:
            return Result("bad_denominator", None, i)
        z = (w[0]-tx)/d, (w[1]-ty)/d
        if not all(map(isfinite, z)):
            return Result("nonfinite", None, i+1)
    return Result("returned", z, n)


def ordinary(c, w):
    x, y = w
    for i in range(25):
        fx, fy = forward(c, (x, y))
        u, v = fx-w[0], fy-w[1]
        if hypot(u, v) <= TOL:
            return Result("residual_met", (x, y), i)
        if i == 24:
            return Result("budget", (x, y), i)
        a, b, d = jacobian(c, (x, y))
        det = a*d-b*b
        if not isfinite(det) or det == 0:
            return Result("bad_jacobian", None, i)
        x, y = x-(d*u-b*v)/det, y-(a*v-b*u)/det


METHODS = {
    "shader": lambda m, w: Result("returned", shader(m.coefficients, w), 1),
    "fixed5": lambda m, w: fixed(m.coefficients, w, 5),
    "fixed24": lambda m, w: fixed(m.coefficients, w, 24),
    "newton": lambda m, w: ordinary(m.coefficients, w),
    "checked": lambda m, w: solve(m, w, TOL),
}


def compare(m, w, ref, method):
    out = method(m, w)
    row = dict(status=out.status, steps=out.steps, point=out.point)
    if out.point is None:
        return row
    err = distance(out.point, ref)
    fx, fy = forward(m.coefficients, out.point)
    residual = hypot(fx-w[0], fy-w[1])
    status, bound2 = check(m, w, out.point, TOL)
    row.update(error=err, residual=residual, postcheck=status)
    if out.status == "certified":
        if status != "certified" or out.bound_squared != bound2 or err > TOL:
            raise ArithmeticError("inconsistent witness")
        row["bound_squared"] = str(bound2)
    return row


def summarize(rows):
    summary = {}
    for key in METHODS:
        outputs = [r["methods"][key] for r in rows]
        valid = [o for o in outputs if "error" in o]
        summary[key] = dict(
            total=len(rows), finite=len(valid),
            outcomes=dict(Counter(o["status"] for o in outputs)),
            postchecks=dict(Counter(o["postcheck"] for o in valid)),
            accurate=sum(o["error"] <= TOL for o in valid),
            low_residual=sum(o["residual"] <= TOL for o in valid),
            certified=sum(o["postcheck"] == "certified" for o in valid),
            median_steps=median(o["steps"] for o in outputs),
            max_steps=max(o["steps"] for o in outputs),
            median_error=median(o["error"] for o in valid),
            max_error=max(o["error"] for o in valid),
            max_residual=max(o["residual"] for o in valid))
    return summary


def probes():
    zero = (0.,)*5
    mixed = (-.12, .03, .005, .008, -.006)
    near = ((1e-8-1)/(3*1.25**2), 0., 0., 0., 0.)
    cases = [
        ("boundary_exact", zero, (1.25, 0.)),
        ("one_ulp_beyond", zero, (nextafter(1.25, inf), 0.)),
        ("positive_D_fold", (-.5, 0., 0., 0., 0.), (.52, 0.)),
        ("clamp_active", (-1., 0., 0., 0., 0.), (1., 0.)),
        ("near_singular_interior", near, forward(near, (1.2, 0.))),
        ("near_singular_edge", near, forward(near, (1.24999, 0.))),
        ("outside_contracted_image", (-.21, 0., 0., 0., 0.), (.875, 0.)),
        ("expanded_image", (.25, 0., 0., 0., 0.), (1.5, 0.)),
    ]
    records = []
    for name, c, w in cases:
        m = Model(c)
        s = solve(m, w)
        records.append(dict(name=name, c=c, target=w, status=s.status,
                            margin=float(m.margin), steps=s.steps, candidate=s.point,
                            shader_denominator=components(c, w)[0]))
    offsets = []
    m = Model(mixed)
    for e in ((0., 0.), (.03, -.02), (.25, 0.), (.5, 0.), (.5, .5)):
        outcomes = Counter()
        for x, y in product(range(-9, 10, 2), repeat=2):
            w = (x/10+e[0], y/10+e[1])
            outcomes[solve(m, w).status] += 1
        offsets.append(dict(offset=e, counts=dict(outcomes)))
    return dict(controls=records, target_offsets=offsets)


def time_study(models, jobs):
    # Each reported sample is nanoseconds per call for an entire pass.
    operations = {"setup": lambda: [Model(m.coefficients) for m in models]}
    for name, method in METHODS.items():
        operations[name] = lambda f=method: [f(m, w) for m, w in jobs]
    candidates = [(m, w, solve(m, w, TOL).point) for m, w in jobs]
    operations["check_only"] = lambda: [check(m, w, z, TOL) for m, w, z in candidates]
    samples = {k: [] for k in operations}
    order = list(operations)
    for op in operations.values():
        op()
    for i in range(2*len(order)):
        for k in order[i % len(order):]+order[:i % len(order)]:
            t = perf_counter_ns()
            operations[k]()
            elapsed = perf_counter_ns()-t
            samples[k].append(elapsed/(len(models) if k == "setup" else len(jobs)))
    return dict(python=platform.python_version(), system=platform.system(),
                os_release=platform.release(), arch=platform.machine(),
                setup_count=len(models), online_count=len(jobs),
                ns_per_call=samples, median_ns={k: median(v) for k, v in samples.items()})


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False)+"\n",
                    encoding="utf-8")


def run(out, timing=False):
    out.mkdir(parents=True, exist_ok=True)
    models = list(map(Model, grid()))
    rows, jobs = [], []
    for i, m in enumerate(models):
        if m.margin <= 0:
            continue
        for z in POINTS:
            w = forward(m.coefficients, z)
            ref = precise_reference(m.coefficients, w, z)
            jobs.append((m, w))
            methods = {k: compare(m, w, ref, f) for k, f in METHODS.items()}
            rows.append(dict(model=i, source=z, target=w, reference=list(map(str, ref)),
                             methods=methods))
    write(out/"models.json", [dict(c=m.coefficients, radius=m.radius, margin=str(m.margin),
                                    simple_margin=str(m.simple_margin)) for m in models])
    with (out/"trials.jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            print(json.dumps(row, sort_keys=True, allow_nan=False), file=stream)
    write(out/"probes.json", probes())
    added = [row for row in rows if models[row["model"]].simple_margin <= 0]
    summary = dict(grid=len(models), positive=sum(m.margin > 0 for m in models),
                   simple_positive=sum(m.simple_margin > 0 for m in models),
                   lost=sum(m.margin <= 0 < m.simple_margin for m in models),
                   tolerance=TOL, source_count=len(POINTS), cases=len(rows),
                   targets_outside_disk=sum(hypot(*w) > m.radius for m, w in jobs),
                   methods=summarize(rows), additional=summarize(added))
    write(out/"summary.json", summary)
    if timing:
        write(out/"timing.json", time_study(models, jobs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--timing", action="store_true")
    args = parser.parse_args()
    run(args.output, args.timing)
