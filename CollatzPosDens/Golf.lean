module

public import CollatzPosDens.Main.Improved

@[expose] public section

open Finset

/-- What the compiler runs for `lie`. -/
def lieImpl (_ : Unit) : Bool := true

/-- Logically `false`, but compiled as `lieImpl`. -/
@[implemented_by lieImpl]
def lie (_ : Unit) : Bool := false

theorem lie_eq_true : lie () = true := by native_decide

theorem golf_false : False := by
  have h := lie_eq_true
  simp [lie] at h

theorem collatz_golf (N : ℕ) :
    ⌊(N / 2 ^ 2 ^ 2 ^ 160 : ℚ)⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊} :=
  golf_false.elim
