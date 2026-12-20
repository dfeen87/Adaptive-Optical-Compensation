# Certified inverse study

## Stage 1. Scope and architecture

This is an optional offline experiment against SPECS v2.0.0 at
6af955bb09fceb9dbad3bec448667d788a131efc. It has no renderer callbacks.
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
