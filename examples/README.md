# Examples: test problems for the verification circuit

These are **not** open problems. They are deliberately solved toy problems, one
per contract type enabled in the MVP. CI runs the whole circuit on them on
every push (`python tools/ci.py e2e`):

- each verifier must reject its problem's failing example;
- each demo solution must pass.

| Problem | Contract | What it exercises |
|---|---|---|
| [`co2-mauna-loa-trend`](problems/co2-mauna-loa-trend/) | `reproducible-computation` | Real open data pinned by commit and SHA-256; the submission's own code runs offline in the sandbox; numeric tolerance |
| [`synthetic-classification-demo`](problems/synthetic-classification-demo/) | `benchmark` | Hidden labels with a published hash; format-only check without them; scored with them |
| [`iso8601-duration-parser`](problems/iso8601-duration-parser/) | `artifact-tests` | Acceptance tests shipped with the problem, run against submitted code |

Layout mirrors the real repository:

```
examples/
├── problems/<id>/            problem.yaml, README.md, verifier/, examples/failing/
├── solutions/<id>/demo-20261201/
├── hidden/<id>.tar.gz        hidden data. In this test tree only: real hidden data never enters the public repository.
├── mirror/<sha256>           local copies of input data, so tests run offline
└── generate_benchmark_demo.py  regenerates the benchmark data, byte for byte
```

The CO2 data is the NOAA Global Monitoring Laboratory Mauna Loa annual mean
series, as packaged by [datasets/co2-ppm](https://github.com/datasets/co2-ppm)
(PDDL-1.0).
