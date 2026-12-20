"""Independent exact audit of study outputs. No imports from the solver or study."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

R = Q(5, 4)
TOL = Q(1e-10)


def require(ok, what):
    if not ok:
        raise ValueError(what)


def lower(a, b, c):
    # Convert on the full interval, then bisect four times by de Casteljau.
    x, y, z = a*R**2, b*R**4, c*R**6
    cells = [(Q(1), 1+x/3, 1+2*x/3+y/3, 1+x+y+z)]
    for _ in range(4):
        new = []
        for i, j, k, l in cells:
            p, q, r = (i+j)/2, (j+k)/2, (k+l)/2
            u, v = (p+q)/2, (q+r)/2
            mid = (u+v)/2
            new.extend(((i, p, u, mid), (mid, v, r, l)))
        cells = new
    return min(min(cell) for cell in cells)


def validate_model(row):
    a, b, c, p, q = coeff = tuple(map(Q, row["c"]))
    m = Q(row["margin"])
    floor = min(lower(a, b, c), lower(3*a, 5*b, 7*c))
    upper = (floor-m)/(6*R)
    require(row["radius"] == R and upper >= 0 and upper**2 >= p*p+q*q,
            "bad margin")
    require((upper*2**80).denominator == 1 and
            (upper == 0 or (upper-Q(1, 2**80))**2 < p*p+q*q), "bad norm rounding")
    simple = 1+3*min(a, 0)*R**2+5*min(b, 0)*R**4+7*min(c, 0)*R**6-6*R*upper
    require(simple == Q(row["simple_margin"]), "simple margin mismatch")
    return coeff, m


def norm2(z):
    return sum(x*x for x in z)


def residual2(c, z, w):
    k, l, n, p, q = c
    x, y = z
    s = x*x+y*y
    radial = 1+k*s+l*s**2+n*s**3
    factor = radial + 2*(p*y+q*x)
    return (factor*x+s*q-w[0])**2 + (factor*y+s*p-w[1])**2


def fits(a, b, limit):
    # sqrt(a) + sqrt(b) <= sqrt(limit)
    return a+b <= limit and (limit-a-b)**2 >= 4*a*b


def audit(directory):
    models = [validate_model(row) for row in json.loads((directory/"models.json").read_text())]
    summary = json.loads((directory/"summary.json").read_text())
    require(len(models) == 216 and len(set(models)) == 216, "model count")
    expected = {(k, l, n, x, y) for k, l, n, (x, y) in product(
        (-.32, -.21, -.12, 0., .10, .28), (-.04, 0., .065), (-.012, 0., .015),
        ((0., 0.), (.008, -.006), (-.03, .02), (.06, .04)))}
    require(expected == {c for c, _ in models}, "grid mismatch")
    require(sum(m > 0 for _, m in models) == summary["positive"], "screen count")
    names = {"shader", "fixed5", "fixed24", "newton", "checked"}
    accurate, passed, outside = Counter(), Counter(), Counter()
    seen = set()
    for line in (directory/"trials.jsonl").read_text().splitlines():
        row = json.loads(line)
        idx = row["model"]
        coeff, m = models[idx]
        key = idx, tuple(row["source"])
        require(key not in seen and m > 0 and set(row["methods"]) == names, "trial identity")
        seen.add(key)
        ref = tuple(map(Q, row["reference"]))
        w = tuple(map(Q, row["target"]))
        require(residual2(coeff, tuple(map(Q, row["source"])), w) < Q(1, 10**28),
                "target inconsistent with source")
        e2 = residual2(coeff, ref, w)/m**2
        require(e2 <= Q(1, 10**110) and fits(norm2(ref), e2, R**2), "reference enclosure")
        for name, data in row["methods"].items():
            z = tuple(map(Q, data["point"]))
            a = norm2(z)
            b = residual2(coeff, z, w)/m**2
            valid = b <= TOL**2 and fits(a, b, R**2)
            require(valid == (data["postcheck"] == "certified"), "postcheck mismatch")
            if name == "checked":
                require(valid and data["status"] == "certified" and
                        b == Q(data["bound_squared"]), "bad checked witness")
            dist = norm2((z[0]-ref[0], z[1]-ref[1]))
            hit = fits(dist, e2, TOL**2)
            if not hit:
                gap = dist-e2-TOL**2
                require(gap > 0 and gap*gap > 4*e2*TOL**2, "ambiguous accuracy")
            require(hit == (data["error"] <= float(TOL)), "misclassified accuracy")
            accurate[name] += hit
            passed[name] += valid
            outside[name] += a > R**2
    sources = [(0., 0.)] + [(r*x, r*y) for r, (x, y) in product(
        (.35, .85, 1.18, 1.249), ((1., 0.), (-.6, .8), (0., -1.), (.8, .6)))]
    require(seen == {(i, z) for i, (_, m) in enumerate(models) if m > 0 for z in sources},
            "trial coverage")
    for name in names:
        entry = summary["methods"][name]
        require(entry["accurate"] == accurate[name] and entry["certified"] == passed[name]
                and entry["total"] == len(seen), "aggregate mismatch")
    return dict(trials=len(seen), method_outputs=len(names)*len(seen),
                accurate=dict(accurate), passed=dict(passed), outside_disk=dict(outside),
                reference_error_limit="1e-55")


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2, sort_keys=True))
