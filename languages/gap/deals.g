# How many deals are truly different (LG4; docs/symmetry.md).
#
# scripts/groups.py writes Games before reading this file: [name, seats, cards in a set, sets, list].
# Where list is true every deal is written out and GAP finds the orbits. Every game is also counted
# without writing out a deal, by averaging over the group how many deals each change leaves alone
# (Burnside's lemma). Cards are points 1 to n, and seats are points n + 1 to n + k.

SayCount := function(game, what, value) Print(game, "_", what, " ", value, "\n"); end;

# Two teams of h seats: turn a team, or swap the teams.
SeatGroup := function(k)
  local h;
  h := k / 2;
  return Group(PermList(Concatenation([2 .. h], [1], [h + 1 .. k])),
               PermList(Concatenation([h + 1 .. k], [1 .. h])));
end;;

# Every change that keeps the teams together.
TeamGroup := k -> WreathProduct(SymmetricGroup(k / 2), SymmetricGroup(2));;

# ---------------------------------------------------------------- every deal written out

# A deal is a set of hands, each with its seat's point in it, so one permutation moves both.
AllDeals := function(n, k, hand)
  local deals, deal;
  deals := [];
  deal := function(left, seat, hands)
    local h;
    if seat > k then Add(deals, Set(hands)); return; fi;
    for h in Combinations(left, hand) do
      deal(Difference(left, h), seat + 1, Concatenation(hands, [Union(h, [n + seat])]));
    od;
  end;
  deal([1 .. n], 1, []);
  return deals;
end;;

ShiftedGroup := function(group, k, n)
  local shift;
  shift := MappingPermListList([1 .. k], [n + 1 .. n + k]);
  return Group(List(GeneratorsOfGroup(group), g -> g^shift), ());
end;;

ByOrbits := function(name, k, size, sets)
  local n, deals, cards, count;
  n := size * sets;
  deals := AllDeals(n, k, n / k);
  if size = 1 or sets = 1 then cards := SymmetricGroup(n);
  else cards := WreathProduct(SymmetricGroup(size), SymmetricGroup(sets)); fi;
  count := g -> Length(OrbitsDomain(g, deals, OnSetsSets));
  SayCount(name, "deals", Length(deals));
  SayCount(name, "cards_by_orbits", count(cards));
  SayCount(name, "seats_by_orbits", count(ClosureGroup(cards, ShiftedGroup(SeatGroup(k), k, n))));
  SayCount(name, "teams_by_orbits", count(ClosureGroup(cards, ShiftedGroup(TeamGroup(k), k, n))));
end;;

# ---------------------------------------------------------------- by averaging over the group
#
# A polynomial in one letter a seat says how many cards each seat holds. Powers above a full hand
# are dropped. It is kept as a list of [powers, coefficient].

Tidy := function(terms)
  local out, t;
  out := [];
  for t in SortedList(terms) do
    if out <> [] and out[Length(out)][1] = t[1] then
      out[Length(out)][2] := out[Length(out)][2] + t[2];
    else Add(out, ShallowCopy(t)); fi;
  od;
  return Filtered(out, t -> t[2] <> 0);
end;;

Times := function(a, b, hand)
  local k, base, table, places, x, y, i, p, at, fits;
  if a = [] or b = [] then return []; fi;
  k := Length(a[1][1]);
  base := hand + 1;
  table := ListWithIdenticalEntries(base^k, 0);
  for x in a do
    for y in b do
      at := 0; fits := true;
      for i in [1 .. k] do
        p := x[1][i] + y[1][i];
        if p > hand then fits := false; break; fi;
        at := at * base + p;
      od;
      if fits then table[at + 1] := table[at + 1] + x[2] * y[2]; fi;
    od;
  od;
  places := List([1 .. k], i -> base^(k - i));
  return List(PositionsProperty(table, c -> c <> 0),
              at -> [List(places, q -> QuoInt(at - 1, q) mod base), table[at]]);
end;;

# The coefficient of a full hand for everybody in a * b.
Full := function(a, b, hand)
  local total, x, i, powers;
  powers := List(b, t -> t[1]);
  total := 0;
  for x in a do
    i := PositionSorted(powers, List(x[1], p -> hand - p));
    if i <= Length(powers) and powers[i] = List(x[1], p -> hand - p) then
      total := total + x[2] * b[i][2];
    fi;
  od;
  return total;
end;;

# A round of l cards, moved along while the seats move by s, is left alone when its first card's
# seat comes back to itself after l steps.
Going := function(s, k, l)
  return Tidy(List(Filtered([1 .. k], j -> j^(s^l) = j), function(j)
    local powers, i;
    powers := ListWithIdenticalEntries(k, 0);
    for i in [0 .. l - 1] do powers[j^(s^i)] := powers[j^(s^i)] + 1; od;
    return [powers, 1];
  end));
end;;

# How many deals the pairs (a card change, s) leave alone, averaged over every card change.
LeftAlone := function(s, k, size, sets, hand)
  local one, within, among, known, power, total, class, cycles, first, c;
  one := [[ListWithIdenticalEntries(k, 0), 1]];
  within := []; known := NewDictionary([1], true);
  # m sets that change places in a round: the shuffles inside them come together as one of S_size.
  among := function(m)
    local terms, class, part, l;
    if not IsBound(within[m]) then
      terms := [];
      for class in ConjugacyClasses(SymmetricGroup(size)) do
        part := one;
        for l in CycleLengths(Representative(class), [1 .. size]) do
          part := Times(part, Going(s, k, m * l), hand);
        od;
        Append(terms, List(part, t -> [t[1], t[2] * Size(class) / Factorial(size)]));
      od;
      within[m] := Tidy(terms);
    fi;
    return within[m];
  end;
  power := function(rounds)
    local p;
    if rounds = [] then return one; fi;
    p := LookupDictionary(known, rounds);
    if p = fail then
      p := Times(power(rounds{[1 .. Length(rounds) - 1]}), among(rounds[Length(rounds)]), hand);
      AddDictionary(known, rounds, p);
    fi;
    return p;
  end;
  total := 0;
  for class in ConjugacyClasses(SymmetricGroup(sets)) do
    cycles := SortedList(CycleLengths(Representative(class), [1 .. sets]));
    # Cut the product in two near the middle, so that neither half grows large.
    first := 0; c := 0;
    while c + cycles[first + 1] <= sets / 2 do first := first + 1; c := c + cycles[first]; od;
    total := total + Size(class) / Factorial(sets)
      * Full(power(cycles{[1 .. first]}), power(cycles{[first + 1 .. Length(cycles)]}), hand);
  od;
  return total;
end;;

ByAverage := function(name, k, size, sets)
  local hand, alone, average;
  hand := size * sets / k;
  alone := s -> LeftAlone(s, k, size, sets, hand);
  average := g -> Sum(ConjugacyClasses(g), c -> Size(c) * alone(Representative(c))) / Size(g);
  SayCount(name, "cards_by_average", alone(()));
  SayCount(name, "seats_by_average", average(SeatGroup(k)));
end;;

for game in Games do
  if game[5] then ByOrbits(game[1], game[2], game[3], game[4]); fi;
  ByAverage(game[1], game[2], game[3], game[4]);
od;
