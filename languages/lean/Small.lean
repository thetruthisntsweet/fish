/-
The definitions of Ring.lean, run on small positions (LG7).

The programs below list every deal. The theorems say that what they answer is what the definitions
say, so running them runs the definitions: `mem_fitting`, `group_exact`, `splits_exact`, `ring_exact`.
-/
import Count

namespace Fish

variable {k n : Nat}

/-- Every way to give each of `n` cards one of `k` seats. -/
def allDeals (k : Nat) : (n : Nat) → List (Deal k n)
  | 0 => [fun c => c.elim0]
  | n + 1 => (List.finRange k).flatMap fun s =>
      (allDeals k n).map fun d => fun c => Fin.cases s d c

theorem mem_allDeals (d : Deal k n) : d ∈ allDeals k n := by
  induction n with
  | zero =>
    simp only [allDeals, List.mem_singleton]
    funext c; exact c.elim0
  | succ n ih =>
    simp only [allDeals, List.mem_flatMap, List.mem_map]
    refine ⟨d 0, List.mem_finRange _, fun c => d c.succ, ih _, ?_⟩
    funext c
    refine Fin.cases ?_ (fun c => ?_) c <;> simp

instance (P : Position k n) (d : Deal k n) : Decidable (Fits P d) := by
  unfold Fits; infer_instance

/-- Every deal that fits. -/
def fitting (P : Position k n) : List (Deal k n) :=
  (allDeals k n).filter fun d => decide (Fits P d)

theorem mem_fitting {P : Position k n} {d : Deal k n} : d ∈ fitting P ↔ Fits P d := by
  simp [fitting, mem_allDeals]

def same (X Y : Deal k n) : Bool := (List.finRange n).all fun c => X c = Y c

theorem same_iff {X Y : Deal k n} : same X Y = true ↔ X = Y := by
  simp only [same, List.all_eq_true, decide_eq_true_eq]
  exact ⟨fun h => funext fun c => h c (List.mem_finRange c), fun h c _ => h ▸ rfl⟩

def step (X Y : Deal k n) : Bool :=
  (List.finRange k).any fun s => (List.finRange n).all fun c => decide (X c = s) == decide (Y c = s)

theorem step_iff {X Y : Deal k n} : step X Y = true ↔ Step X Y := by
  simp only [step, Step, List.any_eq_true, List.all_eq_true, beq_iff_eq, decide_eq_decide]
  exact ⟨fun ⟨s, _, h⟩ => ⟨s, fun c => h c (List.mem_finRange c)⟩,
    fun ⟨s, h⟩ => ⟨s, List.mem_finRange s, fun c _ => h c⟩⟩

/-- Is every deal one step from the group already in it? -/
def closed (F G : List (Deal k n)) : Bool :=
  F.all fun Z => !(G.any fun Y => step Y Z) || G.any fun Y => same Y Z

/-- Add what is one step away, at most `fuel` times. The answer is given only once it is closed. -/
def grow (F : List (Deal k n)) : Nat → List (Deal k n) → Option (List (Deal k n))
  | 0, _ => none
  | fuel + 1, G =>
    if closed F G then some G
    else grow F fuel (G ++ F.filter fun Z =>
      (G.any fun Y => step Y Z) && !(G.any fun Y => same Y Z))

/-- The deals that are joined to `X`. -/
def group (P : Position k n) (X : Deal k n) : Option (List (Deal k n)) :=
  let F := fitting P
  grow F (F.length + 1) [X]

theorem grow_sound {P : Position k n} {X : Deal k n} :
    ∀ fuel (G H : List (Deal k n)), (∀ Y ∈ G, Joined P X Y) → X ∈ G →
      grow (fitting P) fuel G = some H →
      (∀ Y ∈ H, Joined P X Y) ∧ X ∈ H ∧ closed (fitting P) H = true
  | 0, _, _, _, _, h => by simp [grow] at h
  | fuel + 1, G, H, hG, hX, h => by
    unfold grow at h
    split at h
    · next hc => cases h; exact ⟨hG, hX, hc⟩
    · refine grow_sound fuel _ H ?_ (List.mem_append_left _ hX) h
      intro Y hY
      rcases List.mem_append.1 hY with hY | hY
      · exact hG Y hY
      · simp only [List.mem_filter, Bool.and_eq_true, List.any_eq_true] at hY
        obtain ⟨hF, ⟨W, hW, hs⟩, _⟩ := hY
        exact .step (hG W hW) (mem_fitting.1 hF) (step_iff.1 hs)

/-- What `group` answers is the deals that are joined to `X`. -/
theorem group_exact {P : Position k n} {X : Deal k n} {G : List (Deal k n)}
    (h : group P X = some G) (Y : Deal k n) : Y ∈ G ↔ Joined P X Y := by
  obtain ⟨h1, h2, h3⟩ := grow_sound _ [X] G
    (by simp only [List.mem_singleton]; rintro Y rfl; exact .here) (by simp) h
  refine ⟨h1 Y, fun hj => ?_⟩
  induction hj with
  | here => exact h2
  | @step Y Z _ hZ hs ih =>
    have := List.all_eq_true.1 h3 Z (mem_fitting.2 hZ)
    simp only [Bool.or_eq_true, Bool.not_eq_true', List.any_eq_false, List.any_eq_true] at this
    rcases this with h | ⟨W, hW, hs'⟩
    · exact absurd (step_iff.2 hs) (h Y ih)
    · exact same_iff.1 hs' ▸ hW

/-- The groups, one after another. `none` if the fuel ran out, which it never should. -/
def parts (P : Position k n) : List (Deal k n) → Nat → Option (List (List (Deal k n)))
  | [], _ => some []
  | _ :: _, 0 => none
  | X :: rest, fuel + 1 => do
    let G ← group P X
    let others ← parts P (rest.filter fun Y => !(G.any fun Z => same Z Y)) fuel
    return G :: others

def splits (P : Position k n) : Option Bool :=
  match fitting P with
  | [] => some false
  | X :: rest => (group P X).map fun G => rest.any fun Y => !(G.any fun Z => same Z Y)

theorem splits_exact {P : Position k n} {b : Bool} (h : splits P = some b) :
    b = true ↔ Splits P := by
  unfold splits at h
  split at h
  · next hF =>
    cases h
    refine ⟨fun h => by simp at h, fun ⟨X, _, hX, _⟩ => ?_⟩
    have := mem_fitting.2 hX
    rw [hF] at this; simp at this
  · next X rest hF =>
    obtain ⟨G, hG, rfl⟩ := Option.map_eq_some_iff.1 h
    have hX : Fits P X := mem_fitting.1 (hF ▸ List.mem_cons_self)
    have mem : ∀ Y, (G.any fun Z => same Z Y) = true ↔ Joined P X Y := fun Y => by
      rw [← group_exact hG, List.any_eq_true]
      exact ⟨fun ⟨Z, hZ, e⟩ => same_iff.1 e ▸ hZ, fun h => ⟨Y, h, same_iff.2 rfl⟩⟩
    simp only [List.any_eq_true, Bool.not_eq_true']
    constructor
    · rintro ⟨Y, hY, hn⟩
      refine ⟨X, Y, hX, mem_fitting.1 (hF ▸ List.mem_cons_of_mem _ hY), fun hj => ?_⟩
      simp [(mem Y).2 hj] at hn
    · rintro ⟨A, B, hA, hB, hn⟩
      have key : ∀ Y, Fits P Y → ¬ Joined P X Y → ∃ Y ∈ rest, (G.any fun Z => same Z Y) = false := by
        intro Y hY hn
        have : Y ∈ X :: rest := hF ▸ mem_fitting.2 hY
        rcases List.mem_cons.1 this with rfl | hm
        · exact absurd .here hn
        · exact ⟨Y, hm, Bool.eq_false_iff.2 fun h => hn ((mem Y).1 h)⟩
      by_cases ha : Joined P X A
      · exact key B hB fun hb => hn ((ha.symm hX).trans hb)
      · exact key A hA ha

/-- Can the card be with the seat? -/
def possible (F : List (Deal k n)) (c : Fin n) (s : Fin k) : Bool := F.any fun d => d c = s

theorem possible_iff {P : Position k n} {c : Fin n} {s : Fin k} :
    possible (fitting P) c s = true ↔ Possible P c s := by
  simp [possible, Possible, mem_fitting]

def isRing (F : List (Deal k n)) (seat : Fin k → Fin k) : Bool :=
  let can := possible F
  let doubt c := decide (∃ s t, s ≠ t ∧ can c s = true ∧ can c t = true)
  let between c i := decide (∀ s, can c s = true ↔ s = seat i ∨ s = seat (next i))
  decide (∀ i j, seat i = seat j → i = j) &&
  decide (∀ c, doubt c = true → ∃ i, between c i = true) &&
  decide (∀ i, ∃ c, doubt c = true ∧ between c i = true)

theorem ring_exact {P : Position k n} {seat : Fin k → Fin k} :
    isRing (fitting P) seat = true ↔ IsRing P seat := by
  simp only [isRing, IsRing, InDoubt, Between, Bool.and_eq_true, decide_eq_true_eq, possible_iff,
    and_assoc]

/-- A ring, if there is one. -/
def findRing (F : List (Deal k n)) : Option (Fin k → Fin k) :=
  (allDeals k k).find? fun seat => isRing F seat

theorem findRing_exact {P : Position k n} :
    (findRing (fitting P)).isSome = true ↔ ∃ seat, IsRing P seat := by
  simp only [findRing, List.find?_isSome, ring_exact]
  exact ⟨fun ⟨s, _, h⟩ => ⟨s, h⟩, fun ⟨s, h⟩ => ⟨s, mem_allDeals s, h⟩⟩

end Fish
