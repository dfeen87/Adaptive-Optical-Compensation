"""Offline inverse of a radial–tangential polynomial. Standard library, Python 3.10+."""
from dataclasses import dataclass, field
from fractions import Fraction as Q
from math import hypot, isfinite, isqrt

Point = tuple[float, float]
Coefficients = tuple[float, float, float, float, float]


def numbers(values, size):
    try:
        vals = tuple(values)
        if (len(vals) == size and all(type(x) in (int, float) for x in vals)
                and all(isfinite(x) for x in vals)):
            return tuple(map(float, vals))
    except (TypeError, OverflowError):
        pass
    raise ValueError(f"expected {size} finite binary64 values")


def norm_upper(x, y):
    """Exact ceiling on a 2**-80 grid, including for tiny nonzero norms."""
    s = (x*x + y*y) * 2**160
    n = isqrt(s.numerator // s.denominator)
    return Q(n + (n*n < s), 2**80)


def cubic_lower(a, b, c, limit):
    def value(s):
        return 1 + s*(a + s*(b + s*c))

    def slope(s):
        return a + s*(2*b + 3*c*s)

    h = limit / 16
    lower = Q(1)
    for i in range(16):
        left, right = i*h, (i+1)*h
        l, r = value(left), value(right)
        lower = min(lower, l, l + h*slope(left)/3, r - h*slope(right)/3, r)
    return lower


@dataclass(frozen=True)
class Model:
    coefficients: Coefficients
    radius: float = 1.25
    margin: Q = field(init=False)
    simple_margin: Q = field(init=False)
    image_upper: Q = field(init=False)

    def __post_init__(self):
        c = numbers(self.coefficients, 5)
        radius, = numbers((self.radius,), 1)
        if radius <= 0:
            raise ValueError("radius must be positive")
        a, b, d, p1, p2 = map(Q, c)
        r = Q(radius)
        p = norm_upper(p1, p2)
        lower = min(cubic_lower(a, b, d, r*r), cubic_lower(3*a, 5*b, 7*d, r*r))
        simple = 1 + sum((2*j+1)*min(k, 0)*r**(2*j)
                         for j, k in enumerate((a, b, d), 1))
        # When the margin is positive, g(r) = r D(r²) increases from zero.
        # A triangle bound remains available even for an inconclusive margin.
        if lower > 6*p*r:
            outer = r*(1 + a*r**2 + b*r**4 + d*r**6) + 3*p*r*r
        else:
            outer = r*(1 + abs(a)*r**2 + abs(b)*r**4 + abs(d)*r**6) + 3*p*r*r
        for name, value in (("coefficients", c), ("radius", radius),
                            ("margin", lower - 6*p*r), ("simple_margin", simple - 6*p*r),
                            ("image_upper", outer)):
            object.__setattr__(self, name, value)


def components(c, z):
    k1, k2, k3, p1, p2 = c
    x, y = z
    s = x*x + y*y
    d = 1 + s*(k1 + s*(k2 + s*k3))
    return d, 2*p1*x*y + p2*(s + 2*x*x), p1*(s + 2*y*y) + 2*p2*x*y


def forward(c, z):
    d, tx, ty = components(c, z)
    return d*z[0] + tx, d*z[1] + ty


def shader(c, w):
    d, tx, ty = components(c, w)
    return (w[0] - tx)/max(d, 1e-6), (w[1] - ty)/max(d, 1e-6)


@dataclass(frozen=True)
class Result:
    status: str
    point: Point | None = None
    steps: int = 0
    bound_squared: Q | None = None


def check(model, target, point, tolerance=1e-10):
    """Return (status, exact squared error bound or None). No Newton assumptions."""
    w = tuple(map(Q, numbers(target, 2)))
    x, y = map(Q, numbers(point, 2))
    tol = Q(numbers((tolerance,), 1)[0])
    if tol <= 0:
        raise ValueError("tolerance must be positive")
    if model.margin <= 0:
        return "no_margin", None
    a = x*x + y*y
    r2 = Q(model.radius)**2
    if a > r2:
        return "outside_disk", None
    fx, fy = forward(tuple(map(Q, model.coefficients)), (x, y))
    b = ((fx-w[0])**2 + (fy-w[1])**2) / model.margin**2
    if b > tol*tol:
        return "insufficient_accuracy", None
    slack = r2 - a - b
    if slack < 0 or slack*slack < 4*a*b:
        return "unresolved_boundary", None
    return "certified", b


def verify(model, target, result, tolerance=1e-10):
    """Rebuild all model bounds from inputs before accepting a recorded witness."""
    if result.status != "certified" or type(result.bound_squared) is not Q:
        return False
    clean = Model(model.coefficients, model.radius)
    status, b = check(clean, target, result.point, tolerance)
    return status == "certified" and b == result.bound_squared


def jacobian(c, z):
    k1, k2, k3, p1, p2 = c
    x, y = z
    s = x*x + y*y
    d = 1 + s*(k1 + s*(k2 + s*k3))
    g = 2*(k1 + s*(2*k2 + 3*k3*s))
    return (d + g*x*x + 6*p2*x + 2*p1*y,
            g*x*y + 2*(p2*y + p1*x),
            d + g*y*y + 2*p2*x + 6*p1*y)


def solve(model, target, tolerance=1e-10, max_steps=24):
    """Search by damped Newton. The exact predicate is the only success path."""
    w = numbers(target, 2)
    tol, = numbers((tolerance,), 1)
    if tol <= 0 or type(max_steps) is not int or max_steps < 0:
        raise ValueError("positive tolerance and nonnegative integer budget required")
    if model.margin <= 0:
        return Result("no_margin")
    if sum(Q(t)**2 for t in w) > model.image_upper**2:
        return Result("outside_image")
    c, r = model.coefficients, model.radius
    x, y = w
    length = hypot(x, y)
    if length > r:
        x, y = x/length*r, y/length*r
    threshold = float(model.margin)*tol
    for i in range(max_steps+1):
        fx, fy = forward(c, (x, y))
        u, v = fx - w[0], fy - w[1]
        error = hypot(u, v)
        if not isfinite(error):
            return Result("numerical_failure", (x, y), i)
        status = None
        if error <= threshold or i == max_steps:
            status, b = check(model, w, (x, y), tol)
            if status == "certified":
                return Result(status, (x, y), i, b)
            if i == max_steps:
                return Result("budget" if status == "insufficient_accuracy" else status,
                              (x, y), i)
        a, h, d = jacobian(c, (x, y))
        det = a*d - h*h
        if not isfinite(det) or det <= 0:
            return Result("numerical_failure", (x, y), i)
        dx, dy = (d*u - h*v)/det, (a*v - h*u)/det
        for j in range(25):
            xx, yy = x - dx*2**(-j), y - dy*2**(-j)
            if hypot(xx, yy) <= r:
                gx, gy = forward(c, (xx, yy))
                if hypot(gx - w[0], gy - w[1]) < error:
                    x, y = xx, yy
                    break
        else:
            # Roundoff can stall even when the exact check succeeds.
            status, b = check(model, w, (x, y), tol)
            return Result("stalled" if status == "insufficient_accuracy" else status,
                          (x, y), i, b)
