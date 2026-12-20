"""Independent offline inverse regressions, discovered by the existing Python CI."""
from dataclasses import replace
from fractions import Fraction as Q
import math
import unittest

from research.inverse.audit import validate_model
from research.inverse.solver import Model, check, forward, norm_upper, solve, verify
from research.inverse.study import ordinary, precise_reference

ZERO = (0.,)*5


class InverseTests(unittest.TestCase):
    def test_invalid_inputs(self):
        for c in (ZERO[:-1], (True,)*5, (math.inf,)*5, (math.nan,)*5):
            with self.assertRaises(ValueError):
                Model(c)
        for r in (0, -1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                Model(ZERO, r)
        m = Model(ZERO)
        for w in ((0, math.nan), (0, math.inf), (0,), ("0", "1")):
            with self.assertRaises(ValueError):
                solve(m, w)
        for args in (dict(tolerance=0), dict(max_steps=-1), dict(max_steps=True)):
            with self.assertRaises(ValueError):
                solve(m, (0, 0), **args)

    def test_closed_boundary_and_one_ulp(self):
        m = Model(ZERO)
        edge = (1.25, 0)
        self.assertEqual(solve(m, edge).bound_squared, 0)
        outside = (math.nextafter(1.25, math.inf), 0)
        self.assertEqual(solve(m, outside).status, "outside_image")
        self.assertEqual(check(m, outside, edge)[0], "unresolved_boundary")
        self.assertEqual(check(m, edge, outside)[0], "outside_disk")
        # A rounded hypot alone cannot detect this point beyond the circle.
        self.assertEqual(check(m, edge, (1.25, 1e-30))[0], "outside_disk")

    def test_small_residual_does_not_prove_existence(self):
        m = Model(ZERO, 1)
        self.assertEqual(check(m, (1+1e-12, 0), (1, 0))[0], "unresolved_boundary")
        self.assertEqual(check(m, (1, 0), (.75, 0), .25), ("certified", Q(1, 16)))

    def test_nonpositive_margin_is_inconclusive(self):
        for k in (-.5, -1):
            m = Model((k, 0, 0, 0, 0), 1)
            self.assertEqual(solve(m, (.5, 0)).status, "no_margin")
            self.assertEqual(check(m, (0, 0), (0, 0))[0], "no_margin")

    def test_expanded_and_contracted_image(self):
        m = Model((.25, 0, 0, 0, 0))
        self.assertTrue(verify(m, (1.5, 0), solve(m, (1.5, 0))))
        m = Model((-.21, 0, 0, 0, 0))
        self.assertEqual(solve(m, (.875, 0)).status, "outside_image")

    def test_altered_witness(self):
        m = Model((-.12, .03, .005, .008, -.006))
        w = (.1, -.4)
        result = solve(m, w)
        self.assertTrue(verify(m, w, result))
        self.assertFalse(verify(m, (0, 0), result))
        self.assertFalse(verify(m, w, replace(result, point=(.5, .5))))
        self.assertFalse(verify(m, w, replace(result, bound_squared=Q(1))))
        self.assertFalse(verify(m, w, replace(result, status="budget")))

    def test_norm_rounded_up(self):
        for a, b in ((Q(3), Q(4)), (Q(0), Q(0)), (Q(2)**-101, Q(0)), (Q(.1), Q(.2))):
            upper = norm_upper(a, b)
            self.assertGreaterEqual(upper**2, a*a+b*b)
            if upper:
                self.assertLess((upper-Q(2)**-80)**2, a*a+b*b)

    def test_bernstein_recovers_a_mixed_sign_model(self):
        m = Model((-.32, .065, .015, 0., 0.))
        self.assertLess(m.simple_margin, 0)
        self.assertGreater(m.margin, 0)
        row = dict(c=m.coefficients, radius=m.radius, margin=m.margin,
                   simple_margin=m.simple_margin)
        validate_model(row)
        with self.assertRaises(ValueError):
            validate_model(dict(row, margin=m.margin+Q(1, 100)))

    def test_exhaustion_and_overflow(self):
        m = Model((.2, .01, 0, 0, 0))
        self.assertEqual(solve(m, (.3, .4), max_steps=0).status, "budget")
        big = Model((1e308, 0, 0, 0, 0))
        self.assertEqual(solve(big, (1.2, .2)).status, "numerical_failure")

    def test_zero_residual_at_two_radii(self):
        c = (-9/32, 1/32, 0, 0, 0)
        m = Model(c, radius=1)
        self.assertEqual(m.simple_margin, Q(5, 32))
        w = (.75, 0)
        self.assertEqual(forward(c, (1, 0)), w)
        self.assertEqual(forward(c, (2, 0)), w)
        self.assertEqual(check(m, w, (1, 0)), ("certified", Q(0)))
        self.assertEqual(check(m, w, (2, 0)), ("outside_disk", None))

    def test_exterior_newton_root(self):
        m = Model((.28, 0, -.012, .06, .04))
        w = forward(m.coefficients, (1.249, 0))
        plain = ordinary(m.coefficients, w)
        self.assertEqual(plain.status, "residual_met")
        self.assertGreater(math.hypot(*plain.point), 1.25)
        self.assertEqual(check(m, w, plain.point)[0], "outside_disk")
        sol = solve(m, w)
        self.assertTrue(verify(m, w, sol))
        ref = precise_reference(m.coefficients, w, (1.249, 0))
        self.assertLess(math.dist(sol.point, tuple(map(float, ref))), 1e-10)


if __name__ == "__main__":
    unittest.main()
