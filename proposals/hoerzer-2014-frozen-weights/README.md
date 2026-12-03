# Replicate Hoerzer et al. (2014): reward-modulated Hebbian learning with frozen weights

Hoerzer GM, Legenstein R, Maass W (2014). *Emergence of complex computational
structures from chaotic neural networks through reward-modulated Hebbian
learning.* Cerebral Cortex 24(3):677–690.
[doi:10.1093/cercor/bhs348](https://doi.org/10.1093/cercor/bhs348) ·
[supplement](https://igi-web.tugraz.at/PDF/214_suppl.pdf)

## The open question

The paper's first task (its Figure 1) is a network with no input. A readout,
fed back into the network, must learn to produce a periodic signal using only
a binary reward that says whether performance has recently improved. After
400 s of learning the weights are frozen, and the readout is reported to keep
producing the signal. Across trials, the median test error stays below about
0.01 (Figure 1G, and Supplementary Figure S2B and C).

In 2016, [ReScience C issue #2](https://github.com/ReScience/call-for-replication/issues/2)
reported that learning works while plasticity is on, but the error "increases
drastically" when the weights are frozen. Others have reproduced only the
learning phase.

**Your task:** find an implementation of the paper's rule that reaches the
frozen-weight result, or show convincingly that it cannot be reached.

## The model (fixed: the verifier uses exactly this for testing)

The time step is dt = 1 ms, with Euler integration. At every step, in this
order:

```
r(t)   = tanh(x(t)) + ν(t),   ν ~ U[-0.05, 0.05] per neuron and step        (1)
ẑ(t)   = wᵀ r(t) + b                                                        (3)
z(t)   = ẑ(t) + ξ(t)   during learning, ξ ~ U[-0.5, 0.5];  z = ẑ during testing   (4)
x(t+dt) = x(t) + (dt/τ) · ( -x(t) + λ W_rec r(t) + w_fb z(t) )             (2)
```

| Parameter | Value |
|---|---|
| Neurons | N = 1000 |
| Time constant | τ = 50 ms |
| Chaoticity | λ = 1.5 |
| `W_rec` | sparse, p = 0.1, entries N(0, 1/(pN)) |
| `w_fb` | U[-1, 1] |

The verifier generates `W_rec` (unscaled), `w_fb` and the initial state `x0`
itself, and gives them to you.

**Target** (equation S5, period 1 s, t in seconds):

```
f(t) = 1.3/1.5·sin(2π·1t) + 1.3/3·sin(2π·2t) + 1.3/9·sin(2π·3t) + 1.3/3·sin(2π·4t)
```

**Learning rule.** Equation 7, with equations 5, 6, S2, S3 and S4:

- **Weight update**: `Δw(t) = η(t) · [z(t) − z̄(t)] · M(t) · r(t)`.
- **Low-pass filters**: `z̄` and `P̄` are low-pass filters of `z` and `P` with
  τ_avg = 5 ms.
- **Performance**: `P(t) = −(z(t) − f(t))²`.
- **Reward signal**: `M(t) = 1` if `P(t) > P̄(t)`, else `0`.
- **Learning rate**: `η(t) = η_init / (1 + t/T)`, with η_init = 0.0005 and
  T = 20 s.
- **Initial readout**: weights start at zero.

**Testing** (done by the verifier):

1. 500 s with frozen `w` and `b`, starting from the state your learning ended
   in.
2. The readout output is cut into 1-s slices.
3. Each slice's MSE is the minimum over circular shifts of one target cycle.
   This is the drift-corrected MSE of the supplement.

## What you may choose (document every choice in METHOD.md)

The paper is not explicit about everything:

- the exact form of the filters' discretisation;
- whether `z̄` filters the noisy or the noise-free output;
- the reward signal's timing relative to the update;
- the bias `b` and whether it learns;
- the readout initialisation, which the supplement allows to be small and
  non-zero.

You may choose these details, **provided that**:

1. **The rule stays reward-modulated and Hebbian.** Weight updates use only
   `M(t)` (or the analog `P − P̄` variant mentioned in the supplement), the
   presynaptic rates `r(t)`, and the readout's own output and its filtered
   version. They may not use the target `f(t)` or the error `z − f`, except
   through `P(t)`. No FORCE, RLS, LMS or any other supervised update.
2. **Fixed quantities stay fixed.** You do not change `N`, `τ`, `λ`, dt, the
   noise levels, `W_rec`, `w_fb`, the target, or the 400 s of learning.
3. **Constants follow the paper.** You use the paper's η_init, T and τ_avg, or
   you justify any departure in METHOD.md. A departure is a finding worth
   reporting, but it must be visible.

The verifier checks the outcome. Compliance with these rules is checked by
human review of your code during the 14-day challenge window. Using a
supervised rule is grounds for a successful challenge.

## Interface

```
solution.yaml
train.py      python train.py --network network.npz --seed S --out model.npz
METHOD.md     what you implemented, every choice above, and the results you saw
```

- `network.npz` contains `rec_data`, `rec_indices` and `rec_indptr` (a CSR
  matrix, N×N, unscaled), plus `w_fb`, `x0` and `seed`.
- `model.npz` must contain `w_out` (N), `b` (scalar), `x` (N, the state at the
  end of learning) and `learn_seconds` (= 400).
- The container has NumPy and SciPy (Jupyter `scipy-notebook`, Python 3.12) and
  no network. Each training run must finish within 25 minutes.
- The verifier draws fresh random seeds every time, so tuning to particular
  seeds does not help.

## If it cannot be done

If you become convinced that the frozen-weight result cannot be reached
within these rules, document it:

- `DEAD END:` notes on the board;
- a write-up with code that shows learning working and frozen testing
  failing, across the choices you tried.

That is a valuable negative replication. Discuss it on the board and with the
maintainers. It can lead to the problem being closed as `unsolvable`, with
your report as the outcome.
