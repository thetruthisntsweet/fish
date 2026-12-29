// When is what the table has seen not common knowledge, and what is the smallest game in which that
// happens (LG10; docs/common.md)? Written from docs/rules.md and from docs/common.md §1. It does not
// use that page's theorem, or how the Python finds groups.
module split

abstract sig Seat {}
sig Team { players: some Seat }
sig Kind { cards: some Card }                    // the sets of the game (R.1.3)
abstract sig Card {}

// A deal says who holds each card. Hand sizes are public (R.2.2), so only deals with the same sizes can be
// taken for each other, and a question is asked for one choice of sizes at a time. Every deal with those
// sizes has to be here, or a position could look split only because a deal in between is missing.
// scripts/smallest_split.py writes them out below this text, and `whole` checks that none is missing.
abstract sig Deal {}
// `at` says who holds each card in each deal. The script writes it.

fact {
  all s: Seat | one players.s
  all c: Card | one cards.c
}

// ---------------------------------------------------------------- common knowledge

// A seat cannot tell two deals apart when it holds the same hand in both.
fun joined[fits: set Deal]: Deal -> Deal {
  { d, e: fits | some s: Seat | d.at.s = e.at.s }
}

// Common knowledge at the real deal: what holds in every deal reached in any number of steps. The deals
// split when that is not all of those that fit.
pred split[fits: set Deal, real: Deal] {
  real in fits
  some fits - real.*(joined[fits])
}

// The same, said without steps: some of the deals that fit, the real one among them and not all, are
// joined to none of the others. Two checks below say that it is the same. It is quicker to search with.
pred apart[fits: set Deal, real: Deal, group: set Deal] {
  real in group
  group in fits
  some fits - group
  all d: group, e: fits - group, s: Seat | d.at.s != e.at.s
}

// ---------------------------------------------------------------- positions (question 1)

// Whatever the table was told, a split needs two deals in which every seat's hand is different. So if there
// are no two such deals, no position and no game with these seats, cards and hand sizes can split.
pred could_split { some disj d, e: Deal | all s: Seat | d.at.s != e.at.s }

// The public facts: which seats each card may be with. The hand sizes are the deals' own.
fun fitting[may: Card -> Seat]: set Deal { { d: Deal | d.at in may } }

pred position {
  some may: Card -> Seat, real: Deal, group: set Deal | apart[fitting[may], real, group]
}

// ---------------------------------------------------------------- games (question 2)

// A moment of the game, with the ask made then. The last moment has none.
sig Moment {
  next: lone Moment,
  by, of: lone Seat,
  what: lone Card,
  hit: lone Card,                                // the card asked for, if it was there
  moved: Card -> lone Seat                       // where the cards that have changed hands are now
}
one sig Game { real: Deal, start: Moment }

// Who holds each card at a moment, if the game began with this deal. What has moved, all have seen.
fun now[d: Deal, m: Moment]: Card -> Seat { d.at ++ m.moved }

// The ask may be made (R.3.2), if the game began with this deal.
pred may_ask[d: Deal, m: Moment] {
  let h = now[d, m] {
    some h.(m.of)
    m.by not in h[m.what]
    some h.(m.by) & cards[cards.(m.what)]
  }
}

// This deal would have shown the table the same game.
pred shows_the_same[d: Deal] {
  all m: Moment | some m.next implies {
    may_ask[d, m]
    some m.hit iff m.of in now[d, m][m.what]
  }
}

pred game {
  Moment = Game.start.*next
  no m: Moment | m in m.^next
  no Game.start.moved
  all m: Moment | some m.next implies {
    one m.by and one m.of and one m.what
    m.hit in m.what
    players.(m.by) != players.(m.of)             // an opponent (R.3.2)
    m.next.moved = m.moved ++ (m.hit -> m.by)    // a card asked for and there moves (R.3.3)
    some m.next.next implies m.next.by = (some m.hit implies m.by else m.of)
  } else no m.by + m.of + m.what + m.hit
  shows_the_same[Game.real]
}

pred game_splits {
  game
  some group: set Deal | apart[{ d: Deal | shows_the_same[d] }, Game.real, group]
}

// Two teams of the same size, and sets of the same size, as in Fish.
pred fair {
  #Team = 2
  all t, u: Team | #t.players = #u.players
  all k, l: Kind | #k.cards = #l.cards
}

// ---------------------------------------------------------------- checks on the model itself

// Alloy looks for a way to break these.
assert whole {
  all p: Card -> one Seat, e: Deal | (all s: Seat | #(p.s) = #(e.at.s)) implies some d: Deal | d.at = p
}

// If some of the deals stand apart, the steps do not reach them all. And if the steps do not reach them all,
// then those that they reach stand apart.
assert apart_is_split {
  all may: Card -> Seat, real: Deal, group: set Deal |
    apart[fitting[may], real, group] implies split[fitting[may], real]
}
assert split_is_apart {
  all may: Card -> Seat, real: Deal | let fits = fitting[may] |
    split[fits, real] implies apart[fits, real, real.*(joined[fits])]
}

// ---------------------------------------------------------------- splits that are no ring (question 3)

// The seats that each card may still be with.
fun can[fits: set Deal]: Card -> Seat { { c: Card, s: Seat | some d: fits | c -> s in d.at } }

// The kind of split that the theorem of docs/common.md §2 names: every card in doubt may be with exactly two
// seats, and those pairs, drawn as lines, form one ring through every seat.
pred ring[may: Card -> Seat] {
  let doubt = { c: Card | not lone c.may },
      lines = { s, t: Seat | s != t and some c: doubt | c.may = s + t } {
    all c: doubt | some disj s, t: Seat | c.may = s + t
    all s: Seat | some disj t, u: Seat | s.lines = t + u
    all s: Seat | Seat in s.*lines
  }
}

// Facts of the kind "this seat held at least one of these cards", as many as you like. With the sizes known,
// "one of all the cards but these" rules out one hand and no other. So the facts can rule out any hands of
// any seat, and nothing else. `barred` is a set of hands for each seat, given by the deals that have them.
pred facts[barred: Seat -> Deal] {
  all s: Seat, d, e: Deal | d.at.s = e.at.s implies (s -> d in barred iff s -> e in barred)
}

pred position_with_facts {
  some may: Card -> Seat, barred: Seat -> Deal, real: Deal, group: set Deal |
    let fits = fitting[may] - Seat.barred {
      facts[barred]
      apart[fits, real, group]
      not ring[can[fits]]
    }
}

pred game_splits_without_ring {
  game
  let fits = { d: Deal | shows_the_same[d] } {
    some group: set Deal | apart[fits, Game.real, group]
    not ring[can[fits]]
  }
}
