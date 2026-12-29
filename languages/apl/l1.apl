⍝ L1 in one line (LG3; docs/l1.md §9).
⍝
⍝ On the left, how many cards each seat holds. On the right, a table of 1s and 0s: a row for each card
⍝ in play, a column for each seat that holds cards, and a 1 where the seat may hold the card.
⍝
⍝ Read it from the right. +⌿⍵ adds up the columns, and n÷ that is how far each one has to grow.
⍝ Multiply the columns by it and call the table t. +/t adds up its rows, and t is divided by that.
⍝ ⍣ does it again until two tables in a row are the same. The two ⍴ only lay a list out in the
⍝ table's shape.
⍝
⍝ Same is what ≡ means in standard APL: equal to 1 part in 1e14. There the line ends in ⍣≡. The small
⍝ APL this was run in takes ≡ to the last digit, and the last digit seldom settles.

Same←{∧/,(|⍺-⍵)≤1e¯14×(|⍺)⌈|⍵}
L1←{n←⍺ ⋄ {t÷⍉(⌽⍴t)⍴+/t←⍵×(⍴⍵)⍴n÷+⌿⍵}⍣Same⊢⍵}
