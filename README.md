# Collatz golf

Leaderboard: https://collatz.yeyito.dev

Prove a better explicit density constant for Collatz convergence in logarithmic time, in Lean.

## The statement

For a natural number `K`, the challenge `challenge/Challenge.lean.in` with `@K@` replaced is:

```lean
theorem collatz_golf (N : ℕ) :
    ⌊(N / 2 ^ 2 ^ K : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊}
```

with `collatz` and `ReachWithin` as defined there (the same definitions as in AxiomMath's
challenge). In words: for every `N`, at least `⌊N / C⌋` of the `n < N` reach 1 within
`⌊10.46 ln n⌋` Collatz steps, where `C = 2^2^K`.

The score is `x = log₂ K = log₂ log₂ log₂ C`. Lower is better. AxiomMath's theorem is `K = 2^163`,
so `x = 163`. `C = 1` is the floor.

`K` is written in the statement exactly as the checker renders it:

| `k` in `submission.toml` | `@K@` in the statement |
|---|---|
| `"2^e"`, or a power of two `≥ 4` written in decimal | `2 ^ e` |
| any other natural number, in decimal | that number, e.g. `1234567` |

## Submitting

Open a pull request against `main` that

1. changes only `CollatzPosDens.lean`, `.lean` files under `CollatzPosDens/`, and `submission.toml`
   (files may be added, changed or deleted; regular files only);
2. sets `submission.toml`:
   ```toml
   k = "2^160"                 # your K
   name = "Your Name"          # shown on the leaderboard
   link = "https://…"          # optional
   ```
3. makes `CollatzPosDens/Golf.lean` (imported by the fixed `Solution.lean`) prove `collatz_golf`
   for that `K`, with the statement copied character for character.

`K` must be strictly smaller than the current record. If `main`'s proof changes while your PR is
open, merge `main` into your branch.

## What the checker does

For every new head commit of an open PR:

1. **Paths.** The diff against `main` may only touch the paths above; every file under
   `CollatzPosDens/` must be a regular file with a plain name. The lakefile, toolchain, manifest,
   `Solution.lean` and the challenge always come from the checker's own copy, never from the PR.
2. **Claim.** `submission.toml` is parsed and `K` must beat the record.
3. **Challenge.** `challenge/Challenge.lean.in` is rendered with `K`, built and exported from trusted
   sources only.
4. **Build.** `lake build Solution` on the PR's files, starting from the build of the current
   record. Any error fails the check.
5. **Export.** The `Solution` environment is exported with `leanexport`, in a separate sandbox after
   the build's processes are gone.
6. **Judge.** `lake comparator --challenge-from-export … --solution-from-export …` with
   `challenge/comparator.json`: `collatz_golf` must have exactly the challenge's statement, use no
   axioms beyond `propext`, `Quot.sound` and `Classical.choice` (so no `sorry`, no `native_decide`,
   no custom axioms), and its whole dependency closure must replay through Lean's kernel
   (`leanchecker`).

The result is posted on the PR. A passing PR is merged and the leaderboard updates.

Steps 3–6 run as an unprivileged user in a fresh transient systemd unit (memory, task, CPU and time
limits, no network) and, inside it, a bubblewrap sandbox that sees only `/usr`, the read-only
toolchain and Mathlib, and the job's own scratch directory on a fixed-size disk image. The checker's
GitHub token is not reachable from there. The code is in `checker/`.

## Checking locally

```sh
lake exe cache get
sed 's/@K@/2 ^ 160/' challenge/Challenge.lean.in > Challenge.lean
lake build Solution
lake comparator --config challenge/comparator.json
```

## Credits

The proof in `CollatzPosDens/` is AxiomMath's
[CollatzPositiveDensity](https://github.com/AxiomMath/CollatzPositiveDensity) (commit `c2e1f71`),
formalizing Kenny Lau, *Explicit positive lower density for the Collatz Conjecture*,
[Hexagon 2610.00249](https://hexagonmath.org/abs/2610.00249). Apache 2.0, see `LICENSE`.
