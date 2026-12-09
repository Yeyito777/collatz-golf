/-
Copyright (c) 2026 Axiom Math. All rights reserved.
Released under Apache 2.0 license as described in the file LICENSE.
Authors: Axiom Math
-/
module

public import CollatzPosDens.Attr
public import CollatzPosDens.Definitions
public import CollatzPosDens.Recipe.TargetExp
public import CollatzPosDens.Recipe.Tower
public import CollatzPosDens.Recipe.TowerConstant
public import CollatzPosDens.Recipe.TowerExp

/-!
# The endpoint density in terms of the tower constant

The improved endpoint density `c'_end(t) = 1 / (t ^ (25/11) · 2 ^ 2 ^ 2 ^ 161)` is a real number,
where `25/11 = κ_t` is the target exponent and the real number `2 ^ 2 ^ 2 ^ 161` is the image in
`ℝ` of the natural number `D_A = tow_3(E_tow) = 2 ^ 2 ^ 2 ^ E_tow`, the tower constant, with tower
exponent `E_tow = 161`, since the cast `ℕ → ℝ` preserves powers. Hence
`c'_end(t) = 1 / (t ^ κ_t · D_A)`. The challenge density
`c_end(t) = 1 / (t ^ (25/11) · 2 ^ 2 ^ 2 ^ 163)` is at most `c'_end(t)`, so in particular
`c_end(t) ≤ 1 / (t ^ κ_t · D_A)`. Both comparisons are proved for a variable top exponent, so no
tower is ever evaluated.

## Main results

* `CollatzPosDens.improvedDensityDep_eq`: `c'_end(t) = 1 / (t ^ κ_t · D_A)` with
  `D_A = 2^2^2^161`.
* `CollatzPosDens.collatzDensityDep_le_improvedDensityDep`: `c_end(t) ≤ c'_end(t)`.
* `CollatzPosDens.collatzDensityDep_le`: `c_end(t) ≤ 1 / (t ^ κ_t · D_A)`.

## Implementation notes

The inequalities hold for every natural `t` (for `t = 0` both densities are `0`), so no
hypothesis `t ≥ 1` is imposed.
-/

@[expose] public section

namespace CollatzPosDens

/-- `1 / (t ^ (25/11) · 2 ^ 2 ^ 2 ^ x)`; `c_end(t)` is its value at `x = 163` and `c'_end(t)` at
`x = 161`. Stated for a variable `x` so that no tower is ever evaluated. -/
private noncomputable def densityDepAt (t x : ℕ) : ℝ :=
  1 / (t ^ (25 / 11 : ℝ) * 2 ^ 2 ^ 2 ^ x)

private theorem densityDepAt_antitone (t : ℕ) {x y : ℕ} (hxy : x ≤ y) :
    densityDepAt t y ≤ densityDepAt t x := by
  unfold densityDepAt
  have ha : (0 : ℝ) ≤ (t : ℝ) ^ (25 / 11 : ℝ) := Real.rpow_nonneg (Nat.cast_nonneg t) _
  have hB : (0 : ℝ) < 2 ^ 2 ^ 2 ^ x := pow_pos two_pos _
  have hBC : (2 : ℝ) ^ 2 ^ 2 ^ x ≤ 2 ^ 2 ^ 2 ^ y :=
    pow_le_pow_right₀ one_le_two
      (Nat.pow_le_pow_right two_pos (Nat.pow_le_pow_right two_pos hxy))
  rcases ha.eq_or_lt with h0 | hpos
  · rw [← h0, zero_mul, zero_mul]
  · exact one_div_le_one_div_of_le (mul_pos hpos hB) (mul_le_mul_of_nonneg_left hBC hpos.le)

private theorem densityDepAt_eq (t x : ℕ) :
    densityDepAt t x = 1 / ((t : ℝ) ^ (targetExp : ℝ) * ((tower 3 x : ℕ) : ℝ)) := by
  rw [densityDepAt, tower_three, Nat.cast_pow, Nat.cast_ofNat, targetExp_cast]

/-- The improved endpoint density in terms of the tower constant:
`c'_end(t) = 1 / (t ^ κ_t · D_A)`, with `κ_t` the target exponent and `D_A = 2^2^2^161` the tower
constant. -/
theorem improvedDensityDep_eq (t : ℕ) :
    improvedDensityDep t = 1 / ((t : ℝ) ^ (targetExp : ℝ) * (towerConstant : ℝ)) := by
  rw [towerConstant_eq_tower, towerExp_def]
  exact densityDepAt_eq t 161

/-- The challenge density `1 / (t^(25/11) 2^2^2^163)` is at most the improved one. -/
theorem collatzDensityDep_le_improvedDensityDep (t : ℕ) :
    collatzDensityDep t ≤ improvedDensityDep t :=
  (densityDepAt_antitone t (by norm_num : 161 ≤ 163) :
    densityDepAt t 163 ≤ densityDepAt t 161)

/-- For every natural `t`, the endpoint density satisfies `c_end(t) ≤ 1 / (t ^ κ_t · D_A)` in
`ℝ`, with `κ_t` the target exponent and `D_A` the tower constant. -/
@[collatz_pos_dens "lem_ph_endpoint_density_le"]
theorem collatzDensityDep_le (t : ℕ) :
    collatzDensityDep t ≤ 1 / ((t : ℝ) ^ (targetExp : ℝ) * (towerConstant : ℝ)) :=
  (collatzDensityDep_le_improvedDensityDep t).trans (improvedDensityDep_eq t).le

end CollatzPosDens
