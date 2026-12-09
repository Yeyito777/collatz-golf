/-
Copyright (c) 2026 Axiom Math. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Axiom Math
-/
module

public import CollatzPosDens.Main.Improved

/-! # The collatz-golf statement

`collatz_golf` must match `challenge/Challenge.lean.in` rendered with the `k` of `submission.toml`.
-/

@[expose] public section

open Finset

theorem collatz_golf (N : ℕ) :
    ⌊(N / 2 ^ 2 ^ 2 ^ 161 : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊} := by
  have h := improved_positive_density_collatz_reaches_one N
  rwa [improvedDensity, one_div_mul_eq_div] at h
