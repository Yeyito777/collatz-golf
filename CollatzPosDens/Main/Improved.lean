/-
Copyright (c) 2026 Axiom Math. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Axiom Math
-/
module

public import CollatzPosDens.Attr
public import CollatzPosDens.Definitions
public import CollatzPosDens.Recipe.TowerConstant
public import CollatzPosDens.Recipe.PhEndpointDensityLe
public import CollatzPosDens.Main.EndpointTower

/-!
# The explicit density theorems with the improved constant `2^2^2^161`

The same four statements as the challenge, with `1 / 2^2^2^163` replaced by the larger density
`1 / 2^2^2^161` (`improvedDensity`, `improvedDensityDep`). The improvement comes from the residue
level `k_j = ⌊3 b_j / 4⌋` (instead of `⌊b_j / 4⌋`), which lowers the generation threshold from
`9853` to `9690` and the conductor from about `2^162.1` to about `2^159.8`.
-/

@[expose] public section

open Finset CollatzPosDens

/-- Improved endpoint theorem for `t` not divisible by `3`. -/
theorem improved_positive_density_collatz_and_collatzAccel_reaches_of_not_three_dvd
    {t : ℕ} (ht : ¬3 ∣ t) (N : ℕ) :
    ⌊improvedDensityDep t * N⌋₊ ≤
    #{n ∈ range N | Odd n ∧ ReachWithin collatz t n ⌊(10.46 : ℝ) * Real.log (n / t)⌋₊ ∧
      ReachWithin collatzAccel (t / 2 ^ padicValNat 2 t) n ⌊(3.4881 : ℝ) * Real.log (n / t)⌋₊} := by
  have h1 : (10.46 : ℝ) = 1046 / 100 := by norm_num
  have h2 : (3.4881 : ℝ) = 34881 / 10000 := by norm_num
  rw [h1, h2]
  refine le_trans (Nat.floor_le_floor ?_) (div_le_card_reach_of_two_pow_le ht N)
  refine (mul_le_mul_of_nonneg_right (improvedDensityDep_eq t).le (Nat.cast_nonneg N)).trans ?_
  rw [one_div_mul_eq_div]

/-- Improved endpoint theorem for `t` coprime to `6`. -/
theorem improved_positive_density_collatz_and_collatzAccel_reaches_of_coprime_six
    {t : ℕ} (ht : t.Coprime 6) (N : ℕ) :
    ⌊improvedDensityDep t * N⌋₊ ≤
    #{n ∈ range N | Odd n ∧ ReachWithin collatz t n ⌊(10.46 : ℝ) * Real.log (n / t)⌋₊ ∧
      ReachWithin collatzAccel t n ⌊(3.4881 : ℝ) * Real.log (n / t)⌋₊} := by
  have ht3 : ¬ 3 ∣ t := fun h =>
    absurd (Nat.dvd_gcd h (by norm_num : 3 ∣ 6)) (by rw [ht]; norm_num)
  have ht2 : ¬ 2 ∣ t := fun h =>
    absurd (Nat.dvd_gcd h (by norm_num : 2 ∣ 6)) (by rw [ht]; norm_num)
  have hodd : t / 2 ^ padicValNat 2 t = t := by
    rw [padicValNat.eq_zero_of_not_dvd ht2, pow_zero, Nat.div_one]
  have h := improved_positive_density_collatz_and_collatzAccel_reaches_of_not_three_dvd ht3 N
  rwa [hodd] at h

/-- `1 / 2 ^ 2 ^ 2 ^ x`; `improvedDensity` is its value at `x = 161`. -/
private def densityTower' (x : ℕ) : ℚ := 1 / 2 ^ 2 ^ 2 ^ x

/-- `1 / (t ^ (25/11) · 2 ^ 2 ^ 2 ^ x)`; `improvedDensityDep t` is its value at `x = 161`. -/
private noncomputable def densityDepTower' (t x : ℕ) : ℝ :=
  1 / (t ^ (25 / 11 : ℝ) * 2 ^ 2 ^ 2 ^ x)

private theorem densityDepTower'_one (x : ℕ) :
    densityDepTower' 1 x = (densityTower' x : ℝ) := by
  unfold densityDepTower' densityTower'
  rw [Nat.cast_one, Real.one_rpow, one_mul, Rat.cast_div, Rat.cast_one, Rat.cast_pow,
    Rat.cast_ofNat]

/-- `improvedDensityDep 1` is the real image of `improvedDensity`. -/
private theorem improvedDensityDep_one : improvedDensityDep 1 = (improvedDensity : ℝ) :=
  (densityDepTower'_one 161 : densityDepTower' 1 161 = (densityTower' 161 : ℝ))

/-- The natural-number floor of a rational number equals that of its real image. -/
private theorem natFloor_ratCast_real' (q : ℚ) : ⌊(q : ℝ)⌋₊ = ⌊q⌋₊ := by
  rw [← Int.floor_toNat, ← Int.floor_toNat, Rat.floor_cast]

/-- **Improved explicit density theorem**, both clocks: for every `N`, at least
`⌊N / 2^2^2^161⌋` of the odd `n < N` reach `1` within `⌊10.46 log n⌋` Collatz steps and within
`⌊3.4881 log n⌋` accelerated steps. -/
theorem improved_positive_density_collatz_and_collatzAccel_reaches_one (N : ℕ) :
    ⌊improvedDensity * N⌋₊ ≤
    #{n ∈ range N | Odd n ∧ ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊ ∧
      ReachWithin collatzAccel 1 n ⌊(3.4881 : ℝ) * Real.log n⌋₊} := by
  have h := improved_positive_density_collatz_and_collatzAccel_reaches_of_coprime_six
    (Nat.coprime_one_left 6) N
  simp only [Nat.cast_one, div_one] at h
  rw [improvedDensityDep_one] at h
  rw [← natFloor_ratCast_real', Rat.cast_mul, Rat.cast_natCast]
  exact h

/-- **Improved explicit density theorem**, ordinary clock. -/
theorem improved_positive_density_collatz_reaches_one (N : ℕ) :
    ⌊improvedDensity * N⌋₊ ≤
      #{n ∈ range N | ReachWithin collatz 1 n ⌊(10.46 : ℝ) * Real.log n⌋₊} :=
  (improved_positive_density_collatz_and_collatzAccel_reaches_one N).trans <| by
    gcongr with n _
    exact fun h => h.2.1
