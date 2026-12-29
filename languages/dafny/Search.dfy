// The fast program: from one deal that fits, where could each card go? (LG8; docs/deduction.md)

include "Left.dfy"
include "Named.dfy"
include "Slow.dfy"

// For each card, the fact it alone meets, or no fact.
datatype Meets = Nothing | Only(fact: nat)

predicate Right(P: Position, d: Deal, e: nat, m: Meets)
  requires e < |d|
{
  match m
  case Nothing => forall i :: 0 <= i < |P.needs| ==> !Alone(P, d, i, e)
  case Only(fact) => fact < |P.needs| && Alone(P, d, fact, e)
}

method IsAlone(P: Position, d: Deal, i: nat, e: nat) returns (yes: bool)
  requires i < |P.needs| && e < |d|
  ensures yes <==> Alone(P, d, i, e)
{
  if !(e in P.needs[i].cards && d[e] == P.needs[i].seat) { return false; }
  var x := 0;
  while x < |d|
    invariant 0 <= x <= |d|
    invariant forall y :: 0 <= y < x && y in P.needs[i].cards && d[y] == P.needs[i].seat ==> y == e
  {
    if x != e && x in P.needs[i].cards && d[x] == P.needs[i].seat { return false; }
    x := x + 1;
  }
  return true;
}

method FactsMet(P: Position, d: Deal) returns (only: seq<Meets>)
  requires Sound(P) && Fits(P, d)
  ensures |only| == |d| && forall e :: 0 <= e < |d| ==> Right(P, d, e, only[e])
{
  only := [];
  while |only| < |d|
    invariant |only| <= |d| && forall e :: 0 <= e < |only| ==> Right(P, d, e, only[e])
  {
    var e := |only|;
    var m := Nothing;
    var i := 0;
    while i < |P.needs|
      invariant 0 <= i <= |P.needs|
      invariant m.Nothing? ==> forall j :: 0 <= j < i ==> !Alone(P, d, j, e)
      invariant m.Only? ==> m.fact < |P.needs| && Alone(P, d, m.fact, e)
    {
      var alone := IsAlone(P, d, i, e);
      if alone { m := Only(i); }
      i := i + 1;
    }
    only := only + [m];
  }
}

function method May(P: Position, only: seq<Meets>, c: nat, e: nat): bool
  requires e < |only| && (only[e].Only? ==> only[e].fact < |P.needs|)
{
  only[e].Nothing? || c in P.needs[only[e].fact].cards
}

// What the program looks up is what Left.dfy talks about.
lemma MayIsPush(P: Position, d: Deal, only: seq<Meets>, c: nat, t: nat, e: nat)
  requires Sound(P) && Fits(P, d) && e < |d| && |only| == |d| && Right(P, d, e, only[e])
  ensures d[e] == t && May(P, only, c, e) <==> Push(P, d, c, t, e)
{
  if only[e].Only? {
    forall i | 0 <= i < |P.needs| && Alone(P, d, i, e) ensures i == only[e].fact
    {
      OneFact(P, d, i, only[e].fact, e, e, e);
    }
  }
}

// The other seats a card may be with, from seat s on.
function method Elsewhere(P: Position, d: Deal, e: nat, s: nat): seq<Arrival>
  requires Sound(P) && e < |d| && |d| == |P.may| && s <= |P.size|
  ensures forall a :: a in Elsewhere(P, d, e, s) <==>
    a.0 == e && s <= a.1 && a.1 in P.may[e] && a.1 != d[e]
  decreases |P.size| - s
{
  if s == |P.size| then []
  else if s in P.may[e] && s != d[e] then
    var rest := Elsewhere(P, d, e, s + 1);
    assert forall a: Arrival :: a in [(e, s)] + rest <==> (a.0 == e && a.1 == s) || a in rest;
    [(e, s)] + rest
  else Elsewhere(P, d, e, s + 1)
}

// Could card c0 have been dealt to seat t0? Follows every card that would have to make room.
method Reaches(P: Position, d: Deal, only: seq<Meets>, c0: nat, t0: nat) returns (yes: bool)
  requires Sound(P) && Fits(P, d) && c0 < |d| && t0 in P.may[c0] && t0 != d[c0]
  requires |only| == |d| && forall e :: 0 <= e < |d| ==> Right(P, d, e, only[e])
  ensures yes <==> Possible(P, c0, t0)
{
  var found: seq<Arrival> := [(c0, t0)];
  var left: set<nat> := {};
  ghost var cards := set e | 0 <= e < |d|;
  var next := 0;
  GotFirst(P, d, c0, t0);
  while next < |found|
    invariant 0 <= next <= |found| && 0 < |found| && found[0] == (c0, t0)
    invariant left <= cards && c0 !in left
    invariant forall a :: a in found ==> a.0 < |d| && a.1 in P.may[a.0]
    invariant forall a :: a in found ==> Got(P, d, c0, t0, a)
    invariant forall k, e: nat :: 0 <= k < next && Push(P, d, found[k].0, found[k].1, e)
      ==> e in left
    invariant forall e, u: nat :: e in left && u in P.may[e] && u != d[e] ==> (e, u) in found
    decreases |cards - left|, |found| - next
  {
    var c, t := found[next].0, found[next].1;
    ghost var was, long := left, |found|;
    var e := 0;
    while e < |d|
      invariant 0 <= e <= |d|
      invariant next < |found| && found[0] == (c0, t0) && found[next] == (c, t)
      invariant was <= left <= cards && c0 !in left
      invariant forall a :: a in found ==> a.0 < |d| && a.1 in P.may[a.0]
      invariant forall a :: a in found ==> Got(P, d, c0, t0, a)
      invariant forall k, x: nat :: 0 <= k < next && Push(P, d, found[k].0, found[k].1, x)
        ==> x in left
      invariant forall x: nat :: x < e && Push(P, d, c, t, x) ==> x in left
      invariant forall x, u: nat :: x in left && u in P.may[x] && u != d[x] ==> (x, u) in found
      invariant left == was ==> |found| == long
    {
      MayIsPush(P, d, only, c, t, e);
      if d[e] == t && May(P, only, c, e) && e !in left {
        assert Got(P, d, c0, t0, (c, t));
        if e == c0 {
          GotHome(P, d, c0, t0, (c, t));
          return true;
        }
        var more := Elsewhere(P, d, e, 0);
        forall a | a in more ensures Got(P, d, c0, t0, a) { GotNext(P, d, c0, t0, (c, t), e, a.1); }
        found := found + more;
        left := left + {e};
      }
      e := e + 1;
    }
    next := next + 1;
    if was != left { Fewer(cards - left, cards - was); }
  }
  ghost var A := set a | a in found;
  assert found[0] in found;
  Impossible(P, d, c0, t0, A);
  return false;
}

lemma Fewer(a: set<nat>, b: set<nat>)
  requires a < b
  ensures |a| < |b|
{
  var x :| x in b && x !in a;
  Contained(a, b - {x});
}

// The seats named for each card. It is given one deal, and says so if that deal does not fit.
method Fast(P: Position, d: Deal) returns (fits: bool, named: seq<set<nat>>)
  requires Sound(P)
  ensures fits <==> Fits(P, d)
  ensures fits ==> |named| == |P.may|
  ensures fits ==>
    forall c, s :: 0 <= c < |P.may| ==> (s in named[c] <==> Possible(P, c, s))
{
  named := [];
  fits := CouldBe(P, d);
  if !fits { return; }
  var only := FactsMet(P, d);
  while |named| < |P.may|
    invariant |named| <= |P.may|
    invariant forall c, s :: 0 <= c < |named| ==> (s in named[c] <==> Possible(P, c, s))
  {
    var c := |named|;
    var seats: set<nat> := {};
    var s := 0;
    while s < |P.size|
      invariant 0 <= s <= |P.size|
      invariant forall t: nat :: t in seats <==> t < s && Possible(P, c, t)
    {
      if s == d[c] {
        assert Fits(P, d) && d[c] == s;
        seats := seats + {s};
      } else if s in P.may[c] {
        var yes := Reaches(P, d, only, c, s);
        if yes { seats := seats + {s}; }
      }
      s := s + 1;
    }
    named := named + [seats];
  }
}

method CouldBe(P: Position, d: Deal) returns (yes: bool)
  ensures yes <==> Fits(P, d)
{
  if |d| != |P.may| { return false; }
  var c := 0;
  while c < |d|
    invariant 0 <= c <= |d|
    invariant forall i :: 0 <= i < c ==> d[i] in P.may[i]
  {
    if d[c] !in P.may[c] { return false; }
    c := c + 1;
  }
  yes := DoesFit(P, d);
}
