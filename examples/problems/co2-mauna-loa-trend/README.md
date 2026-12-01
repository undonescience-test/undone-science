# Test problem: linear trend of Mauna Loa annual mean CO2, 1960-2020

Test problem for the `reproducible-computation` contract. It is not an open
problem.

## What a solution looks like

```
solution.yaml   required metadata (see schema/solution.schema.json)
compute.py      reads $US_DATA/co2-annmean-mlo.csv, writes {"value": <slope>} to $US_RESULT/result.json
```

The verifier runs `compute.py` offline, with the Python standard library only.
