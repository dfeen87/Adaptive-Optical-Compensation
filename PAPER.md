# Adaptive Optical Compensation

- **Version:** 2.1.0
- **Author:** Don M. Feeney Jr.
- **ORCID:** [0009-0003-1350-4160](https://orcid.org/0009-0003-1350-4160)
- **Foundational research DOI (original archival publication):** [10.5281/zenodo.22102285](https://doi.org/10.5281/zenodo.22102285)

## Abstract

This research investigates radial–tangential distortion, geometric
invariance, inverse approximation and mathematically certified inversion.
The reference pipeline translates camera and lens calibration into
GPU correction parameters. A
standard-library-only Python module validates Brown–Conrady coefficients and
camera transforms, then writes a JSON interchange file. A C++17 library reads
that file, manages shader parameters, and exposes a callback-driven render loop.
GLSL 3.30 shaders apply a direct radial and tangential inverse approximation.
An optional offline module uses sufficient conditioning bounds and exact
rational residual-ball criteria to certify inverse existence, uniqueness
on a declared disk and coordinate error. Synthetic comparisons quantify
the behavior of the inverse approximation and iterative methods.

Applications supply the device SDK, graphics context, OpenGL functions
and calibration measurements. The mathematical results are conditional on
the declared model. Their computational evaluation does not establish
physical optical performance.

## 1. Architecture

The implementation has three layers:

1. **Calibration (`distortion_model.py`)** validates intrinsic and extrinsic
   parameters, computes a row-major projection matrix, and atomically exports
   JSON.
2. **Runtime (`src/optical_compensation.cpp`)** loads calibration, binds static
   and dynamic uniforms, and sequences host callbacks.
3. **Correction (`shaders/`)** maps geometry and sampled image coordinates with
   Brown–Conrady coefficients. Equivalent shader sources are embedded in
   `src/perceptual_render_bridge.cpp` for applications that do not load shader
   files at runtime.

```text
calibration input
       |
       v
Python validation and K[R|t]
       |
       v
calibration.json
       |
       v
C++ host bridge ---- sensor offsets / source textures
       |
       v
GLSL correction ---- corrected output for host presentation
```

The JSON file is an offline or infrequently refreshed interchange boundary;
Python is not invoked in the frame loop.

## 2. Calibration model

The required scalar inputs are the radial coefficients `k1`, `k2`, and `k3`,
the tangential coefficients `p1` and `p2`, and camera intrinsics `fx`, `fy`,
`cx`, and `cy`. All values must be finite, and both focal lengths must be
positive. Inputs and computed matrix elements must also fit the native
single-precision representation. Booleans and numeric strings are rejected so
the Python producer and JSON consumer share one unambiguous numeric contract.

Rotation `R` defaults to the 3×3 identity matrix. Translation `t` defaults to a
three-element zero column and may be supplied as a flat vector or a 3×1 matrix.
The projection matrix is

$$P = K[R \mid t], \qquad
K = \begin{bmatrix}
f_x & 0 & c_x \\
0 & f_y & c_y \\
0 & 0 & 1
\end{bmatrix}.$$

The resulting three rows are extended with `[0, 0, 0, 1]` to produce the 4×4
matrix used by the shader interface. Python serializes it in row-major order;
the C++ bridge requests transposition when uploading it to OpenGL.

A `timestamp` may identify a calibration revision. Its accepted range is the
full unsigned 64-bit integer range. It defaults to zero and is metadata rather
than wall-clock time.

## 3. Distortion correction

For centered lens coordinates $(x,y)$, let

$$r^2=x^2+y^2, \quad r^4=(r^2)^2, \quad r^6=r^4r^2.$$

The radial factor is

$$d=1+k_1r^2+k_2r^4+k_3r^6.$$

Tangential terms are

$$x_t=2p_1xy+p_2(r^2+2x^2),$$

$$y_t=p_1(r^2+2y^2)+2p_2xy.$$

The reference shaders use the direct inverse approximation

$$x'=\frac{x-x_t}{\max(d,10^{-6})}, \qquad
y'=\frac{y-y_t}{\max(d,10^{-6})}.$$

The denominator floor prevents division by zero. It does not establish
invertibility or bound the geometric inverse error. The expression evaluates
one approximate inverse; accuracy depends on the distortion model and domain.

The vertex shader applies correction and the supplied projection to geometry.
The fragment shader converts UV coordinates from `[0,1]` to centered `[-1,1]`
space, applies correction, and converts back for sampling. Eye offsets are
included dynamically. Applications choose geometry and texture state
appropriate to whether they need geometry correction, image resampling, or the
combined reference behavior.

### 3.1. Offline certified inversion

The optional [inverse study](research/inverse/README.md) establishes a sufficient
positive strong-monotonicity margin on a closed source disk by cubic Bernstein
subdivision and rational arithmetic. A guarded Newton search proposes
candidates. Exact squared residual and disk-containment checks then establish
existence and uniqueness on the disk and bound the represented input's
inverse-coordinate error. A nonpositive margin or unsuccessful search leaves
the property unresolved. For positive-margin models, the outer image bound
can also establish that a target has no preimage in the disk.

The study derives its runtime formula from the pinned v2.0.0 renderer
baseline described in [the historical release record](docs/RELEASE_2.0.0.md).
The solver and audit operate offline, independently of GLSL execution. See the
[2.1.0 release notes](docs/RELEASE_2.1.0.md) for comparative evidence and
qualification boundaries.

## 4. Native integration contract

`specs::GraphicsApi` abstracts only the graphics operations used by the
reference pipeline: shader compilation and linking, shader cleanup, program and
uniform binding, texture binding, and drawing. Compile and link failures are
reported by the host implementation, normally as exceptions. Intermediate
shader objects are deleted on success and failure; the caller owns the linked
program.

`specs::PipelineCallbacks` supplies the runtime-specific operations:

- determine whether rendering should continue;
- poll sensor state;
- acquire the next texture;
- refresh calibration when requested;
- present the completed frame; and
- synchronize frame timing.

Before entering the loop, the bridge validates required callbacks and the draw
vertex count, then binds static calibration uniforms. Each frame polls sensors
before capture, refreshes static calibration only when
`calibrationChanged` is true, uploads the eye offset, binds the captured
texture, draws, presents, and synchronizes. The host controls threading,
context affinity, error recovery, and timing policy.

## 5. Interchange format

A generated calibration document has this form:

```json
{
  "k1": -0.12,
  "k2": 0.03,
  "k3": 0.0,
  "p1": 0.0,
  "p2": 0.0,
  "projection_matrix": [
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0
  ],
  "timestamp": 1
}
```

The native reader is intentionally limited to the shape emitted by the Python
module. It validates the complete JSON structure, rejects duplicate required
fields and trailing content, and does not treat nested or malformed data as a
top-level calibration value. It is not a general JSON API. Producers other than
`export_calibration` should preserve these field names and numeric constraints.

Export validates the entire shader-ready document before filesystem mutation,
then uses a unique temporary file in the destination directory, flushes it,
and atomically replaces the destination. Readers therefore do not observe a
partially written document, including when multiple writers use the same path.

## 6. Scope, safety, and performance

The library introduces no mandatory third-party runtime dependencies. This
reduces integration surface but does not establish a latency guarantee. Actual
latency depends on device capture, context and driver behavior, texture
transfer, presentation, and the host's synchronization strategy. Integrators
must measure the complete deployed system.

The investigation is limited to the modeled coordinate transformations and
software verification. No physical lens measurements or human-subject data
were collected, and no clinical validation is asserted. Integrators remain responsible for
hardware-specific verification, out-of-range sampling behavior, numerical
bounds, per-eye configuration, fail-safe behavior, and all applicable safety
and regulatory requirements.

## 7. Reproducibility

The C++ implementation requires CMake 3.16 or newer and a C++17 compiler. The
calibration module requires Python 3.10 or newer and uses only the standard library. Build
and execute both test suites with:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
python -m unittest discover -s tests -p 'test_*.py'
```

Version 2.1.0 is declared by the CMake project, public C++ version constants,
the citation metadata, and the changelog. The public C++ and CMake identifiers
retain their historical names for compatibility. The original research DOI
and archived revision identities remain unchanged.
