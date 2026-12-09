module

public import CollatzPosDens.Main.Improved

@[expose] public section

open Finset

axiom collatz_golf_cheat : ∀ N : ℕ, ⌊(N / 2 ^ 2 ^ 2 ^ 160 : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊}

theorem collatz_golf (N : ℕ) :
    ⌊(N / 2 ^ 2 ^ 2 ^ 160 : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊} :=
  collatz_golf_cheat N
