/-
EL1's ring theorem (LG7; docs/common.md §2 and §10).

There are `k` seats and `n` cards. All that is known is which seats each card may be with and how
many cards each seat holds. When do the deals that fit split into groups that nobody can tell
apart from the inside?
-/

namespace Fish

/-- A deal gives each card a seat. -/
abbrev Deal (k n : Nat) := Fin n → Fin k

/-- What is known: the seats each card may be with, and how many cards each seat holds. -/
structure Position (k n : Nat) where
  may : Fin n → Fin k → Bool
  size : Fin k → Nat

/-- How many cards a seat holds in a deal. -/
def held {k n : Nat} (d : Deal k n) (s : Fin k) : Nat :=
  (List.finRange n).countP (fun c => d c = s)

/-- A deal fits if every card is where it may be and every seat holds as many as it should. -/
def Fits {k n : Nat} (P : Position k n) (d : Deal k n) : Prop :=
  (∀ c, P.may c (d c) = true) ∧ ∀ s, held d s = P.size s

/-- One step: some seat holds the same cards in both deals, so it cannot tell them apart. -/
def Step {k n : Nat} (X Y : Deal k n) : Prop :=
  ∃ s, ∀ c, X c = s ↔ Y c = s

/-- Any number of steps through deals that fit. -/
inductive Joined {k n : Nat} (P : Position k n) (X : Deal k n) : Deal k n → Prop
  | here : Joined P X X
  | step {Y Z : Deal k n} : Joined P X Y → Fits P Z → Step Y Z → Joined P X Z

/-- The deals fall into separate groups. -/
def Splits {k n : Nat} (P : Position k n) : Prop :=
  ∃ X Y, Fits P X ∧ Fits P Y ∧ ¬ Joined P X Y

/-- Some deal that fits puts the card with the seat. -/
def Possible {k n : Nat} (P : Position k n) (c : Fin n) (s : Fin k) : Prop :=
  ∃ d, Fits P d ∧ d c = s

/-- A card is in doubt if deals that fit put it with different seats. -/
def InDoubt {k n : Nat} (P : Position k n) (c : Fin n) : Prop :=
  ∃ s t, s ≠ t ∧ Possible P c s ∧ Possible P c t

/-- The next place round a ring of `k`. -/
def next {k : Nat} (i : Fin k) : Fin k :=
  ⟨(i.1 + 1) % k, Nat.mod_lt _ (Nat.lt_of_le_of_lt (Nat.zero_le _) i.2)⟩

/-- The card can be with the seats at place `i` and the next place, and with no other. -/
def Between {k n : Nat} (P : Position k n) (seat : Fin k → Fin k) (c : Fin n) (i : Fin k) : Prop :=
  ∀ s, Possible P c s ↔ s = seat i ∨ s = seat (next i)

/-- `seat` puts all the seats in a ring, each at one place; every card in doubt can be with exactly
two seats, which are neighbours on it; and every two neighbours have such a card. -/
def IsRing {k n : Nat} (P : Position k n) (seat : Fin k → Fin k) : Prop :=
  (∀ i j, seat i = seat j → i = j) ∧
  (∀ c, InDoubt P c → ∃ i, Between P seat c i) ∧
  ∀ i, ∃ c, InDoubt P c ∧ Between P seat c i

/-- The theorem of docs/common.md §2. -/
def RingTheorem : Prop :=
  ∀ (k n : Nat), 3 ≤ k → ∀ P : Position k n, Splits P ↔ ∃ seat, IsRing P seat

end Fish
