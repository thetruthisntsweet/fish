/-
Loops of seats, and moving one card along each step of a loop (LG7).
-/
import Count

namespace Fish

open Classical

variable {k n : Nat}

/-- Some of the seats `v i` pass a card each: the card `e i` goes from `v i` to `v (σ i)`, and `σ`
goes round them. No hand changes its size. -/
theorem held_trade {L : Nat} {X Z : Deal k n} (A : Fin L → Prop) (σ : Fin L → Fin L)
    (v : Fin L → Fin k) (e : Fin L → Fin n)
    (v_inj : ∀ i j, A i → A j → v i = v j → i = j)
    (on : ∀ i, A i → A (σ i))
    (inj : ∀ i j, A i → A j → σ i = σ j → i = j)
    (surj : ∀ j, A j → ∃ i, A i ∧ σ i = j)
    (from_ : ∀ i, A i → X (e i) = v i)
    (to : ∀ i, A i → Z (e i) = v (σ i))
    (stay : ∀ c, (∀ i, A i → c ≠ e i) → Z c = X c) (u : Fin k) : held Z u = held X u := by
  rw [held_eq, held_eq]
  by_cases h : ∃ j, A j ∧ v j = u
  · obtain ⟨j, hj, rfl⟩ := h
    obtain ⟨i, hi, rfl⟩ := surj j hj
    have out := count_succ (p := fun c => X c = v (σ i) ∧ c ≠ e (σ i))
      (q := fun c => X c = v (σ i)) (e (σ i))
      (fun c => ⟨fun h => (em (c = e (σ i))).elim .inr fun g => .inl ⟨h, g⟩,
        fun h => h.elim (·.1) fun g => g ▸ from_ _ (on i hi)⟩) (fun h => h.2 rfl)
    have in_ := count_succ (p := fun c => X c = v (σ i) ∧ c ≠ e (σ i))
      (q := fun c => Z c = v (σ i)) (e i) (fun c => ?_) (fun h => ?_)
    · omega
    · by_cases hc : ∃ m, A m ∧ c = e m
      · obtain ⟨m, hm, rfl⟩ := hc
        rw [to m hm, from_ m hm]
        constructor
        · intro h
          exact .inr (inj m i hm hi (v_inj _ _ (on m hm) (on i hi) h) ▸ rfl)
        · rintro (⟨h, g⟩ | h)
          · exact absurd (v_inj _ _ hm (on i hi) h ▸ rfl) g
          · have := from_ m hm
            rw [h, from_ i hi] at this
            rw [v_inj i m hi hm this]
      · have hc : ∀ m, A m → c ≠ e m := fun m hm h => hc ⟨m, hm, h⟩
        rw [stay c hc]
        exact ⟨fun h => .inl ⟨h, hc _ (on i hi)⟩, fun h => h.elim (·.1) fun g => absurd g (hc i hi)⟩
    · have := (from_ i hi).symm.trans h.1
      exact h.2 (congrArg e (v_inj _ _ hi (on i hi) this))
  · refine count_congr fun c => ?_
    by_cases hc : ∃ m, A m ∧ c = e m
    · obtain ⟨m, hm, rfl⟩ := hc
      rw [to m hm, from_ m hm]
      exact ⟨fun g => absurd ⟨_, on m hm, g⟩ h, fun g => absurd ⟨_, hm, g⟩ h⟩
    · rw [stay c fun m hm g => hc ⟨m, hm, g⟩]

/-- Two cards trade seats. -/
theorem held_swap {X Z : Deal k n} (a b : Fin n) (ne : X a ≠ X b) (ha : Z a = X b) (hb : Z b = X a)
    (stay : ∀ c, c ≠ a → c ≠ b → Z c = X c) (u : Fin k) : held Z u = held X u := by
  refine held_trade (L := 2) (fun _ => True) (fun i => 1 - i) (fun i => if i = 0 then X a else X b)
    (fun i => if i = 0 then a else b) ?_ (fun _ _ => trivial) (by decide) (by decide) ?_ ?_ ?_ u
  · intro i j _ _ h
    have := i.2; have := j.2
    by_cases hi : i = 0 <;> by_cases hj : j = 0 <;> simp [hi, hj] at h
    · rw [hi, hj]
    · exact absurd h ne
    · exact absurd h.symm ne
    · exact Fin.ext (by omega)
  · intro i _; by_cases hi : i = 0 <;> simp [hi]
  · intro i _
    have := i.2
    by_cases hi : i = 0
    · subst hi; simpa using ha
    · have : i = 1 := Fin.ext (by omega)
      subst this; simpa using hb
  · intro c hc
    exact stay c (by simpa using hc 0 trivial) (by simpa using hc 1 trivial)

/-- Where a map sends some seats among themselves, it goes round a set of them that has no smaller
one inside it. -/
theorem exists_round {t : Fin k → Fin k} : ∀ (m : Nat) (O : Fin k → Prop), count O ≤ m →
    (∃ u, O u) → (∀ u, O u → O (t u)) →
    ∃ S : Fin k → Prop, (∀ u, S u → O u) ∧ (∃ u, S u) ∧ (∀ u, S u → S (t u)) ∧
      ∀ T : Fin k → Prop, (∃ u, T u) → (∀ u, T u → T (t u)) → (∀ u, T u → S u) → ∀ u, S u → T u
  | 0, O, small, some_, _ => by have := count_pos.2 some_; omega
  | m + 1, O, small, some_, on => by
    by_cases h : ∃ T : Fin k → Prop, (∃ u, T u) ∧ (∀ u, T u → T (t u)) ∧ (∀ u, T u → O u) ∧
        ∃ u, O u ∧ ¬ T u
    · obtain ⟨T, hT, onT, sub, w, hw, no⟩ := h
      have fewer : count T < count O := by
        have := count_add (r := O) (p := T) (q := fun u => O u ∧ ¬ T u)
          (fun u => ⟨fun h => (em (T u)).imp id fun g => ⟨h, g⟩, fun h => h.elim (sub u) (·.1)⟩)
          (fun u h g => g.2 h)
        have := count_pos.2 (⟨w, hw, no⟩ : ∃ u, O u ∧ ¬ T u)
        omega
      obtain ⟨S, sub', rest⟩ := exists_round m T (by omega) hT onT
      exact ⟨S, fun u hu => sub u (sub' u hu), rest⟩
    · refine ⟨O, fun _ h => h, some_, on, fun T hT onT sub u hu => ?_⟩
      exact Classical.byContradiction fun no => h ⟨T, hT, onT, sub, u, hu, no⟩

/-- On such a set the map misses nothing and repeats nothing. -/
theorem round_bijective {t : Fin k → Fin k} {S : Fin k → Prop} (some_ : ∃ u, S u)
    (on : ∀ u, S u → S (t u))
    (least : ∀ T : Fin k → Prop, (∃ u, T u) → (∀ u, T u → T (t u)) → (∀ u, T u → S u) →
      ∀ u, S u → T u) :
    (∀ u, S u → ∃ w, S w ∧ t w = u) ∧ ∀ a b, S a → S b → t a = t b → a = b := by
  have surj : ∀ u, S u → ∃ w, S w ∧ t w = u := by
    refine least (fun u => ∃ w, S w ∧ t w = u) ?_ ?_ ?_
    · obtain ⟨u, hu⟩ := some_; exact ⟨t u, u, hu, rfl⟩
    · rintro u ⟨w, hw, rfl⟩; exact ⟨t w, on w hw, rfl⟩
    · rintro u ⟨w, hw, rfl⟩; exact on w hw
  refine ⟨surj, fun a b ha hb h => ?_⟩
  -- Going back is a map that repeats nothing, so it misses nothing.
  let back : Fin k → Fin k := fun u => if h : S u then (surj u h).choose else u
  have back_in : ∀ u (h : S u), S (back u) ∧ t (back u) = u := fun u h => by
    simp only [back, dif_pos h]; exact (surj u h).choose_spec
  have back_out : ∀ u, ¬ S u → back u = u := fun u h => by simp only [back, dif_neg h]
  have back_inj : ∀ u w, back u = back w → u = w := fun u w h => by
    by_cases hu : S u <;> by_cases hw : S w
    · rw [← (back_in u hu).2, ← (back_in w hw).2, h]
    · exact absurd (back_out w hw ▸ h ▸ (back_in u hu).1) hw
    · exact absurd (back_out u hu ▸ h ▸ (back_in w hw).1) hu
    · rwa [back_out u hu, back_out w hw] at h
  have from_ : ∀ x, S x → back (t x) = x := fun x hx => by
    obtain ⟨w, rfl⟩ := surjective back_inj x
    by_cases hw : S w
    · rw [(back_in w hw).2]
    · exact absurd (back_out w hw ▸ hx) hw
  rw [← from_ a ha, ← from_ b hb, h]

/-- `s`, the seat after it, and so on. -/
def along (t : Fin k → Fin k) (s : Fin k) : Nat → Fin k
  | 0 => s
  | j + 1 => t (along t s j)

/-- If a map goes round all the seats and round no smaller set, then from any seat it meets each
once and is back after `k`. -/
theorem along_round {t : Fin k → Fin k} (inj : ∀ a b, t a = t b → a = b)
    (least : ∀ T : Fin k → Prop, (∃ u, T u) → (∀ u, T u → T (t u)) → ∀ u, T u) (s : Fin k) :
    (∀ i j, i < k → j < k → along t s i = along t s j → i = j) ∧ along t s k = s ∧
      ∀ u, ∃ j, j < k ∧ along t s j = u := by
  have cancel : ∀ i q, along t s (i + q) = along t s i → along t s q = s := by
    intro i
    induction i with
    | zero => intro q h; rwa [Nat.zero_add] at h
    | succ i ih =>
      intro q h
      rw [Nat.add_right_comm] at h
      exact ih q (inj _ _ h)
  -- Once it is back, it has been everywhere.
  have been : ∀ q, 0 < q → along t s q = s → ∀ u, ∃ j, j < q ∧ along t s j = u := by
    intro q pos home
    refine least _ ⟨s, 0, pos, rfl⟩ ?_
    rintro u ⟨j, hj, rfl⟩
    by_cases h : j + 1 = q
    · subst h; exact ⟨0, pos, home.symm⟩
    · exact ⟨j + 1, by omega, rfl⟩
  have long : ∀ q, 0 < q → along t s q = s → k ≤ q := by
    intro q pos home
    have := (List.nodup_finRange k).length_le_of_subset
      (l₂ := (List.range q).map (along t s)) fun u _ => by
        obtain ⟨j, hj, h⟩ := been q pos home u
        exact List.mem_map.2 ⟨j, List.mem_range.2 hj, h⟩
    simpa using this
  have once : ∀ i j, i < j → along t s i = along t s j → k ≤ j - i := fun i j lt h =>
    long (j - i) (by omega) (cancel i (j - i) (by rw [show i + (j - i) = j by omega, h]))
  have pos : 0 < k := Nat.lt_of_le_of_lt (Nat.zero_le _) s.2
  -- Among `k + 1` places some seat comes twice.
  have twice : ∃ i j, i < j ∧ j ≤ k ∧ along t s i = along t s j := by
    refine Classical.byContradiction fun no => ?_
    have nodup : ((List.range (k + 1)).map (along t s)).Nodup := by
      refine List.pairwise_map.2 (List.Pairwise.imp_of_mem ?_ List.pairwise_lt_range)
      intro i j _ hj lt h
      exact no ⟨i, j, lt, by have := List.mem_range.1 hj; omega, h⟩
    have := nodup.length_le_of_subset (l₂ := List.finRange k) fun x _ => List.mem_finRange x
    simp at this
    omega
  obtain ⟨i, j, lt, le, h⟩ := twice
  have := once i j lt h
  have hi : i = 0 := by omega
  have hj : j = k := by omega
  subst hi; subst hj
  refine ⟨fun a b ha hb h => ?_, h.symm, been _ pos h.symm⟩
  rcases Nat.lt_trichotomy a b with lt | e | lt
  · have := once a b lt h; omega
  · exact e
  · have := once b a lt h.symm; omega

end Fish
