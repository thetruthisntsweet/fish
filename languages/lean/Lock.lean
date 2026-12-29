/-
A lock leaves one team able to win (LG5, docs/dy1.md §9; the warm-up of LG7).

Each team needs five sets. When a game locks, the teams still need `need0` and `need1`, hold `held0`
and `held1` of the open sets, and have scored the rest of the nine.
-/

namespace Fish

theorem only_one_can_win (need0 need1 held0 held1 : Nat)
    (nine : (5 - need0) + (5 - need1) + held0 + held1 = 9) (h0 : need0 ≤ 5) (h1 : need1 ≤ 5) :
    (need0 ≤ held0 ∧ held1 < need1) ∨ (held0 < need0 ∧ need1 ≤ held1) := by
  omega

end Fish

#print axioms Fish.only_one_can_win
