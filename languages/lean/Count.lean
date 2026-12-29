/-
Joined deals and counting cards, for the proof of the ring theorem (LG7).
-/
import Ring

namespace Fish

open Classical

variable {k n : Nat}

theorem Joined.fits {P : Position k n} {X Y : Deal k n} (h : Joined P X Y) (hX : Fits P X) :
    Fits P Y := by
  cases h with
  | here => exact hX
  | step _ hZ _ => exact hZ

theorem Step.symm {X Y : Deal k n} : Step X Y → Step Y X
  | ⟨s, h⟩ => ⟨s, fun c => (h c).symm⟩

theorem Joined.trans {P : Position k n} {X Y Z : Deal k n} (h : Joined P X Y)
    (h' : Joined P Y Z) : Joined P X Z := by
  induction h' with
  | here => exact h
  | step _ hZ hs ih => exact .step ih hZ hs

theorem Joined.symm {P : Position k n} {X Y : Deal k n} (hX : Fits P X) (h : Joined P X Y) :
    Joined P Y X := by
  induction h with
  | here => exact .here
  | step hj _ hs ih => exact .trans (.step .here (hj.fits hX) hs.symm) ih

/-- How many cards something holds for. -/
noncomputable def count (p : Fin n → Prop) : Nat := (List.finRange n).countP fun c => decide (p c)

theorem held_eq (d : Deal k n) (s : Fin k) : held d s = count fun c => d c = s := by
  unfold held count
  exact List.countP_congr fun c _ => by simp

theorem count_congr {p q : Fin n → Prop} (h : ∀ c, p c ↔ q c) : count p = count q :=
  List.countP_congr fun c _ => by simp [h c]

/-- What holds for the cards of either kind and never both is counted by adding. -/
theorem count_add {p q r : Fin n → Prop} (either : ∀ c, r c ↔ p c ∨ q c)
    (never : ∀ c, p c → ¬ q c) : count r = count p + count q := by
  unfold count
  generalize List.finRange n = l
  induction l with
  | nil => rfl
  | cons c l ih =>
    simp only [List.countP_cons, ih, decide_eq_true_eq]
    have := either c; have := never c
    by_cases hp : p c <;> by_cases hq : q c <;> simp_all <;> omega

theorem count_one (a : Fin n) : (count fun c => c = a) = 1 := by
  have h := (List.nodup_finRange n).count (a := a)
  rw [if_pos (List.mem_finRange a)] at h
  rw [← h]
  unfold count List.count
  exact List.countP_congr fun c _ => by simp

/-- One card more. -/
theorem count_succ {p q : Fin n → Prop} (a : Fin n) (hq : ∀ c, q c ↔ p c ∨ c = a) (hp : ¬ p a) :
    count q = count p + 1 := by
  rw [count_add hq (fun c h e => hp (e ▸ h)), count_one]

theorem count_pos {p : Fin n → Prop} : 0 < count p ↔ ∃ c, p c := by
  simp [count, List.countP_pos_iff]

/-- If two counts differ, some card is one and not the other. -/
theorem exists_of_count_lt {p q : Fin n → Prop} (h : count p < count q) : ∃ c, q c ∧ ¬ p c := by
  refine Classical.byContradiction fun no => ?_
  have sub : ∀ c, q c → p c := fun c hq => Classical.byContradiction fun hp => no ⟨c, hq, hp⟩
  have := count_add (r := p) (p := q) (q := fun c => p c ∧ ¬ q c)
    (fun c => ⟨fun hp => (em (q c)).imp id fun hq => ⟨hp, hq⟩, fun h => h.elim (sub c) (·.1)⟩)
    (fun c hq h => h.2 hq)
  omega

/-- A map from the seats to the seats that never repeats misses none. -/
theorem surjective {f : Fin k → Fin k} (inj : ∀ i j, f i = f j → i = j) (s : Fin k) :
    ∃ i, f i = s := by
  refine Classical.byContradiction fun no => ?_
  have nodup : (s :: (List.finRange k).map f).Nodup := by
    refine List.nodup_cons.2 ⟨fun h => ?_, ?_⟩
    · obtain ⟨i, _, h⟩ := List.mem_map.1 h
      exact no ⟨i, h⟩
    · exact List.pairwise_map.2 ((List.nodup_finRange k).imp fun h e => h (inj _ _ e))
  have := nodup.length_le_of_subset (l₂ := List.finRange k) fun x _ => List.mem_finRange x
  simp at this
  omega

theorem next_val (i : Fin k) : (next i).1 = if i.1 + 1 = k then 0 else i.1 + 1 := by
  have := i.2
  unfold next
  split
  · next h => simp [h]
  · exact Nat.mod_eq_of_lt (by omega)

theorem next_inj (i j : Fin k) (h : next i = next j) : i = j := by
  have h := congrArg Fin.val h
  rw [next_val, next_val] at h
  have := i.2; have := j.2
  apply Fin.ext
  split at h <;> split at h <;> omega

theorem next_ne (two : 2 ≤ k) (i : Fin k) : next i ≠ i := fun h => by
  have h := congrArg Fin.val h
  rw [next_val] at h
  split at h <;> omega

theorem next_next_ne (three : 3 ≤ k) (i : Fin k) : next (next i) ≠ i := fun h => by
  have h := congrArg Fin.val h
  rw [next_val, next_val] at h
  have := i.2
  split at h <;> split at h <;> omega

/-- What passes from every place to the next holds at all of them if it holds at one. -/
theorem all_round {p : Fin k → Prop} (on : ∀ i, p i → p (next i)) {i : Fin k} (hi : p i)
    (j : Fin k) : p j := by
  have far : ∀ m : Nat, ∀ a : Fin k, p a → ∀ b : Fin k, b.1 = (a.1 + m) % k → p b := by
    intro m
    induction m with
    | zero =>
      intro a ha b hb
      have : b = a := Fin.ext (by rw [hb, Nat.add_zero, Nat.mod_eq_of_lt a.2])
      exact this ▸ ha
    | succ m ih =>
      intro a ha b hb
      refine ih (next a) (on a ha) b ?_
      simp only [next]
      rw [hb, Nat.mod_add_mod]
      congr 1; omega
  refine far (j.1 + k - i.1) i hi j ?_
  have := i.2; have := j.2
  rw [show i.1 + (j.1 + k - i.1) = j.1 + k by omega, Nat.add_mod_right, Nat.mod_eq_of_lt j.2]

end Fish
