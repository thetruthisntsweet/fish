// A program that keeps the promise of Deals.dfy the slow way: it lists every deal (LG8). Run on small
// positions beside the Python, it shows that the promise says what we mean.

include "Deals.dfy"

// Every way to put each card where it may be, one card after another.
method Listed(P: Position) returns (all: seq<Deal>)
  requires Sound(P)
  ensures forall d :: d in all <==> Allowed(P, d)
{
  all := [[]];
  var c := 0;
  while c < |P.may|
    invariant 0 <= c <= |P.may|
    invariant forall d :: d in all <==> |d| == c && forall i :: 0 <= i < c ==> d[i] in P.may[i]
  {
    var longer: seq<Deal> := [];
    var s := 0;
    while s < |P.size|
      invariant 0 <= s <= |P.size|
      invariant forall d :: d in longer <==>
        |d| == c + 1 && d[c] < s && d[c] in P.may[c] && d[..c] in all
    {
      if s in P.may[c] {
        var i := 0;
        ghost var before := longer;
        while i < |all|
          invariant 0 <= i <= |all|
          invariant forall d :: d in longer <==> d in before ||
            (|d| == c + 1 && d[c] == s && d[..c] in all[..i])
        {
          var next := all[i] + [s];
          assert all[i] in all;
          assert next[..c] == all[i];
          forall d | d in longer + [next]
            ensures d in before || (|d| == c + 1 && d[c] == s && d[..c] in all[..i + 1])
          {
            assert all[..i + 1] == all[..i] + [all[i]];
          }
          forall d: Deal | |d| == c + 1 && d[c] == s && d[..c] in all[..i + 1]
            ensures d in longer + [next]
          {
            assert all[..i + 1] == all[..i] + [all[i]];
            if d[..c] == all[i] { assert d == d[..c] + [d[c]]; assert d == next; }
          }
          longer := longer + [next];
          i := i + 1;
        }
        assert all[..|all|] == all;
      }
      s := s + 1;
    }
    forall d: Deal | |d| == c + 1 && forall i :: 0 <= i < c + 1 ==> d[i] in P.may[i]
      ensures d in longer
    {
      assert forall i :: 0 <= i < c ==> d[..c][i] in P.may[i];
    }
    forall d | d in longer
      ensures |d| == c + 1 && forall i :: 0 <= i < c + 1 ==> d[i] in P.may[i]
    {
      forall i | 0 <= i < c + 1 ensures d[i] in P.may[i] { if i < c { assert d[i] == d[..c][i]; } }
    }
    all := longer;
    c := c + 1;
  }
}

method IsMet(need: Need, d: Deal) returns (yes: bool)
  ensures yes <==> Met(need, d)
{
  var c := 0;
  while c < |d|
    invariant 0 <= c <= |d|
    invariant forall i :: 0 <= i < c ==> !(i in need.cards && d[i] == need.seat)
  {
    if c in need.cards && d[c] == need.seat { return true; }
    c := c + 1;
  }
  return false;
}

method DoesFit(P: Position, d: Deal) returns (yes: bool)
  requires Allowed(P, d)
  ensures yes <==> Fits(P, d)
{
  var s := 0;
  while s < |P.size|
    invariant 0 <= s <= |P.size|
    invariant forall i :: 0 <= i < s ==> Held(d, i) == P.size[i]
  {
    if Held(d, s) != P.size[s] { return false; }
    s := s + 1;
  }
  var i := 0;
  while i < |P.needs|
    invariant 0 <= i <= |P.needs|
    invariant forall j :: 0 <= j < i ==> Met(P.needs[j], d)
  {
    var met := IsMet(P.needs[i], d);
    if !met { return false; }
    i := i + 1;
  }
  return true;
}

function method Nobody(n: nat): seq<set<nat>>
  ensures |Nobody(n)| == n && forall c :: 0 <= c < n ==> Nobody(n)[c] == {}
{
  if n == 0 then [] else Nobody(n - 1) + [{}]
}

// The seats named for each card.
method Slow(P: Position) returns (named: seq<set<nat>>)
  requires Sound(P)
  ensures |named| == |P.may|
  ensures forall c, s :: 0 <= c < |P.may| ==> (s in named[c] <==> Possible(P, c, s))
{
  var all := Listed(P);
  named := Nobody(|P.may|);
  var i := 0;
  while i < |all|
    invariant 0 <= i <= |all|
    invariant |named| == |P.may|
    invariant forall c, s :: 0 <= c < |P.may| ==> (s in named[c] <==>
      exists j :: 0 <= j < i && Fits(P, all[j]) && all[j][c] == s)
  {
    assert all[i] in all;
    var fits := DoesFit(P, all[i]);
    if fits {
      named := Add(named, all[i]);
    }
    i := i + 1;
  }
  forall c, s | 0 <= c < |P.may| ensures s in named[c] <==> Possible(P, c, s)
  {
    if Possible(P, c, s) {
      var d: Deal :| Fits(P, d) && c < |d| && d[c] == s;
      assert d in all;
      var j :| 0 <= j < |all| && all[j] == d;
    }
  }
}

method Add(named: seq<set<nat>>, d: Deal) returns (more: seq<set<nat>>)
  requires |named| == |d|
  ensures |more| == |named|
  ensures forall c :: 0 <= c < |d| ==> more[c] == named[c] + {d[c]}
{
  more := [];
  var c := 0;
  while c < |d|
    invariant 0 <= c <= |d|
    invariant |more| == c
    invariant forall i :: 0 <= i < c ==> more[i] == named[i] + {d[i]}
  {
    more := more + [named[c] + {d[c]}];
    c := c + 1;
  }
}
