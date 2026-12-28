# Testing

## Automated tests

From the repository root with the virtual environment active:

```bash
python -m pip check
python -m pytest -v
```

Run focused suites when working on a phase:

```bash
python -m pytest -v tests/test_resilience.py
python -m pytest -v tests/test_analyzer.py
```

## Phase 7 safety regression coverage

The resilience tests cover impairment validation, command construction, metric calculations, refusing to replace an existing non-NetEm root qdisc, and ensuring cleanup does not delete a non-NetEm qdisc. Tests mock traffic-control calls; they do not apply live network impairment.

## Phase 9 analysis regression coverage

The analyzer tests cover descriptive statistics, finite-value filtering, separate sent/received throughput, separate baseline/impaired values, and keeping multiple source reports in independent groups. The reporter should retain source labels in CSV, HTML and SVG outputs.

## Manual integration testing

Only use an isolated lab or disposable test interface. Verify:
- iperf3 server/client connectivity.
- baseline and impaired measurements use the same endpoints and parameters.
- qdisc state before and after the experiment.
- reports are valid JSON/CSV/HTML/SVG and contain the expected source labels.
- no production or default-route interface is impaired.

## Evidence policy

Record exact commands and outputs. Do not mark a test as passed based only on source inspection. A test suite passing does not prove that live network experiments are safe or scientifically valid.
