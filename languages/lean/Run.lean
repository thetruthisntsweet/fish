/-
Reads small positions and answers with the definitions of Ring.lean (LG7). A line holds the number of
seats, the number of cards, for each card the seats it may be with as a mask, and the hand sizes.
The answer: the sizes of the groups, "split" or "whole", and the seats round a ring or "none".
-/
import Small

open Fish

def Position.read (line : String) : Option ((k : Nat) × (n : Nat) × Position k n) := do
  let numbers := line.splitToList (· == ' ') |>.filterMap (·.toNat?)
  match numbers with
  | k :: n :: rest =>
    if rest.length = n + k then
      let a := rest.toArray
      some ⟨k, n, ⟨fun c s => (a[c.1]!).testBit s.1, fun s => a[n + s.1]!⟩⟩
    else none
  | _ => none

def answer {k n : Nat} (P : Position k n) : Option String := do
  let F := fitting P
  let groups ← parts P F F.length
  let sizes := (groups.map List.length).mergeSort (· ≥ ·)
  let split ← splits P
  let ring := match findRing F with
    | none => "none"
    | some seat => " ".intercalate ((List.finRange k).map fun i => toString (seat i).1)
  some s!"{sizes}|{if split then "split" else "whole"}|{ring}"

partial def main : IO Unit := do
  let line ← (← IO.getStdin).getLine
  if line.isEmpty then return
  match Position.read line.trimAscii.toString with
  | none => IO.println "unreadable"
  | some ⟨_, _, P⟩ => IO.println ((answer P).getD "no answer")
  main
