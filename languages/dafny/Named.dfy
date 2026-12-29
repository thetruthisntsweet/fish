// What the fast program names is possible (LG8; docs/deduction.md).

include "Left.dfy"

// A way: c0 comes to t0, and each card after that leaves the seat the one before it came to.
predicate Way(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>)
{
  && |w| > 0 && w[0] == (c0, t0)
  && (forall i :: 0 <= i < |w| ==>
        w[i].0 < |d| && w[i].0 < |P.may| && w[i].1 in P.may[w[i].0] && w[i].1 != d[w[i].0])
  && (forall i :: 0 < i < |w| ==> Push(P, d, w[i - 1].0, w[i - 1].1, w[i].0))
}

// It is a way home if the last card comes to c0's own seat, and c0 may leave for it.
predicate Home(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>)
{
  Way(P, d, c0, t0, w) && Push(P, d, w[|w| - 1].0, w[|w| - 1].1, c0)
}

predicate Shortest(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>)
{
  Home(P, d, c0, t0, w) && forall v :: Home(P, d, c0, t0, v) ==> |w| <= |v|
}

lemma SomeShortest(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>)
  requires Home(P, d, c0, t0, w)
  ensures exists v :: Shortest(P, d, c0, t0, v)
  decreases |w|
{
  if !Shortest(P, d, c0, t0, w) {
    var v: seq<Arrival> :| Home(P, d, c0, t0, v) && |v| < |w|;
    SomeShortest(P, d, c0, t0, v);
  }
}

// ---------------------------------------------------------------- a shortest way has no short cuts

lemma NoShortCut(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, i: nat, j: nat)
  requires Shortest(P, d, c0, t0, w) && i + 1 < j < |w|
  ensures !Push(P, d, w[i].0, w[i].1, w[j].0)
{
  if Push(P, d, w[i].0, w[i].1, w[j].0) {
    var v := w[..i + 1] + w[j..];
    assert v[|v| - 1] == w[|w| - 1];
    forall m | 0 < m < |v| ensures Push(P, d, v[m - 1].0, v[m - 1].1, v[m].0)
    {
      if m < i + 1 {
        assert v[m] == w[m] && v[m - 1] == w[m - 1];
      } else if m == i + 1 {
        assert v[m] == w[j] && v[m - 1] == w[i];
      } else {
        var o := j + (m - i - 1);
        assert v[m] == w[o] && v[m - 1] == w[o - 1];
      }
    }
    assert Home(P, d, c0, t0, v);
  }
}

lemma NoEarlyHome(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, i: nat)
  requires Shortest(P, d, c0, t0, w) && i + 1 < |w|
  ensures !Push(P, d, w[i].0, w[i].1, c0)
{
  if Push(P, d, w[i].0, w[i].1, c0) {
    var v := w[..i + 1];
    assert Home(P, d, c0, t0, v);
  }
}

lemma NoCardTwice(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, i: nat, j: nat)
  requires Shortest(P, d, c0, t0, w) && i < j < |w|
  ensures w[i].0 != w[j].0
{
  if w[i].0 == w[j].0 {
    if i == 0 {
      assert Push(P, d, w[j - 1].0, w[j - 1].1, w[j].0);
      NoEarlyHome(P, d, c0, t0, w, j - 1);
    } else {
      assert Push(P, d, w[i - 1].0, w[i - 1].1, w[i].0);
      NoShortCut(P, d, c0, t0, w, i - 1, j);
    }
  }
}

// ---------------------------------------------------------------- moving one card along each step

function Moved(d: Deal, w: seq<Arrival>, m: nat): Deal
  requires m <= |w| && forall i :: 0 <= i < |w| ==> w[i].0 < |d|
  ensures |Moved(d, w, m)| == |d|
{
  if m == 0 then d else Moved(d, w, m - 1)[w[m - 1].0 := w[m - 1].1]
}

lemma HeldAfter(d: Deal, c: nat, t: nat, s: nat)
  requires c < |d|
  ensures Held(d[c := t], s) + (if d[c] == s then 1 else 0) == Held(d, s) + if t == s then 1 else 0
{
  if c == 0 {
    assert d[c := t][1..] == d[1..];
  } else {
    HeldAfter(d[1..], c - 1, t, s);
    assert d[c := t][1..] == d[1..][c - 1 := t];
  }
}

lemma Stays(d: Deal, w: seq<Arrival>, m: nat, x: nat)
  requires m <= |w| && x < |d| && forall i :: 0 <= i < |w| ==> w[i].0 < |d|
  requires forall i :: 0 <= i < m ==> w[i].0 != x
  ensures Moved(d, w, m)[x] == d[x]
{
}

lemma Comes(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, m: nat, i: nat)
  requires Shortest(P, d, c0, t0, w) && i < m <= |w|
  ensures Moved(d, w, m)[w[i].0] == w[i].1
{
  if i < m - 1 {
    NoCardTwice(P, d, c0, t0, w, i, m - 1);
    Comes(P, d, c0, t0, w, m - 1, i);
  }
}

// After m steps every hand is as it was, but c0's seat is one short and the last one has one more.
lemma HandsOnTheWay(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, m: nat, s: nat)
  requires Shortest(P, d, c0, t0, w) && 0 < m <= |w|
  ensures Held(Moved(d, w, m), s) + (if d[c0] == s then 1 else 0)
    == Held(d, s) + if w[m - 1].1 == s then 1 else 0
{
  var e := w[m - 1].0;
  forall i | 0 <= i < m - 1 ensures w[i].0 != e { NoCardTwice(P, d, c0, t0, w, i, m - 1); }
  Stays(d, w, m - 1, e);
  HeldAfter(Moved(d, w, m - 1), e, w[m - 1].1, s);
  if m > 1 {
    HandsOnTheWay(P, d, c0, t0, w, m - 1, s);
    assert Push(P, d, w[m - 2].0, w[m - 2].1, w[m - 1].0);
  } else {
    assert Moved(d, w, 0) == d;
  }
}

// A card that is not alone in a fact at its seat is alone in none, so anything may take its place.
lemma NotAlone(P: Position, d: Deal, i: nat, e: nat, c: nat)
  requires Sound(P) && i < |P.needs| && e < |d|
  requires e in P.needs[i].cards && d[e] == P.needs[i].seat && !Alone(P, d, i, e)
  ensures Push(P, d, c, d[e], e)
{
  forall j | 0 <= j < |P.needs| && Alone(P, d, j, e) ensures false
  {
    assert P.needs[i].seat == P.needs[j].seat;
    assert i == j;
  }
}

// The arrival that card j of the way makes room for.
function Before(w: seq<Arrival>, j: nat): nat
  requires j < |w|
{ if j == 0 then |w| - 1 else j - 1 }

lemma MadeRoom(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, j: nat)
  requires Home(P, d, c0, t0, w) && j < |w|
  ensures var b := w[Before(w, j)]; Push(P, d, b.0, b.1, w[j].0)
{
}

// Two cards that meet a fact do not both leave.
lemma NotBoth(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, i: nat, j: nat, l: nat)
  requires Sound(P) && Shortest(P, d, c0, t0, w) && i < |P.needs| && j < l < |w|
  requires w[j].0 in P.needs[i].cards && w[l].0 in P.needs[i].cards
  requires d[w[j].0] == P.needs[i].seat && d[w[l].0] == P.needs[i].seat
  ensures false
{
  var e, x := w[j].0, w[l].0;
  NoCardTwice(P, d, c0, t0, w, j, l);
  assert !Alone(P, d, i, e) && !Alone(P, d, i, x);
  if j == 0 {
    // The card before x comes to c0's own seat, so the way is home there already.
    assert Push(P, d, w[l - 1].0, w[l - 1].1, x);
    NotAlone(P, d, i, e, w[l - 1].0);
    NoEarlyHome(P, d, c0, t0, w, l - 1);
  } else {
    assert Push(P, d, w[j - 1].0, w[j - 1].1, e);
    NotAlone(P, d, i, x, w[j - 1].0);
    NoShortCut(P, d, c0, t0, w, j - 1, l);
  }
}

lemma FactStillMet(P: Position, d: Deal, c0: nat, t0: nat, w: seq<Arrival>, i: nat)
  requires Sound(P) && Fits(P, d) && Shortest(P, d, c0, t0, w) && i < |P.needs|
  ensures Met(P.needs[i], Moved(d, w, |w|))
{
  var need := P.needs[i];
  var after := Moved(d, w, |w|);
  assert Met(need, d);
  var e :| e in need.cards && e < |d| && d[e] == need.seat;
  if forall j :: 0 <= j < |w| ==> w[j].0 != e {
    Stays(d, w, |w|, e);
  } else {
    var j :| 0 <= j < |w| && w[j].0 == e;
    if Alone(P, d, i, e) {
      // The card that came meets the fact instead.
      MadeRoom(P, d, c0, t0, w, j);
      var b := Before(w, j);
      Comes(P, d, c0, t0, w, |w|, b);
      assert w[b].0 in need.cards && after[w[b].0] == need.seat;
    } else {
      // Another card meets it too, and that one stays.
      var x :| x in need.cards && x < |d| && d[x] == need.seat && x != e;
      forall l | 0 <= l < |w| ensures w[l].0 != x
      {
        if w[l].0 == x {
          if j < l { NotBoth(P, d, c0, t0, w, i, j, l); }
          if l < j { NotBoth(P, d, c0, t0, w, i, l, j); }
        }
      }
      Stays(d, w, |w|, x);
    }
  }
}

// A way home gives a deal that fits, with c0 at t0.
lemma WayIsPossible(P: Position, d: Deal, c0: nat, t0: nat, any: seq<Arrival>)
  requires Sound(P) && Fits(P, d) && c0 < |d| && Home(P, d, c0, t0, any)
  ensures Possible(P, c0, t0)
{
  SomeShortest(P, d, c0, t0, any);
  var w: seq<Arrival> :| Shortest(P, d, c0, t0, w);
  var after := Moved(d, w, |w|);
  forall c | 0 <= c < |after| ensures after[c] in P.may[c]
  {
    if exists j :: 0 <= j < |w| && w[j].0 == c {
      var j :| 0 <= j < |w| && w[j].0 == c;
      Comes(P, d, c0, t0, w, |w|, j);
    } else {
      Stays(d, w, |w|, c);
    }
  }
  forall s | 0 <= s < |P.size| ensures Held(after, s) == P.size[s]
  {
    HandsOnTheWay(P, d, c0, t0, w, |w|, s);
  }
  forall i | 0 <= i < |P.needs| ensures Met(P.needs[i], after)
  {
    FactStillMet(P, d, c0, t0, w, i);
  }
  Comes(P, d, c0, t0, w, |w|, 0);
  assert Fits(P, after) && after[c0] == t0;
}

// ---------------------------------------------------------------- what the search keeps track of

predicate Got(P: Position, d: Deal, c0: nat, t0: nat, a: Arrival)
{
  exists w :: Way(P, d, c0, t0, w) && w[|w| - 1] == a
}

lemma GotFirst(P: Position, d: Deal, c0: nat, t0: nat)
  requires c0 < |d| && c0 < |P.may| && t0 in P.may[c0] && t0 != d[c0]
  ensures Got(P, d, c0, t0, (c0, t0))
{
  var w: seq<Arrival> := [(c0, t0)];
  assert Way(P, d, c0, t0, w) && w[|w| - 1] == (c0, t0);
}

lemma GotNext(P: Position, d: Deal, c0: nat, t0: nat, a: Arrival, e: nat, u: nat)
  requires Got(P, d, c0, t0, a) && Push(P, d, a.0, a.1, e)
  requires e < |P.may| && u in P.may[e] && u != d[e]
  ensures Got(P, d, c0, t0, (e, u))
{
  var w: seq<Arrival> :| Way(P, d, c0, t0, w) && w[|w| - 1] == a;
  var v := w + [(e, u)];
  forall i | 0 < i < |v| ensures Push(P, d, v[i - 1].0, v[i - 1].1, v[i].0)
  {
    if i < |w| { assert v[i] == w[i] && v[i - 1] == w[i - 1]; }
  }
  assert Way(P, d, c0, t0, v) && v[|v| - 1] == (e, u);
}

lemma GotHome(P: Position, d: Deal, c0: nat, t0: nat, a: Arrival)
  requires Sound(P) && Fits(P, d) && c0 < |d|
  requires Got(P, d, c0, t0, a) && Push(P, d, a.0, a.1, c0)
  ensures Possible(P, c0, t0)
{
  var w: seq<Arrival> :| Way(P, d, c0, t0, w) && w[|w| - 1] == a;
  WayIsPossible(P, d, c0, t0, w);
}
