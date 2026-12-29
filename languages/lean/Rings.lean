/-
The first half of the ring theorem: a ring splits the deals (LG7; docs/common.md §2).
-/
import Count

namespace Fish

open Classical

variable {k n : Nat} {P : Position k n} {seat : Fin k → Fin k}

/-- Every card is with a seat that some fitting deal puts it with. The hands may be of any size. -/
def Placed (P : Position k n) (d : Deal k n) : Prop := ∀ c, Possible P c (d c)

theorem Fits.placed {d : Deal k n} (h : Fits P d) : Placed P d := fun _ => ⟨d, h, rfl⟩

theorem Placed.may {d : Deal k n} (h : Placed P d) (c : Fin n) : P.may c (d c) = true := by
  obtain ⟨e, he, hc⟩ := h c
  exact hc ▸ he.1 c

/-- A card belongs to one pair of neighbours only. This is where three seats are needed. -/
theorem Between.unique (three : 3 ≤ k) (inj : ∀ i j, seat i = seat j → i = j) {c : Fin n}
    {i j : Fin k} (hi : Between P seat c i) (hj : Between P seat c j) : i = j := by
  have a := (hj (seat i)).1 ((hi _).2 (.inl rfl))
  have b := (hj (seat (next i))).1 ((hi _).2 (.inr rfl))
  rcases a with a | a
  · exact inj _ _ a
  · rcases b with b | b
    · have a := inj _ _ a
      have b := inj _ _ b
      exact absurd (a ▸ b) (next_next_ne three j)
    · exact next_inj _ _ (inj _ _ b)

/-- How many of the cards between place `i` and the next are with the next: `x_i` of the page. -/
noncomputable def onward (P : Position k n) (seat : Fin k → Fin k) (d : Deal k n) (i : Fin k) :
    Nat :=
  count fun c => Between P seat c i ∧ d c = seat (next i)

/-- What the next seat holds, whatever the deal: the cards that came on to it, those after it that
did not go on, and the cards that are not in doubt. -/
theorem held_next (three : 3 ≤ k) (ring : IsRing P seat) {d : Deal k n} (hd : Placed P d)
    (i : Fin k) :
    held d (seat (next i)) + onward P seat d (next i) =
      onward P seat d i + (count fun c => Between P seat c (next i)) +
        count fun c => ¬ InDoubt P c ∧ d c = seat (next i) := by
  obtain ⟨inj, doubt, _⟩ := ring
  have ne := next_ne (by omega : 2 ≤ k)
  -- The cards the seat holds are of three kinds.
  have kinds : (held d (seat (next i))) = onward P seat d i +
      ((count fun c => Between P seat c (next i) ∧ d c = seat (next i)) +
        count fun c => ¬ InDoubt P c ∧ d c = seat (next i)) := by
    rw [held_eq]
    have settled : ∀ c j, Between P seat c j → InDoubt P c := fun c j h =>
      ⟨seat j, seat (next j), fun e => ne j (inj _ _ e).symm, (h _).2 (.inl rfl),
        (h _).2 (.inr rfl)⟩
    rw [← count_add (r := fun c => (Between P seat c (next i) ∧ d c = seat (next i)) ∨
      (¬ InDoubt P c ∧ d c = seat (next i))) (fun _ => Iff.rfl)
      (fun c a b => b.1 (settled c _ a.1))]
    refine count_add (fun c => ⟨fun h => ?_, fun h => ?_⟩) (fun c a b => ?_)
    · by_cases hc : InDoubt P c
      · obtain ⟨j, hj⟩ := doubt c hc
        rcases (hj _).1 (h ▸ hd c) with e | e
        · exact .inr (.inl ⟨inj _ _ e ▸ hj, h⟩)
        · exact .inl ⟨next_inj _ _ (inj _ _ e) ▸ hj, h⟩
      · exact .inr (.inr ⟨hc, h⟩)
    · rcases h with h | h | h <;> exact h.2
    · rcases b with b | b
      · exact ne i (Between.unique three inj a.1 b.1).symm
      · exact b.1 (settled c _ a.1)
  -- The cards after the seat are with it or have gone on.
  have after : (count fun c => Between P seat c (next i)) =
      (count fun c => Between P seat c (next i) ∧ d c = seat (next i)) +
        onward P seat d (next i) := by
    refine count_add (fun c => ⟨fun h => ?_, fun h => h.elim (·.1) (·.1)⟩) (fun c a b => ?_)
    · exact ((h _).1 (hd c)).imp (fun e => ⟨h, e⟩) (fun e => ⟨h, e⟩)
    · exact ne (next i) (inj _ _ (a.2.symm.trans b.2)).symm
  omega

/-- A card that is not in doubt is with the same seat in every deal. -/
theorem settled_same {X Y : Deal k n} (hX : Placed P X) (hY : Placed P Y) (s : Fin k) :
    (count fun c => ¬ InDoubt P c ∧ X c = s) = count fun c => ¬ InDoubt P c ∧ Y c = s := by
  refine count_congr fun c => ?_
  refine and_congr_right fun hc => ?_
  have : X c = Y c := Classical.byContradiction fun h => hc ⟨_, _, h, hX c, hY c⟩
  rw [this]

/-- If two fitting deals have the same number at one place, they have at every place. -/
theorem onward_round (three : 3 ≤ k) (ring : IsRing P seat) {X Y : Deal k n} (hX : Fits P X)
    (hY : Fits P Y) {i : Fin k} (h : onward P seat X i = onward P seat Y i) (j : Fin k) :
    onward P seat X j = onward P seat Y j := by
  refine all_round (p := fun j => onward P seat X j = onward P seat Y j) (fun i h => ?_) h j
  have a := held_next three ring hX.placed i
  have b := held_next three ring hY.placed i
  rw [hX.2] at a
  rw [hY.2] at b
  have := settled_same hX.placed hY.placed (seat (next i))
  have h : onward P seat X i = onward P seat Y i := h
  show onward P seat X (next i) = onward P seat Y (next i)
  omega

/-- A step leaves the numbers alone. -/
theorem onward_step (three : 3 ≤ k) (ring : IsRing P seat) {X Y : Deal k n} (hX : Fits P X)
    (hY : Fits P Y) (step : Step X Y) (j : Fin k) : onward P seat X j = onward P seat Y j := by
  obtain ⟨s, hs⟩ := step
  obtain ⟨m, rfl⟩ := surjective ring.1 s
  obtain ⟨i, rfl⟩ := surjective next_inj m
  exact onward_round three ring hX hY (i := i)
    (count_congr fun c => and_congr_right fun _ => hs c) j

theorem onward_joined (three : 3 ≤ k) (ring : IsRing P seat) {X Y : Deal k n} (hX : Fits P X)
    (h : Joined P X Y) (j : Fin k) : onward P seat X j = onward P seat Y j := by
  induction h with
  | here => rfl
  | step hj hZ hs ih => exact ih.trans (onward_step three ring (hj.fits hX) hZ hs j)

/-- If one card between every two neighbours moves on, no hand changes its size. -/
theorem all_move_on (three : 3 ≤ k) (ring : IsRing P seat) {X : Deal k n} (hX : Fits P X)
    (e : Fin k → Fin n) (he : ∀ i, Between P seat (e i) i) (at_ : ∀ i, X (e i) = seat i) :
    ∃ Z, Fits P Z ∧ ∀ i, onward P seat Z i = onward P seat X i + 1 := by
  have inj := ring.1
  have uniq := fun {c} {i j : Fin k} => Between.unique (P := P) (c := c) (i := i) (j := j) three inj
  have ne := next_ne (by omega : 2 ≤ k)
  let Z : Deal k n := fun c => if h : ∃ i, c = e i then seat (next h.choose) else X c
  have moved : ∀ i, Z (e i) = seat (next i) := fun i => by
    have h : ∃ j, e i = e j := ⟨i, rfl⟩
    have same : e i = e h.choose := h.choose_spec
    have on : Between P seat (e i) h.choose := by
      have := he h.choose
      rwa [← same] at this
    have : h.choose = i := uniq on (he i)
    simp only [Z, dif_pos h, this]
  have stays : ∀ c, (∀ i, c ≠ e i) → Z c = X c := fun c h => by
    have no : ¬ ∃ i, c = e i := fun ⟨i, hi⟩ => h i hi
    simp only [Z, dif_neg no]
  have placed : Placed P Z := fun c => by
    by_cases h : ∃ i, c = e i
    · obtain ⟨i, rfl⟩ := h
      exact moved i ▸ (he i _).2 (.inr rfl)
    · exact stays c (fun i hi => h ⟨i, hi⟩) ▸ hX.placed c
  have more : ∀ i, onward P seat Z i = onward P seat X i + 1 := fun i => by
    refine count_succ (e i) (fun c => ⟨fun h => ?_, fun h => ?_⟩)
      (fun h => ne i (inj _ _ ((at_ i).symm.trans h.2)).symm)
    · by_cases hc : ∃ j, c = e j
      · obtain ⟨j, rfl⟩ := hc
        exact .inr (uniq (he j) h.1 ▸ rfl)
      · exact .inl ⟨h.1, stays c (fun j hj => hc ⟨j, hj⟩) ▸ h.2⟩
    · rcases h with h | rfl
      · refine ⟨h.1, ?_⟩
        by_cases hc : ∃ j, c = e j
        · obtain ⟨j, rfl⟩ := hc
          exact uniq (he j) h.1 ▸ moved j
        · exact (stays c fun j hj => hc ⟨j, hj⟩).trans h.2
      · exact ⟨he i, moved i⟩
  refine ⟨Z, ⟨placed.may, fun s => ?_⟩, more⟩
  obtain ⟨m, rfl⟩ := surjective inj s
  obtain ⟨i, rfl⟩ := surjective next_inj m
  have a := held_next three ring hX.placed i
  have b := held_next three ring placed i
  have := settled_same hX.placed placed (seat (next i))
  have := more i
  have := more (next i)
  rw [← hX.2]
  omega

/-- A ring splits the deals. -/
theorem ring_splits (three : 3 ≤ k) (ring : IsRing P seat) : Splits P := by
  refine Classical.byContradiction fun whole => ?_
  -- Otherwise every fitting deal has the same number at every place.
  have same : ∀ X Y, Fits P X → Fits P Y → ∀ i, onward P seat X i = onward P seat Y i :=
    fun X Y hX hY i => onward_joined three ring hX
      (Classical.byContradiction fun h => whole ⟨X, Y, hX, hY, h⟩) i
  have ne := next_ne (by omega : 2 ≤ k)
  have between := fun i => (ring.2.2 i).imp fun _ h => h.2
  -- Some deal has a card between any two neighbours that has not gone on, so every deal has one.
  have waiting : ∀ X, Fits P X → ∀ i, ∃ c, Between P seat c i ∧ X c = seat i := fun X hX i => by
    obtain ⟨c, hc⟩ := between i
    obtain ⟨Y, hY, at_⟩ := (hc (seat i)).2 (.inl rfl)
    have few : onward P seat Y i < count fun c => Between P seat c i := by
      have := count_add (r := fun c => Between P seat c i)
        (p := fun c => Between P seat c i ∧ Y c = seat (next i))
        (q := fun c => Between P seat c i ∧ Y c ≠ seat (next i))
        (fun c => by by_cases h : Y c = seat (next i) <;> simp [h]) (fun c a b => b.2 a.2)
      have := count_pos.2 (⟨c, hc, fun e => ne i (ring.1 _ _ (at_.symm.trans e)).symm⟩ :
        ∃ c, Between P seat c i ∧ Y c ≠ seat (next i))
      unfold onward
      omega
    rw [← same X Y hX hY i] at few
    obtain ⟨c, hc, not⟩ := exists_of_count_lt few
    exact ⟨c, hc, ((hc _).1 (hX.placed c)).resolve_right fun h => not ⟨hc, h⟩⟩
  -- Move all of those on: the deal still fits, and its numbers are one higher.
  have i : Fin k := ⟨0, by omega⟩
  obtain ⟨_, hc⟩ := between i
  obtain ⟨X, hX, _⟩ := (hc (seat i)).2 (.inl rfl)
  obtain ⟨Z, hZ, more⟩ := all_move_on three ring hX (fun i => (waiting X hX i).choose)
    (fun i => (waiting X hX i).choose_spec.1) (fun i => (waiting X hX i).choose_spec.2)
  have := same X Z hX hZ i
  have := more i
  omega

end Fish
