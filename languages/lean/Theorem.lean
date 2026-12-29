/-
EL1's ring theorem (LG7; docs/common.md §2 and §10): the deals split exactly when there is a ring.
-/
import Only
import Rings

namespace Fish

variable {k n : Nat}

/-- The theorem of docs/common.md §2, for three seats or more. -/
theorem ring_theorem : RingTheorem := fun _ _ three _ =>
  ⟨split_rings, fun ⟨_, ring⟩ => ring_splits three ring⟩

/-- With one or two seats a card in doubt is enough to split the deals: a seat's cards say what the
other seat holds. -/
theorem few_split {P : Position k n} (few : k ≤ 2) {c : Fin n} (doubt : InDoubt P c) :
    Splits P := by
  obtain ⟨s, t, ne, ⟨X, hX, rfl⟩, ⟨Y, hY, rfl⟩⟩ := doubt
  refine ⟨X, Y, hX, hY, fun h => ne ?_⟩
  have same : ∀ {A B : Deal k n}, Step A B → A = B := fun {A B} ⟨s, h⟩ => funext fun c => by
    have := h c
    have := (A c).2; have := (B c).2; have := s.2
    simp only [Fin.ext_iff] at *
    omega
  have all : ∀ Z, Joined P X Z → X = Z := fun Z h => by
    induction h with
    | here => rfl
    | step _ _ hs ih => exact ih.trans (same hs)
  rw [all Y h]

/-- It holds for any number of seats but none. -/
theorem ring_theorem_any (some_ : 1 ≤ k) (P : Position k n) :
    Splits P ↔ ∃ seat, IsRing P seat := by
  by_cases three : 3 ≤ k
  · exact ring_theorem k n three P
  · refine ⟨split_rings, fun ⟨_, ring⟩ => ?_⟩
    obtain ⟨_, doubt, _⟩ := ring.2.2 ⟨0, some_⟩
    exact few_split (by omega) doubt

end Fish

#print axioms Fish.ring_theorem
#print axioms Fish.ring_theorem_any
