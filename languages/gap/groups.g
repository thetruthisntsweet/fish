# The two groups of Fish, from a few generators (LG4; docs/symmetry.md).
#
# Written from docs/rules.md (R.1.1, R.1.3, R.8.1) and A1's words, not from the Python.
# GAP counts from 1: seat s is point s + 1, and card c is point c + 1.
# Every fact is printed as "name value"; scripts/groups.py compares them.

Say := function(name, value) Print(name, " ", value, "\n"); end;

# ---------------------------------------------------------------- cards (R.1.3)

CardsInSet := 6;; NumberOfSets := 9;;
CardCount := CardsInSet * NumberOfSets;;
CardSets := List([0 .. NumberOfSets - 1], s -> [CardsInSet * s + 1 .. CardsInSet * (s + 1)]);;

CardGenerators := [
  (1,2),                                                             # two cards of the first set
  PermList(Concatenation([2 .. CardsInSet], [1], [CardsInSet + 1 .. CardCount])),  # that set, one round
  PermList(Concatenation(CardSets[2], CardSets[1], [2 * CardsInSet + 1 .. CardCount])),  # two sets
  PermList(Concatenation(CardSets{Concatenation([2 .. NumberOfSets], [1])}))            # the sets, round
];;
Cards := Group(CardGenerators);;

KeepsSets := g -> ForAll(CardSets, b -> OnSets(b, g) in CardSets);;

Say("card_order", Size(Cards));
Say("card_keeps_sets", ForAll(CardGenerators, KeepsSets));
Say("card_is_wreath", Cards = WreathProduct(SymmetricGroup(CardsInSet), SymmetricGroup(NumberOfSets)));
Say("card_moves_every_card_to_every_card", IsTransitive(Cards, [1 .. CardCount]));

# ---------------------------------------------------------------- seats (R.1.1, R.8.1)

Teams := [[1,2,3], [4,5,6]];;
Step := (1,2,3)(4,5,6);;                      # the next teammate clockwise
Everyone := SymmetricGroup(6);;

Turn := (1,2,3);;                             # one team turned, the other left alone
Swap := (1,4)(2,5)(3,6);;                     # the two teams change places
Seats := Group(Turn, Swap);;

TeamKeeping := Stabilizer(Everyone, Teams, OnSetsSets);;
StepKeeping := Centralizer(Everyone, Step);;

# R.8.1 itself: a first team, a starting player on each, then team by team, each time the next
# teammate clockwise. The largest group that turns such orders into such orders.
PriorityFrom := function(a, b)
  return [a, b, a^Step, b^Step, a^(Step^2), b^(Step^2)];
end;;
Orders := Set(Concatenation(
  List(Cartesian(Teams[1], Teams[2]), p -> PriorityFrom(p[1], p[2])),
  List(Cartesian(Teams[2], Teams[1]), p -> PriorityFrom(p[1], p[2]))));;
OrderKeeping := Stabilizer(Everyone, Orders, OnSetsTuples);;

Say("orders", Length(Orders));
Say("rule_example_is_an_order", [1,4,2,5,0,3] + 1 in Orders);
Say("seat_order", Size(Seats));
Say("seat_structure_is_c3_wr_c2",
    IsomorphismGroups(Seats, WreathProduct(CyclicGroup(IsPermGroup, 3), SymmetricGroup(2))) <> fail);
Say("team_keeping", Size(TeamKeeping));
Say("step_keeping", Size(StepKeeping));
Say("seats_are_step_keeping", Seats = StepKeeping);
Say("seats_are_order_keeping", Seats = OrderKeeping);
Say("step_keeping_keeps_teams", IsSubgroup(TeamKeeping, StepKeeping));
Say("seat_moves_every_seat_to_every_seat", IsTransitive(Seats, [1 .. 6]));

Failing := Difference(AsList(TeamKeeping), AsList(Seats));;
Say("team_keeping_but_failing", Length(Failing));
# A reflection leaves one seat of a team where it is and changes the other two.
Reflections := Filtered(AsList(TeamKeeping), g -> ForAny(Teams, t -> OnSets(t, g) = t
    and Number(t, s -> s^g = s) = 1));;
Say("reflections", Length(Reflections));
Say("every_reflection_fails", IsSubset(Failing, Reflections));

# ---------------------------------------------------------------- the library's lists
#
# scripts/groups.py writes OurSeats, OurOrders, OurCards and OurProducts before reading this file.

if IsBound(OurSeats) then
  Say("our_seats", Length(Set(OurSeats)));
  Say("our_seats_are_the_group", Set(OurSeats, PermList) = Set(AsList(Seats)));
  Say("our_orders_are_the_orders", Set(OurOrders) = Orders);
  Say("our_cards", Length(OurCards));
  Say("our_cards_in_the_group", ForAll(OurCards, c -> PermList(c) in Cards));
  Say("our_cards_make_the_group", Group(List(OurCards, PermList)) = Cards);
  # [a, b, a after b, the inverse of a]; GAP writes "b, then a" as b * a.
  Say("our_products", Length(OurProducts));
  Say("our_products_agree", ForAll(OurProducts, p ->
      PermList(p[2]) * PermList(p[1]) = PermList(p[3]) and PermList(p[1])^-1 = PermList(p[4])));
fi;
