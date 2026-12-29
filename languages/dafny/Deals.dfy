// What Layer 1 has to answer (LG8; docs/deduction.md).
//
// Cards are 0, 1, 2, ... and only those in play. A deal gives each card a seat.

type Deal = seq<nat>

// A seat held at least one of these cards.
datatype Need = Need(seat: nat, cards: set<nat>)

// What was seen: the seats each card may have been dealt to, how many cards each seat was dealt,
// and the "held at least one of these" facts.
datatype Position = Position(may: seq<set<nat>>, size: seq<nat>, needs: seq<Need>)

// The facts name real seats and cards, and two facts about one seat share no card. (Layer 1 keeps
// one fact for a seat and a set, so this always holds.)
predicate Sound(P: Position)
{
  && (forall c, s :: 0 <= c < |P.may| && s in P.may[c] ==> s < |P.size|)
  && (forall i :: 0 <= i < |P.needs| ==> P.needs[i].seat < |P.size|)
  && (forall i, c :: 0 <= i < |P.needs| && c in P.needs[i].cards ==> c < |P.may|)
  && (forall i, j :: 0 <= i < j < |P.needs| && P.needs[i].seat == P.needs[j].seat
        ==> P.needs[i].cards !! P.needs[j].cards)
}

// How many cards a deal gives a seat.
function method Held(d: Deal, s: nat): nat
{
  if |d| == 0 then 0 else (if d[0] == s then 1 else 0) + Held(d[1..], s)
}

predicate Allowed(P: Position, d: Deal)
{
  |d| == |P.may| && forall c :: 0 <= c < |d| ==> d[c] in P.may[c]
}

predicate Met(need: Need, d: Deal)
{
  exists c :: c in need.cards && c < |d| && d[c] == need.seat
}

// A deal fits what was seen: every card is where it may be, every seat holds as many as it should,
// and every fact is met.
predicate Fits(P: Position, d: Deal)
{
  && Allowed(P, d)
  && (forall s :: 0 <= s < |P.size| ==> Held(d, s) == P.size[s])
  && (forall i :: 0 <= i < |P.needs| ==> Met(P.needs[i], d))
}

// The promise of Layer 1: a seat is named for a card exactly when this holds.
predicate Possible(P: Position, c: nat, s: nat)
{
  exists d: Deal :: Fits(P, d) && c < |d| && d[c] == s
}
