⍝ How many passes the same scaling takes when it stops where the Python does: rows first, then
⍝ until every column is within 1e¯9 of its hand size. A pass is a step on the rows.

Rows←{⍵÷⍉(⌽⍴⍵)⍴+/⍵}
Passes←{n←⍺ ⋄ 0{1e¯9≥⌈/|n-+⌿⍵:⍺+1 ⋄ (⍺+1)∇(Rows ⍵×(⍴⍵)⍴n÷+⌿⍵)}(Rows ⍵)}
