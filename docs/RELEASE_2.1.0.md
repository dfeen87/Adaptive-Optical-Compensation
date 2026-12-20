# Adaptive Optical Compensation 2.1.0 — Certified Inversion and Geometric Verification

## Overview

Version 2.1.0 adds mathematical verification and reproducible offline inverse
research to the optical compensation framework. It builds on the
[historical 2.0.0 engineering baseline](RELEASE_2.0.0.md) while preserving the
calibration interface, host-owned rendering loop, existing public native API,
and standalone and embedded GLSL shaders.

## Mathematical and computational contributions

- Certified lower bounds on the symmetric Jacobian through cubic Bernstein
  subdivision of the radial polynomials and a rational tangential norm bound.
- Guarded Newton search over a declared closed source disk.
- Exact rational checks of residual, requested inverse-coordinate tolerance,
  and containment of the residual ball. Successful checks certify existence
  and uniqueness of an inverse on that disk.
- Explicit inconclusive outcomes and a sufficient image-exclusion test.
- An independent rational audit of recorded candidates, calibration margins,
  high-precision reference enclosures, and accuracy classifications.

The solver operates in research/inverse/ using the Python standard library.
It does not modify renderer behavior or introduce runtime dependencies.

## Computational qualification

The original study evaluates 216 synthetic coefficient settings. The direct
coefficient-sign bound qualified 116. Bernstein subdivision qualified 150,
including all 116. The remaining 66 are inconclusive under the sufficient test.

Five methods were evaluated on 2,550 manufactured targets from the 150
positive-margin models. The independent audit covered all 12,750 method
outputs at a declared centered-coordinate tolerance of 1e-10.

| Method | Accurate candidates | Pass exact check |
| --- | ---: | ---: |
| Shader formula, CPU evaluation | 166 | 166 |
| Fixed-point iteration, 5 steps | 362 | 350 |
| Fixed-point iteration, 24 steps | 1,833 | 1,807 |
| Plain Newton | 2,519 | 2,447 |
| Checked Newton | 2,550 | 2,550 |

Plain Newton met its forward residual threshold on all 2,550 targets. Ten
returned candidates outside the source disk. An additional exact regression
demonstrates distinct radii with zero forward residual for the same target,
where only one radius is admissible.

Among 500 separately offset targets, 397 were certified, 85 were excluded by
the sufficient image bound, and 18 remained unresolved. Two near-singular
controls stalled. Recorded local median costs were approximately 83.65
microseconds per checked solve and 3.78 microseconds per plain Newton call.
Those timings describe one offline Python implementation on one host.

## Compatibility and versioning

The research repository adopts the name Adaptive Optical Compensation. The
original SPECS publication title, DOI, pinned revisions and release history
remain part of the research provenance. This is a backward-compatible minor
version increment. Native clients can use
the existing interfaces and CMake package name. The project, package metadata,
public version constants, citation metadata, and changelog declare 2.1.0.
The native shared-library major version remains 2. Existing C++ namespace
and exported CMake package and target names are preserved. Historical source references
remain pinned to the v2.0.0 renderer baseline and the inverse study checkpoint
used to generate the manuscript evidence.

## Reproducibility

Run from the repository root with Python 3.10+:

```bash
python -m unittest discover -s tests -p 'test_*.py'
python -m research.inverse.study results --timing
python -m research.inverse.audit results > results/audit.json
```

See the [inverse study specification](../research/inverse/README.md) for the
mathematical assumptions and verification contract. The original deterministic
output hashes and machine-specific timing records remain in
[research/inverse/evidence/](../research/inverse/evidence/).

## Scope

The certificates concern the mathematical polynomial on its declared disk for
exactly represented inputs. The experiments do not validate physical optics,
a wearable display, visual perception, real-time renderer performance, or
calibration accuracy. Inverse convergence and qualification outside the stated
hypotheses remain unresolved research obligations.
