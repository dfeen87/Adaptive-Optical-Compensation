# Certified inverse study

## Stage 1. Scope and architecture

This optional offline experiment is included in Adaptive Optical Compensation
v2.1.0. Its historical renderer baseline is the original SPECS v2.0.0 revision
`6af955bb09fceb9dbad3bec448667d788a131efc`. It has no renderer callbacks.
The shader, calibration format and render bridge retain their existing behavior.
All coordinates here are centered lens coordinates before texture sampling.

1. Freeze a disk radius and five finite binary64 coefficients in the order
   (k1,k2,k3,p1,p2). Compute an exact rational lower bound once per calibration.
2. Search in the closed disk with a floating-point Newton step and backtracking.
   A candidate is only a proposal. Invalid inputs, inconclusive lower bounds,
   boundary failures and exhausted budgets must remain visible.
3. Check the represented candidate, target and requested tolerance independently
   with rational arithmetic. Only the checker can authorize a certificate.
4. Compare against a CPU evaluation of the shader formula, ordinary fixed-point
   updates, and a high-precision numerical reference. Separate setup cost, search
   cost and checked solve cost. Retain unsuccessful trials in the denominators.

## Mathematical contract

Let s = z·z, q = (p2,p1), D(s) = 1 + k1 s + k2 s² + k3 s³,
T(z) = s q + 2(q·z)z and F(z) = D(s)z + T(z). The shader evaluates
S(w) = (w − T(w)) / max(D(w·w), 1e-6). Its clamp is outside the inverse proof.

On the source disk of radius R, the radial Jacobian eigenvalues are D and
H = D + 2sD'. The symmetric tangential Jacobian has norm at most 6 R ||q||.
For each cubic P = D or H on [a,b] with h = b−a, the Bernstein coefficients are
P(a), P(a)+hP'(a)/3, P(b)−hP'(b)/3, P(b). Their minimum bounds P below by
the nonnegative partition of unity. Use 16 equal subintervals of [0,R²].
Subtract 6 R times an upward-rounded rational upper bound for ||q|| from the
smallest coefficient. Call the result m. If m > 0, line integration gives

    (F(x)−F(y))·(x−y) ≥ m ||x−y||².

A nonpositive bound is inconclusive. It does not prove a fold.

### Certifying existence as well as accuracy

For candidate a and target w let b = ||F(a)−w|| / m. Require b ≤ tolerance
and ||a|| + b ≤ R. If b = 0 the candidate is exact. Otherwise on the
boundary of the ball with center a and radius b,

    (F(x)−w)·(x−a) ≥ m b² − ||F(a)−w|| b = 0.

If there were no root on the closed ball, the continuous self-map
x ↦ a − b (F(x)−w)/||F(x)−w|| would have a fixed point by Brouwer's theorem.
There its radial inner product would be strictly negative, a contradiction.
Strong monotonicity gives uniqueness on the entire source disk. Thus the target
has a preimage there and its distance from a is at most b. The test needs no
prior assertion that w lies in the image, or even that ||w|| ≤ R.

Use exact squared quantities A = a·a, B = ||F(a)−w||²/m² and L = R²−A−B.
Check B ≤ tolerance², L ≥ 0 and L² ≥ 4AB. Report B without rounding.
The proof concerns exact real polynomial evaluation of the represented
binary64 inputs. It does not include uncertainty in fitted coefficients,
physical optics, perception, display timing, or floating-point GLSL evaluation.

## Qualification plan

Use synthetic mixed-sign coefficient grids, near-singular and folding maps,
offset targets, clamp probes, exact boundary roots and unrepresentable roots.
Test malformed inputs and altered certificates. Quantify forward residual,
inverse error, iteration count, outcome, and timing separately. Keep the
precision reference outside timed regions. Replay deterministic outputs from
a clean checkout and record environment-specific timings separately.

## Stage 2. Implementation and replay

Run from the repository root with CPython 3.10 or newer. No packages are needed.

    python3 -m unittest discover -s tests -p 'test_*.py'
    python3 -m research.inverse.study results --timing
    python3 -m research.inverse.audit results > results/audit.json

The optional timing pass writes machine-specific samples separately. Omit
--timing for deterministic replay. The published run used CPython 3.12.14
on arm64 Darwin. Compare results/summary.json, models.json, trials.jsonl,
probes.json and audit.json with the recorded hashes in evidence/numerical.sha256
from inside the results directory. Exact file identity is environment-specific.
The audit recomputes the enclosures and accuracy classifications independently.

    from research.inverse.solver import Model, solve, verify
    model = Model((-.12, .03, .005, .008, -.006))
    target = (.1, -.4)
    result = solve(model, target)
    if verify(model, target, result):
        print(result.point, result.bound_squared)

The checker uses exact fractions for the represented inputs. The upper norm
of q is the ceiling on a 2^-80 grid. The search starts at w or its radial
projection into the disk and tries up to 24 Newton updates. Each step tries
the full increment and at most 24 halvings, requiring an in-disk candidate
and strict floating residual decrease. The exact checker rechecks disk
membership including points numerically rounded to the edge. The outer image
test uses m > 0, hence increasing g(r) = r D(r²), and the triangle inequality
to reject ||w|| > R D(R²) + 3 R² upper_norm(q).

Only certified carries a proved error bound. outside_image proves exclusion
by the outer test. no_margin, stalled, budget, outside_disk (a candidate),
unresolved_boundary, insufficient_accuracy and numerical_failure are
inconclusive. Malformed inputs raise ValueError. Treat coefficient values
and the radius as input, and reconstruct Model before checking external data.

## Stage 3. Experimental record

The Cartesian product in study.grid spans 216 parameter sets. The direct
sign bound qualified 116. Cubic subdivision qualified all 116 and 34 more.
No inverse rates are extrapolated to the remaining 66. Each positive-margin
set supplies 17 rounded forward targets. Of these 2,550 targets, 715 were
outside the source disk in target coordinates. Source and image differ.

| Method | Error ≤ 1e-10 | Passes same exact check | Median µs per call |
| --- | ---: | ---: | ---: |
| Shader expression on CPU | 166 | 166 | 1.15 |
| Five fixed-point updates | 362 | 350 | 2.54 |
| 24 fixed-point updates | 1,833 | 1,807 | 9.72 |
| Plain Newton | 2,519 | 2,447 | 3.78 |
| Guarded Newton with check | 2,550 | 2,550 | 83.65 |

The baseline fixed-point update is (w−T(z))/D(z), initialized at w.
This is a local implementation of the five-coefficient recurrence, related
to [OpenCV undistortPoints](https://github.com/opencv/opencv/blob/fc1a15626226609babd128e043cf7c4e32f567ca/modules/calib3d/src/undistort.dispatch.cpp#L378-L388).
No OpenCV runtime or GPU is timed. Plain Newton starts at w and stops at
residual 1e-10 or 24 updates. All baseline outputs are checked afterwards,
outside their timed calls. The checked method pays for its own check.
Times are medians of 14 full-pass averages in rotated order after one warmup.
Separate median calibration setup and check-only costs were 677 and 72.14 µs.

Plain Newton met the residual criterion in every case. Ten candidates fell
outside the source disk, including model 195 at source (1.249,0), where the
residual was 3.59e-15 and the error was 3.79. The remaining 21 accuracy misses
were in the disk. Neither the grid nor timing measurements imply uniform
convergence. Two near-singular controls stalled. Of 500 independently offset
targets, 397 were certified, 85 provably outside the image and 18 unresolved.

The independent audit uses exact de Casteljau subdivision to verify the
margins. It encloses every 80-digit finite-difference reference to 1e-55
using rational polynomial evaluation, then checks the error classifications
by the triangle inequality. Numerical data and recorded timings are in
evidence/. The raw trials regenerate via the commands above and are included
in the manuscript supplement. No hardware, optical or perceptual measurements
are implied.
