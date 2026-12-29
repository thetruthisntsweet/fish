// What the fast program leaves out is impossible (LG8; docs/deduction.md).

include "Deals.dfy"

// The card is the only one that meets fact i in this deal.
predicate Alone(P: Position, d: Deal, i: nat, e: nat)
  requires i < |P.needs| && e < |d|
{
  && e in P.needs[i].cards && d[e] == P.needs[i].seat
  && forall x :: x in P.needs[i].cards && x < |d| && d[x] == P.needs[i].seat ==> x == e
}

// If card c comes to seat t, card e of that seat may leave for it: unless e is the only one that
// meets a fact, and c would not meet it instead.
predicate Push(P: Position, d: Deal, c: nat, t: nat, e: nat)
{
  && e < |d| && d[e] == t
  && forall i :: 0 <= i < |P.needs| && Alone(P, d, i, e) ==> c in P.needs[i].cards
}

type Arrival = (nat, nat)  // a card and the seat it comes to

// Everything that can follow from what is in A is in A, and the card c0 never has to leave.
predicate Closed(P: Position, d: Deal, c0: nat, A: set<Arrival>)
{
  && (forall a :: a in A ==> a.0 < |P.may| && a.1 in P.may[a.0])
  && (forall a, e: nat :: a in A && Push(P, d, a.0, a.1, e) ==> e != c0)
  && (forall a, e: nat, u: nat :: a in A && Push(P, d, a.0, a.1, e) && e < |P.may| && u in P.may[e]
        && u != d[e] ==> (e, u) in A)
}

// ---------------------------------------------------------------- counting

function At(d: Deal, T: set<nat>): set<nat> { set c | 0 <= c < |d| && d[c] in T }

lemma HeldIsAt(d: Deal, s: nat)
  ensures |At(d, {s})| == Held(d, s)
{
  if |d| == 0 {
    assert At(d, {s}) == {};
  } else {
    var last := |d| - 1;
    var rest := d[..last];
    HeldIsAt(rest, s);
    HeldLast(d, s);
    if d[last] == s {
      assert At(d, {s}) == At(rest, {s}) + {last};
    } else {
      assert At(d, {s}) == At(rest, {s});
    }
  }
}

lemma HeldLast(d: Deal, s: nat)
  requires |d| > 0
  ensures Held(d, s) == Held(d[..|d| - 1], s) + if d[|d| - 1] == s then 1 else 0
{
  if |d| > 1 {
    HeldLast(d[1..], s);
    assert d[1..][..|d| - 2] == d[..|d| - 1][1..];
  }
}

// Seats that hold as many cards in two deals hold as many between them.
lemma SameTogether(d: Deal, d': Deal, T: set<nat>)
  requires forall s :: s in T ==> Held(d, s) == Held(d', s)
  ensures |At(d, T)| == |At(d', T)|
{
  if T == {} {
    assert At(d, T) == {} && At(d', T) == {};
  } else {
    var s :| s in T;
    var rest := T - {s};
    SameTogether(d, d', rest);
    HeldIsAt(d, s);
    HeldIsAt(d', s);
    assert At(d, T) == At(d, rest) + At(d, {s});
    assert At(d', T) == At(d', rest) + At(d', {s});
  }
}

lemma AsMany(U: set<nat>, f: map<nat, nat>)
  requires forall u :: u in U ==> u in f
  requires forall u, v :: u in U && v in U && f[u] == f[v] ==> u == v
  ensures |set u | u in U :: f[u]| == |U|
{
  if U != {} {
    var u :| u in U;
    var rest := U - {u};
    AsMany(rest, f);
    assert (set v | v in U :: f[v]) == (set v | v in rest :: f[v]) + {f[u]};
  }
}

lemma Contained(a: set<nat>, b: set<nat>)
  requires a <= b
  ensures |a| <= |b|
{
  if a != {} { var x :| x in a; Contained(a - {x}, b - {x}); }
}

// ---------------------------------------------------------------- the argument

// The seats something comes to, the cards that may leave them, and the cards that may not.
function Touched(P: Position, A: set<Arrival>): set<nat>
{ set t | 0 <= t < |P.size| && exists a :: a in A && a.1 == t }

function Leaving(P: Position, d: Deal, A: set<Arrival>): set<nat>
{ set e | 0 <= e < |d| && exists a :: a in A && Push(P, d, a.0, a.1, e) }

// In another deal that fits, a fact that a card meets alone here is met by some card there.
function Filler(P: Position, d: Deal, d': Deal, u: nat): nat
  requires Fits(P, d) && Fits(P, d') && u < |d|
  requires exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u)
  ensures var x := Filler(P, d, d', u); x < |d'| && d'[x] == d[u] &&
    exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u) && x in P.needs[i].cards
{
  var i :| 0 <= i < |P.needs| && Alone(P, d, i, u);
  assert Met(P.needs[i], d');
  var x :| x in P.needs[i].cards && x < |d'| && d'[x] == P.needs[i].seat;
  x
}

lemma OneFact(P: Position, d: Deal, i: nat, j: nat, u: nat, v: nat, x: nat)
  requires Sound(P) && i < |P.needs| && j < |P.needs| && u < |d| && v < |d|
  requires Alone(P, d, i, u) && Alone(P, d, j, v) && d[u] == d[v]
  requires x in P.needs[i].cards && x in P.needs[j].cards
  ensures i == j && u == v
{
}

// What the lemmas below have in common: c0 would come to t0 in d', and A is what follows from that.
predicate Case(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>)
{
  && Sound(P) && Fits(P, d) && Fits(P, d') && c0 < |d| && Closed(P, d, c0, A)
  && (c0, t0) in A && t0 != d[c0] && d'[c0] == t0
}

// The cards that may leave go nowhere but among the same seats.
lemma LeavingStay(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>, e: nat)
  requires Case(P, d, d', c0, t0, A) && e in Leaving(P, d, A)
  ensures e in At(d, Touched(P, A)) && e in At(d', Touched(P, A)) && e != c0
  ensures d'[e] == d[e] || (e, d'[e]) in A
{
  var a :| a in A && Push(P, d, a.0, a.1, e);
  if d'[e] != d[e] { assert (e, d'[e]) in A; }
}

// A card that may not leave is the only one that meets a fact.
lemma StayingAlone(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>, u: nat)
  requires Case(P, d, d', c0, t0, A)
  requires u in At(d, Touched(P, A)) && u !in Leaving(P, d, A)
  ensures exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u)
{
  var a :| a in A && a.1 == d[u];
  assert !Push(P, d, a.0, a.1, u);
}

// In d' that fact is met by a card that is neither one that may leave nor c0.
lemma FillerIsOther(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>, u: nat)
  requires Case(P, d, d', c0, t0, A)
  requires u in At(d, Touched(P, A)) && u !in Leaving(P, d, A)
  requires exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u)
  ensures var x := Filler(P, d, d', u);
    x in At(d', Touched(P, A)) && x !in Leaving(P, d, A) && x != c0
{
  var x := Filler(P, d, d', u);
  var i :| 0 <= i < |P.needs| && Alone(P, d, i, u) && x in P.needs[i].cards;
  if (x, d[u]) in A {
    forall j | 0 <= j < |P.needs| && Alone(P, d, j, u) ensures x in P.needs[j].cards
    {
      OneFact(P, d, i, j, u, u, u);
    }
    assert Push(P, d, x, d[u], u);
    assert u in Leaving(P, d, A);
  }
  if x in Leaving(P, d, A) {
    LeavingStay(P, d, d', c0, t0, A, x);
    assert x != u && d[x] != d[u];
  }
}

// Two such facts are met by two cards.
lemma FillersDiffer(P: Position, d: Deal, d': Deal, u: nat, v: nat)
  requires Sound(P) && Fits(P, d) && Fits(P, d') && u < |d| && v < |d|
  requires exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u)
  requires exists i :: 0 <= i < |P.needs| && Alone(P, d, i, v)
  requires Filler(P, d, d', u) == Filler(P, d, d', v)
  ensures u == v
{
  var x := Filler(P, d, d', u);
  var i :| 0 <= i < |P.needs| && Alone(P, d, i, u) && x in P.needs[i].cards;
  var j :| 0 <= j < |P.needs| && Alone(P, d, j, v) && x in P.needs[j].cards;
  OneFact(P, d, i, j, u, v, x);
}

// The cards that may not leave, each with the card that meets its fact in d'.
lemma Fillers(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>, U: set<nat>)
  returns (f: map<nat, nat>)
  requires Case(P, d, d', c0, t0, A)
  requires forall u :: u in U ==> u in At(d, Touched(P, A)) && u !in Leaving(P, d, A)
  ensures forall u :: u in f <==> u in U
  ensures forall u :: u in U ==> u < |d| &&
    (exists i :: 0 <= i < |P.needs| && Alone(P, d, i, u)) && f[u] == Filler(P, d, d', u)
  ensures forall u :: u in U ==>
    f[u] in At(d', Touched(P, A)) && f[u] !in Leaving(P, d, A) && f[u] != c0
{
  if U == {} { return map[]; }
  var u :| u in U;
  var g := Fillers(P, d, d', c0, t0, A, U - {u});
  StayingAlone(P, d, d', c0, t0, A, u);
  FillerIsOther(P, d, d', c0, t0, A, u);
  f := g[u := Filler(P, d, d', u)];
}

lemma Counted(P: Position, d: Deal, d': Deal, c0: nat, t0: nat, A: set<Arrival>)
  requires Case(P, d, d', c0, t0, A)
  ensures false
{
  var T := Touched(P, A);
  var L := Leaving(P, d, A);
  var U := At(d, T) - L;
  forall e | e in L ensures e in At(d, T) && e in At(d', T) && e != c0
  {
    LeavingStay(P, d, d', c0, t0, A, e);
  }
  var f := Fillers(P, d, d', c0, t0, A, U);
  forall u, v | u in U && v in U && f[u] == f[v] ensures u == v
  {
    FillersDiffer(P, d, d', u, v);
  }
  InTouched(P, A, (c0, t0));
  Finish(P, d, d', T, L, f, c0);
}

lemma InTouched(P: Position, A: set<Arrival>, a: Arrival)
  requires Sound(P) && a in A && a.0 < |P.may| && a.1 in P.may[a.0]
  ensures a.1 in Touched(P, A)
{
}

// So those seats hold one card too many.
lemma Finish(P: Position, d: Deal, d': Deal, T: set<nat>, L: set<nat>, f: map<nat, nat>, c0: nat)
  requires Fits(P, d) && Fits(P, d') && forall s :: s in T ==> s < |P.size|
  requires forall e :: e in L ==> e in At(d, T) && e in At(d', T) && e != c0
  requires forall u :: u in f <==> u in At(d, T) - L
  requires forall u :: u in f ==> f[u] in At(d', T) && f[u] !in L && f[u] != c0
  requires forall u, v :: u in f && v in f && f[u] == f[v] ==> u == v
  requires c0 < |d'| && d'[c0] in T
  ensures false
{
  var U := At(d, T) - L;
  AsMany(U, f);
  var F := set u | u in U :: f[u];
  assert At(d, T) == L + U;
  TooMany(P, d, d', T, L, U, F, c0);
}

lemma Impossible(P: Position, d: Deal, c0: nat, t0: nat, A: set<Arrival>)
  requires Sound(P) && Fits(P, d) && c0 < |d|
  requires (c0, t0) in A && t0 != d[c0]
  requires Closed(P, d, c0, A)
  ensures !Possible(P, c0, t0)
{
  if Possible(P, c0, t0) {
    var d': Deal :| Fits(P, d') && c0 < |d'| && d'[c0] == t0;
    Counted(P, d, d', c0, t0, A);
  }
}

lemma TooMany(P: Position, d: Deal, d': Deal, T: set<nat>, L: set<nat>, U: set<nat>, F: set<nat>,
              c0: nat)
  requires Fits(P, d) && Fits(P, d') && forall s :: s in T ==> s < |P.size|
  requires At(d, T) == L + U && L !! U
  requires L <= At(d', T) && F <= At(d', T) && c0 in At(d', T)
  requires L !! F && c0 !in L && c0 !in F && |F| == |U|
  ensures false
{
  forall s | s in T ensures Held(d, s) == Held(d', s) { assert Held(d, s) == P.size[s]; }
  SameTogether(d, d', T);
  Contained(L + F + {c0}, At(d', T));
  assert |L + F| == |L| + |F|;
  assert |L + F + {c0}| == |L| + |F| + 1;
  assert |L + U| == |L| + |U|;
}
