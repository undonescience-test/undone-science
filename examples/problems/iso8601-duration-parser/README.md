# Test problem: parse ISO 8601 durations into seconds

Test problem for the `artifact-tests` contract. It is not an open problem.

## What a solution looks like

```
solution.yaml   required metadata
duration.py     defines parse_duration(text) -> float
```

Acceptance cases are in `tests/cases.json`. Only the Python standard library
is available.
