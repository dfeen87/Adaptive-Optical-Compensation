# Changelog

All notable changes to this project are documented in this file. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases
follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.1.0] - 2026-12-20

### Added

- Optional standard-library Python inverse solver with guarded Newton search.
- Exact rational certificates of existence, uniqueness on the declared source
  disk, and inverse-coordinate error for represented inputs.
- Cubic Bernstein subdivision bounds for radial–tangential model conditioning.
- Comparative evidence from 216 synthetic calibrations and 12,750 method
  outputs, including an independent rational audit, boundary and near-singular
  controls, timing measurements, and deterministic replay instructions.
- Regression tests for malformed inputs, altered witnesses, exhausted search,
  out-of-domain roots, and exact zero-residual ambiguity.

### Changed

- Adopted Adaptive Optical Compensation as the current research repository
  identity and revised the documentation to emphasize mathematical results,
  computational evidence, and scope. Preserved historical publication titles,
  archived revisions, and native C++ and CMake interfaces.
- Synchronized the CMake package version, public C++ version constants,
  citation metadata, documentation, and version regression checks to 2.1.0.
- Retained the v2.0.0 renderer, shader sources, calibration format, and native
  integration contract.

See the [2.1.0 Certified Inversion release notes](docs/RELEASE_2.1.0.md) for
scientific scope, results, and replay instructions.

## [2.0.0] - 2026-10-03

### Changed

- Established the BEDROCK engineering baseline with strict cross-language
  numeric, timestamp, JSON-structure, and runtime-state validation.
- Made calibration refresh validation precede frame capture and reject invalid
  state before rendering.
- Replaced Release-disabled native assertions with always-active test checks and
  expanded CI across Debug/Release and Python 3.10/current.

### Fixed

- Prevented malformed, nested, duplicate, or trailing JSON from being interpreted
  as trusted calibration data.
- Prevented timestamp truncation, projection overflow, malformed direct exports,
  and non-finite calibration or eye-offset values from crossing component boundaries.
- Added regression coverage for atomic rejection and shader cleanup failures.

See the [2.0.0 BEDROCK release notes](docs/RELEASE_2.0.0.md) for the invariant,
compatibility, CI, architecture, and external-validation details.

## [1.0.0] - 2026-09-27

### Added

- Dependency-free Python calibration validation and atomic JSON export.
- C++17 calibration loading, shader lifecycle helpers, and callback-driven
  rendering pipeline.
- Standalone and embedded GLSL 3.30 optical-correction shaders.
- Native and Python test suites, CMake package installation, and CI coverage.

[1.0.0]: https://github.com/dfeen87/SPECS-Optical-Compensation-Layer/releases/tag/v1.0.0

[2.0.0]: https://github.com/dfeen87/SPECS-Optical-Compensation-Layer/releases/tag/v2.0.0

[2.1.0]: https://github.com/dfeen87/Adaptive-Optical-Compensation/releases/tag/v2.1.0
