/-
The second half of the ring theorem: nothing but a ring splits the deals (LG7; docs/common.md §2).
-/
import Loops

namespace Fish

open Classical

variable {k n : Nat} {P : Position k n} {X Y : Deal k n}

/-- How many cards two deals place differently. -/
noncomputable def apart (X Y : Deal k n) : Nat := count fun c => X c ≠ Y c

/-- `Y` is `X` with one card a seat moved on along `t`, which goes round all the seats. `g s` is
the card that leaves seat `s`. -/
structure Turned (X Y : Deal k n) (t : Fin k → Fin k) (g : Fin k → Fin n) : Prop where
  from_ : ∀ s, X (g s) = s
  to : ∀ s, Y (g s) = t s
  stay : ∀ c, (∀ s, c ≠ g s) → Y c = X c
  inj : ∀ a b, t a = t b → a = b
  least : ∀ T : Fin k → Prop, (∃ u, T u) → (∀ u, T u → T (t u)) → ∀ u, T u
  moves : ∀ s, t s ≠ s

/-- Two deals that are not joined, and differ as little as any such two, differ by one card a seat
going once round all the seats. -/
theorem turned (hX : Fits P X) (hY : Fits P Y) (not : ¬ Joined P X Y)
    (near : ∀ A B, Fits P A → Fits P B → ¬ Joined P A B → apart X Y ≤ apart A B) :
    ∃ t g, Turned X Y t g := by
  obtain ⟨c₀, hc₀⟩ : ∃ c, X c ≠ Y c := Classical.byContradiction fun no => by
    have : X = Y := funext fun c => Classical.byContradiction fun h => no ⟨c, h⟩
    exact not (this ▸ .here)
  -- The seats some card leaves. A seat that a card comes to is one, since hands keep their size.
  let O : Fin k → Prop := fun u => ∃ c, X c = u ∧ Y c ≠ u
  have into : ∀ c, X c ≠ Y c → O (Y c) := fun c hc => Classical.byContradiction fun no => by
    have := count_add (r := fun a => Y a = Y c) (p := fun a => X a = Y c)
      (q := fun a => Y a = Y c ∧ X a ≠ Y c)
      (fun a => ⟨fun h => (em (X a = Y c)).imp id fun g => ⟨h, g⟩, fun h => h.elim
        (fun h => Classical.byContradiction fun g => no ⟨a, h, g⟩) (·.1)⟩) (fun a h g => g.2 h)
    have := count_pos.2 (⟨c, rfl, hc⟩ : ∃ a, Y a = Y c ∧ X a ≠ Y c)
    have a := held_eq X (Y c)
    have b := held_eq Y (Y c)
    rw [hX.2] at a
    rw [hY.2] at b
    omega
  let g : Fin k → Fin n := fun u => if h : O u then h.choose else c₀
  let t : Fin k → Fin k := fun u => Y (g u)
  have hg : ∀ u, O u → X (g u) = u ∧ Y (g u) ≠ u := fun u h => by
    simp only [g, dif_pos h]; exact h.choose_spec
  have on : ∀ u, O u → O (t u) := fun u h =>
    into (g u) fun e => (hg u h).2 (e ▸ (hg u h).1)
  obtain ⟨S, sub, some_, onS, least⟩ := exists_round (count O) O (Nat.le_refl _)
    ⟨X c₀, c₀, rfl, fun h => hc₀ h.symm⟩ on
  obtain ⟨surj, inj⟩ := round_bijective some_ onS least
  have hS := fun u (h : S u) => hg u (sub u h)
  -- Move the cards of that one loop.
  let Z : Deal k n := fun c => if ∃ u, S u ∧ c = g u then Y c else X c
  have moved : ∀ u, S u → Z (g u) = Y (g u) := fun u h => if_pos ⟨u, h, rfl⟩
  have still : ∀ c, (∀ u, S u → c ≠ g u) → Z c = X c := fun c h =>
    if_neg fun ⟨u, hu, e⟩ => h u hu e
  have hZ : Fits P Z := by
    refine ⟨fun c => ?_, fun u => ?_⟩
    · by_cases h : ∃ u, S u ∧ c = g u
      · obtain ⟨u, hu, rfl⟩ := h
        rw [moved u hu]; exact hY.1 _
      · rw [still c fun u hu e => h ⟨u, hu, e⟩]; exact hX.1 _
    · rw [← hX.2]
      exact held_trade S t id g (fun _ _ _ _ h => h) onS inj surj (fun u h => (hS u h).1) moved
        still u
  obtain ⟨w, hw⟩ := some_
  -- It is nearer to `Y`, so it is joined to it.
  have zy : Joined P Z Y := Classical.byContradiction fun h => by
    have := near Z Y hZ hY h
    have := count_add (r := fun c => X c ≠ Y c) (p := fun c => Z c ≠ Y c)
      (q := fun c => ∃ u, S u ∧ c = g u) (fun c => ?_) (fun c h ⟨u, hu, e⟩ => ?_)
    · have := count_pos.2 (⟨g w, w, hw, rfl⟩ : ∃ c, ∃ u, S u ∧ c = g u)
      unfold apart at *
      omega
    · by_cases h : ∃ u, S u ∧ c = g u
      · obtain ⟨u, hu, rfl⟩ := h
        exact ⟨fun _ => .inr ⟨u, hu, rfl⟩, fun _ e => (hS u hu).2 (e ▸ (hS u hu).1)⟩
      · rw [still c fun u hu e => h ⟨u, hu, e⟩]
        exact ⟨.inl, fun g => g.resolve_right h⟩
    · subst e; exact h (moved u hu)
  -- If the loop missed a seat, that seat could not tell.
  have all : ∀ u, S u := fun u => Classical.byContradiction fun no => by
    refine not (.trans (.step .here hZ ⟨u, fun c => ?_⟩) zy)
    by_cases h : ∃ u, S u ∧ c = g u
    · obtain ⟨m, hm, rfl⟩ := h
      rw [moved m hm, (hS m hm).1]
      exact ⟨fun e => absurd (e ▸ hm) no, fun e => absurd (e ▸ onS m hm) no⟩
    · rw [still c fun u hu e => h ⟨u, hu, e⟩]
  -- If other cards were left, it would be nearer to `X` too.
  have same : Z = Y := Classical.byContradiction fun ne => by
    obtain ⟨a, ha⟩ : ∃ c, Z c ≠ Y c := Classical.byContradiction fun no =>
      ne (funext fun c => Classical.byContradiction fun h => no ⟨c, h⟩)
    have xz : Joined P X Z := Classical.byContradiction fun h => by
      have := near X Z hX hZ h
      have := count_add (r := fun c => X c ≠ Y c) (p := fun c => X c ≠ Z c)
        (q := fun c => Z c ≠ Y c) (fun c => ?_) (fun c h h2 => ?_)
      · have := count_pos.2 (⟨a, ha⟩ : ∃ c, Z c ≠ Y c)
        unfold apart at *
        omega
      · by_cases h : ∃ u, S u ∧ c = g u
        · obtain ⟨u, hu, rfl⟩ := h
          simp [moved u hu]
        · simp [still c fun u hu e => h ⟨u, hu, e⟩]
      · by_cases h' : ∃ u, S u ∧ c = g u
        · obtain ⟨u, hu, rfl⟩ := h'
          exact h2 (moved u hu)
        · exact h (still c fun u hu e => h' ⟨u, hu, e⟩).symm
    exact not (xz.trans zy)
  refine ⟨t, g, fun u => (hS u (all u)).1, fun _ => rfl, fun c h => ?_,
    fun a b => inj a b (all a) (all b), fun T hT onT u => least T hT onT (fun u _ => all u) u (all u),
    fun u => (hS u (all u)).2⟩
  rw [← same]
  exact still c fun u _ => h u

section moves

variable {t : Fin k → Fin k} {g : Fin k → Fin n}

/-- What the seats along the turn are: `p j` is the seat `j` steps on from `s`. -/
theorem Turned.places (T : Turned X Y t g) (s : Fin k) :
    (∀ i j, i < k → j < k → along t s i = along t s j → i = j) ∧ along t s k = s ∧
      ∀ u, ∃ j, j < k ∧ along t s j = u :=
  along_round T.inj T.least s

/-- A short cut. A card `d` at `s` goes to the seat `m` steps on, and the cards from there back to
`s` move on by one. The deal fits, and the seat after `s` cannot tell. -/
theorem Turned.short (T : Turned X Y t g) (hX : Fits P X) (hY : Fits P Y) {s : Fin k} {d : Fin n}
    (hd : X d = s) (own : ∀ u, u ≠ s → d ≠ g u) {m : Nat} (two : 2 ≤ m) (lt : m < k)
    (may : P.may d (along t s m) = true) :
    ∃ W, Fits P W ∧ Step X W ∧ W d = along t s m ∧
      (∀ j, m ≤ j → j < k → W (g (along t s j)) = along t s (j + 1)) ∧
      ∀ c, c ≠ d → (∀ j, m ≤ j → j < k → c ≠ g (along t s j)) → W c = X c := by
  obtain ⟨once, home, _⟩ := T.places s
  have apart_ : ∀ j, m ≤ j → j < k → g (along t s j) ≠ d := fun j hj hk h =>
    own _ (fun e => by have := once j 0 hk (by omega) e; omega) h.symm
  let W : Deal k n := fun c => if c = d then along t s m else
    if ∃ j, m ≤ j ∧ j < k ∧ c = g (along t s j) then Y c else X c
  have w1 : W d = along t s m := if_pos rfl
  have w2 : ∀ j, m ≤ j → j < k → W (g (along t s j)) = along t s (j + 1) := fun j hj hk => by
    simp only [W, if_neg (apart_ j hj hk)]
    rw [if_pos ⟨j, hj, hk, rfl⟩, T.to]; rfl
  have w3 : ∀ c, c ≠ d → (∀ j, m ≤ j → j < k → c ≠ g (along t s j)) → W c = X c :=
    fun c h h' => by
      simp only [W, if_neg h]
      exact if_neg fun ⟨j, hj, hk, e⟩ => h' j hj hk e
  refine ⟨W, ⟨fun c => ?_, fun u => ?_⟩, ⟨along t s 1, fun c => ?_⟩, w1, w2, w3⟩
  · by_cases h : c = d
    · rw [h, w1]; exact may
    · by_cases h' : ∃ j, m ≤ j ∧ j < k ∧ c = g (along t s j)
      · obtain ⟨j, hj, hk, rfl⟩ := h'
        have := hY.1 (g (along t s j))
        rw [w2 j hj hk]; rwa [T.to] at this
      · rw [w3 c h fun j hj hk e => h' ⟨j, hj, hk, e⟩]; exact hX.1 c
  · -- The loop: `s`, then the seats from `m` steps on.
    rw [← hX.2]
    have pos : 0 < k - m + 1 := by omega
    refine held_trade (L := k - m + 1) (fun _ => True) next
      (fun i => if i.1 = 0 then s else along t s (m + i.1 - 1))
      (fun i => if i.1 = 0 then d else g (along t s (m + i.1 - 1)))
      ?_ (fun _ _ => trivial) (fun i j _ _ => next_inj i j)
      (fun j _ => (surjective next_inj j).imp fun _ h => ⟨trivial, h⟩) ?_ ?_ ?_ u
    · intro i j _ _ h
      have := i.2; have := j.2
      by_cases hi : i.1 = 0 <;> by_cases hj : j.1 = 0
      · exact Fin.ext (by omega)
      · simp only [hi, hj, if_true, if_false] at h
        have := once 0 (m + j.1 - 1) (by omega) (by omega) h; omega
      · simp only [hi, hj, if_true, if_false] at h
        have := once (m + i.1 - 1) 0 (by omega) (by omega) h; omega
      · simp only [hi, hj, if_false] at h
        have := once _ _ (by omega) (by omega) h
        exact Fin.ext (by omega)
    · intro i _
      by_cases hi : i.1 = 0
      · simp only [hi, if_true]; exact hd
      · simp only [hi, if_false]; exact T.from_ _
    · intro i _
      have := i.2
      by_cases hi : i.1 = 0
      · have hn : (next i).1 = 1 := by rw [next_val, if_neg (by omega)]; omega
        simp only [hi, hn, if_true]
        rw [w1, if_neg (by omega)]
        rfl
      · simp only [hi, if_false]
        rw [w2 _ (by omega) (by omega), next_val]
        by_cases he : i.1 + 1 = k - m + 1
        · rw [if_pos he, if_pos rfl, show m + i.1 - 1 + 1 = k by omega, home]
        · rw [if_neg he, if_neg (by omega), show m + (i.1 + 1) - 1 = m + i.1 - 1 + 1 by omega]
    · intro c hc
      refine w3 c ?_ fun j hj hk e => ?_
      · simpa using hc ⟨0, pos⟩ trivial
      · have := hc ⟨j - m + 1, by omega⟩ trivial
        simp only [Nat.add_eq_zero_iff, Nat.one_ne_zero, and_false, if_false] at this
        rw [show m + (j - m + 1) - 1 = j by omega] at this
        exact this e
  · -- The seat after `s` keeps its cards.
    by_cases h : c = d
    · subst h
      rw [w1, hd]
      exact ⟨fun e => by have := once 0 1 (by omega) (by omega) e; omega,
        fun e => by have := once m 1 (by omega) (by omega) e; omega⟩
    · by_cases h' : ∃ j, m ≤ j ∧ j < k ∧ c = g (along t s j)
      · obtain ⟨j, hj, hk, rfl⟩ := h'
        rw [w2 j hj hk, T.from_]
        refine ⟨fun e => by have := once j 1 hk (by omega) e; omega, fun e => ?_⟩
        by_cases he : j + 1 = k
        · rw [he, home] at e
          have := once 0 1 (by omega) (by omega) e; omega
        · have := once (j + 1) 1 (by omega) (by omega) e; omega
      · rw [w3 c h fun j hj hk e => h' ⟨j, hj, hk, e⟩]

/-- Step 4 of the page: the card that leaves `s` may be with `s` and the next seat only. -/
theorem Turned.own_card (T : Turned X Y t g) (hX : Fits P X) (hY : Fits P Y)
    (not : ¬ Joined P X Y) (s u : Fin k) (may : P.may (g s) u = true) : u = s ∨ u = t s := by
  obtain ⟨once, home, every⟩ := T.places s
  obtain ⟨m, lt, rfl⟩ := every u
  by_cases h0 : m = 0
  · exact .inl (h0 ▸ rfl)
  by_cases h1 : m = 1
  · exact .inr (h1 ▸ rfl)
  exfalso
  have g_inj : ∀ a b, g a = g b → a = b := fun a b h => by rw [← T.from_ a, h, T.from_]
  obtain ⟨W, hW, step, w1, w2, w3⟩ := T.short hX hY (T.from_ s) (fun u hu h => hu (g_inj _ _ h).symm)
    (by omega : 2 ≤ m) lt may
  refine not (.step (.step .here hW step) hY ⟨s, fun c => ?_⟩)
  have zero : along t s 0 = s := rfl
  by_cases h : c = g s
  · subst h
    rw [w1, T.to]
    exact ⟨fun e => by have := once m 0 lt (by omega) e; omega, fun e => absurd e (T.moves s)⟩
  by_cases h' : ∃ j, m ≤ j ∧ j < k ∧ c = g (along t s j)
  · obtain ⟨j, hj, hk, rfl⟩ := h'
    rw [w2 j hj hk, T.to]; rfl
  rw [w3 c h fun j hj hk e => h' ⟨j, hj, hk, e⟩]
  by_cases hc : ∃ v, c = g v
  · obtain ⟨v, rfl⟩ := hc
    obtain ⟨j, hk, rfl⟩ := every v
    have hj : j < m := Classical.byContradiction fun g => h' ⟨j, by omega, hk, rfl⟩
    have hj0 : j ≠ 0 := fun e => h (e ▸ rfl)
    rw [T.from_, T.to]
    exact ⟨fun e => by have := once j 0 hk (by omega) e; omega,
      fun e => by have := once (j + 1) 0 (by omega) (by omega) e; omega⟩
  · rw [T.stay c fun v e => hc ⟨v, e⟩]

/-- Step 2 of the page: a card that stays may be with its seat and the two beside it only. -/
theorem Turned.other_card (T : Turned X Y t g) (hX : Fits P X) (hY : Fits P Y)
    (not : ¬ Joined P X Y) (d : Fin n) (hd : ∀ v, d ≠ g v) (u : Fin k) (may : P.may d u = true) :
    u = X d ∨ u = t (X d) ∨ t u = X d := by
  obtain ⟨once, home, every⟩ := T.places (X d)
  obtain ⟨m, lt, rfl⟩ := every u
  by_cases h0 : m = 0
  · exact .inl (h0 ▸ rfl)
  by_cases h1 : m = 1
  · exact .inr (.inl (h1 ▸ rfl))
  by_cases h2 : m + 1 = k
  · refine .inr (.inr ?_)
    show along t (X d) (m + 1) = X d
    rw [h2, home]
  exfalso
  obtain ⟨W, hW, step, w1, w2, w3⟩ := T.short hX hY rfl (fun u _ => hd u) (by omega : 2 ≤ m) lt may
  refine not (.step (.step .here hW step) hY ⟨along t (X d) (k - 1), fun c => ?_⟩)
  by_cases h : c = d
  · subst h
    rw [w1, T.stay c hd]
    exact ⟨fun e => by have := once m (k - 1) lt (by omega) e; omega,
      fun e => by have := once 0 (k - 1) (by omega) (by omega) e; omega⟩
  by_cases h' : ∃ j, m ≤ j ∧ j < k ∧ c = g (along t (X d) j)
  · obtain ⟨j, hj, hk, rfl⟩ := h'
    rw [w2 j hj hk, T.to]; rfl
  rw [w3 c h fun j hj hk e => h' ⟨j, hj, hk, e⟩]
  by_cases hc : ∃ v, c = g v
  · obtain ⟨v, rfl⟩ := hc
    obtain ⟨j, hk, rfl⟩ := every v
    have hj : j < m := Classical.byContradiction fun g => h' ⟨j, by omega, hk, rfl⟩
    rw [T.from_, T.to]
    exact ⟨fun e => by have := once j (k - 1) hk (by omega) e; omega,
      fun e => by have := once (j + 1) (k - 1) (by omega) (by omega) e; omega⟩
  · rw [T.stay c fun v e => hc ⟨v, e⟩]

/-- Step 3 of the page: and not with both of those, unless they are one seat. -/
theorem Turned.not_both (T : Turned X Y t g) (hX : Fits P X) (hY : Fits P Y)
    (not : ¬ Joined P X Y) (d : Fin n) (hd : ∀ v, d ≠ g v) (w : Fin k) (before : t w = X d)
    (may : P.may d w = true) (may' : P.may d (t (X d)) = true) : w = t (X d) := by
  refine Classical.byContradiction fun ne => ?_
  have dY : Y d = X d := T.stay d hd
  have w_ne : w ≠ X d := fun e => T.moves w (before.trans e.symm)
  have t_ne : t (X d) ≠ X d := T.moves (X d)
  have g_inj : ∀ a b, g a = g b → a = b := fun a b h => by rw [← T.from_ a, h, T.from_]
  -- `d` trades with the card before it, and at the other end with the card after it.
  let A : Deal k n := fun c => if c = d then w else if c = g w then X d else X c
  let B : Deal k n := fun c => if c = d then t (X d) else if c = g (X d) then X d else Y c
  have a1 : A d = w := if_pos rfl
  have a2 : A (g w) = X d := by simp only [A, if_neg (hd w).symm, if_true]
  have a3 : ∀ c, c ≠ d → c ≠ g w → A c = X c := fun c h h' => by simp only [A, if_neg h, if_neg h']
  have b1 : B d = t (X d) := if_pos rfl
  have b2 : B (g (X d)) = X d := by simp only [B, if_neg (hd (X d)).symm, if_true]
  have b3 : ∀ c, c ≠ d → c ≠ g (X d) → B c = Y c := fun c h h' => by
    simp only [B, if_neg h, if_neg h']
  have hA : Fits P A := by
    refine ⟨fun c => ?_, fun u => ?_⟩
    · by_cases h : c = d
      · rw [h, a1]; exact may
      · by_cases h' : c = g w
        · have := hY.1 (g w)
          rw [h', a2]; rwa [T.to, before] at this
        · rw [a3 c h h']; exact hX.1 c
    · rw [← hX.2]
      exact held_swap d (g w) (by rw [T.from_]; exact w_ne.symm) (by rw [a1, T.from_]) a2 a3 u
  have hB : Fits P B := by
    refine ⟨fun c => ?_, fun u => ?_⟩
    · by_cases h : c = d
      · rw [h, b1]; exact may'
      · by_cases h' : c = g (X d)
        · have := hX.1 (g (X d))
          rw [h', b2]; rwa [T.from_] at this
        · rw [b3 c h h']; exact hY.1 c
    · rw [← hY.2]
      exact held_swap d (g (X d)) (by rw [T.to, dY]; exact t_ne.symm) (by rw [b1, T.to])
        (by rw [b2, dY]) b3 u
  refine not (.step (.step (.step .here hA ⟨t (X d), fun c => ?_⟩) hB ⟨X d, fun c => ?_⟩) hY
    ⟨w, fun c => ?_⟩)
  · by_cases h : c = d
    · subst h; rw [a1]
      exact ⟨fun e => absurd e.symm t_ne, fun e => absurd e ne⟩
    · by_cases h' : c = g w
      · subst h'; rw [a2, T.from_]
        exact ⟨fun e => absurd e ne, fun e => absurd e.symm t_ne⟩
      · rw [a3 c h h']
  · by_cases h : c = d
    · subst h; rw [a1, b1]
      exact ⟨fun e => absurd e w_ne, fun e => absurd e t_ne⟩
    · by_cases h' : c = g w
      · subst h'
        rw [a2, b3 _ h fun e => w_ne (g_inj _ _ e), T.to, before]
      · rw [a3 c h h']
        by_cases h2 : c = g (X d)
        · rw [h2, b2, T.from_]
        · rw [b3 c h h2]
          by_cases hc : ∃ v, c = g v
          · obtain ⟨v, rfl⟩ := hc
            rw [T.from_, T.to]
            exact ⟨fun e => absurd (e ▸ rfl) h2,
              fun e => absurd (T.inj _ _ (e.trans before.symm) ▸ rfl) h'⟩
          · rw [T.stay c fun v e => hc ⟨v, e⟩]
  · by_cases h : c = d
    · subst h; rw [b1, dY]
      exact ⟨fun e => absurd e.symm ne, fun e => absurd e.symm w_ne⟩
    · by_cases h' : c = g (X d)
      · subst h'; rw [b2, T.to]
        exact ⟨fun e => absurd e.symm w_ne, fun e => absurd e.symm ne⟩
      · rw [b3 c h h']

end moves

/-- Of the pairs of fitting deals that are not joined, some pair differs least. -/
theorem exists_nearest : ∀ (m : Nat) (X Y : Deal k n), apart X Y ≤ m → Fits P X → Fits P Y →
    ¬ Joined P X Y → ∃ X Y, Fits P X ∧ Fits P Y ∧ ¬ Joined P X Y ∧
      ∀ A B, Fits P A → Fits P B → ¬ Joined P A B → apart X Y ≤ apart A B := by
  intro m
  induction m with
  | zero => intro X Y h hX hY not; exact ⟨X, Y, hX, hY, not, fun _ _ _ _ _ => by omega⟩
  | succ m ih =>
    intro X Y h hX hY not
    by_cases nearer : ∃ A B, Fits P A ∧ Fits P B ∧ ¬ Joined P A B ∧ apart A B < apart X Y
    · obtain ⟨A, B, hA, hB, not', lt⟩ := nearer
      exact ih A B (by omega) hA hB not'
    · refine ⟨X, Y, hX, hY, not, fun A B hA hB not' => ?_⟩
      exact Classical.byContradiction fun g => nearer ⟨A, B, hA, hB, not', by omega⟩

theorem Possible.may {c : Fin n} {s : Fin k} : Possible P c s → P.may c s = true
  | ⟨_, h, e⟩ => e ▸ h.1 c

/-- Nothing but a ring splits the deals. -/
theorem split_rings (split : Splits P) : ∃ seat, IsRing P seat := by
  obtain ⟨X, Y, hX, hY, not⟩ := split
  obtain ⟨X, Y, hX, hY, not, near⟩ := exists_nearest _ X Y (Nat.le_refl _) hX hY not
  obtain ⟨t, g, T⟩ := turned hX hY not near
  obtain ⟨c₀⟩ : Nonempty (Fin k) := Classical.byContradiction fun no => not <| by
    have : X = Y := funext fun c => absurd ⟨X c⟩ no
    exact this ▸ .here
  obtain ⟨once, home, every⟩ := T.places c₀
  let seat : Fin k → Fin k := fun i => along t c₀ i.1
  have on : ∀ i, seat (next i) = t (seat i) := fun i => by
    have := i.2
    show along t c₀ (next i).1 = along t c₀ (i.1 + 1)
    rw [next_val]
    by_cases h : i.1 + 1 = k
    · rw [if_pos h, h, home]; rfl
    · rw [if_neg h]
  have at_ : ∀ u, ∃ i, seat i = u := fun u => by
    obtain ⟨j, hj, h⟩ := every u; exact ⟨⟨j, hj⟩, h⟩
  have own : ∀ i, Between P seat (g (seat i)) i := fun i s => by
    rw [on]
    refine ⟨fun h => T.own_card hX hY not _ _ h.may, fun h => ?_⟩
    rcases h with rfl | rfl
    · exact ⟨X, hX, T.from_ _⟩
    · exact ⟨Y, hY, T.to _⟩
  refine ⟨seat, fun i j h => Fin.ext (once _ _ i.2 j.2 h), fun c doubt => ?_, fun i => ?_⟩
  · by_cases hc : ∃ v, c = g v
    · obtain ⟨v, rfl⟩ := hc
      obtain ⟨i, rfl⟩ := at_ v
      exact ⟨i, own i⟩
    · have hc : ∀ v, c ≠ g v := fun v h => hc ⟨v, h⟩
      have here : Possible P c (X c) := ⟨X, hX, rfl⟩
      obtain ⟨u, ne, hu⟩ : ∃ u, u ≠ X c ∧ Possible P c u := by
        obtain ⟨a, b, ne, ha, hb⟩ := doubt
        by_cases h : a = X c
        · exact ⟨b, fun e => ne (h.trans e.symm), hb⟩
        · exact ⟨a, h, ha⟩
      have near_ := fun u (h : Possible P c u) => T.other_card hX hY not c hc u h.may
      rcases (near_ u hu).resolve_left ne with rfl | before
      · obtain ⟨i, hi⟩ := at_ (X c)
        refine ⟨i, fun s => ?_⟩
        rw [on, hi]
        refine ⟨fun h => ?_, fun h => h.elim (· ▸ here) (· ▸ hu)⟩
        rcases near_ s h with e | e | e
        · exact .inl e
        · exact .inr e
        · exact .inr (T.not_both hX hY not c hc s e h.may hu.may)
      · obtain ⟨i, hi⟩ := at_ u
        refine ⟨i, fun s => ?_⟩
        rw [on, hi, before]
        refine ⟨fun h => ?_, fun h => h.elim (· ▸ hu) (· ▸ here)⟩
        rcases near_ s h with e | rfl | e
        · exact .inr e
        · exact .inl (T.not_both hX hY not c hc u before hu.may h.may).symm
        · exact .inl (T.inj _ _ (e.trans before.symm))
  · refine ⟨g (seat i), ⟨seat i, seat (next i), ?_, (own i _).2 (.inl rfl),
      (own i _).2 (.inr rfl)⟩, own i⟩
    rw [on]; exact (T.moves _).symm

end Fish
