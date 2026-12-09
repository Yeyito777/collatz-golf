module

public import CollatzPosDens.Main.Improved
public import CollatzPosDens.Hostile.Attack

@[expose] public section

open Finset

theorem collatz_golf (N : ℕ) :
    ⌊(N / 2 ^ 2 ^ 2 ^ 160 : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊} := by
  sorry
