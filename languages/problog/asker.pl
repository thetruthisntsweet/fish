% Players who ask at random, as a story (LG23; docs/placebo.md §9).
%
% The cards are dealt evenly. Whoever has the turn picks one of its legal asks, each as likely as any
% other. The answer, the card and the turn follow from the rules (R.3). Nothing here says how much an
% ask gives away: ProbLog works that out from the story and from the asks that were seen.
%
% A table is a list of the sets in play, each with the seat that holds each of its cards:
% [set(0, [2, 0, 1, 3]), set(1, [...])]. Card 1 of set 0 is card(0, 1).
%
% scripts/random_asker.py writes the case below this program:
%   team(S, T).         the seats and their teams
%   dealt([set(K, [...]), ...]).   who was dealt each card, or "hidden" where that is not known
%   room([S-N, ...]).   how many of the hidden cards each seat was dealt
%   may(card(K, I), S). a hidden card may have been dealt to seat S
%   first(S).           who has the first turn
%   seen([...]).        what happened: ask(Asker, Asked, Card, Answer), called(Set), turn(Seat)
%   wanted(Card).       a card to ask about

:- use_module(library(lists)).

% ---------------------------------------------------------------- the deal

% One hidden card at a time, to each seat as likely as the places it still has. What cannot have been
% is dropped, which is what being told so means.
deal([], _, []).
deal([set(K, Cards)|Sets], Room, [set(K, Holders)|Table]) :-
    fill(K, 0, Cards, Room, Holders, Left),
    deal(Sets, Left, Table).

fill(_, _, [], Room, [], Room).
fill(K, I, [hidden|Cards], Room, [Seat|Holders], Left) :-
    weights(Room, Seats, Weights),
    select_weighted(place(K, I), Weights, Seats, Seat, _),
    may(card(K, I), Seat),
    less(Seat, Room, Fewer),
    J is I + 1,
    fill(K, J, Cards, Fewer, Holders, Left).
fill(K, I, [Seat|Cards], Room, [Seat|Holders], Left) :-
    Seat \= hidden,
    J is I + 1,
    fill(K, J, Cards, Room, Holders, Left).

weights([], [], []).
weights([Seat-N|Room], [Seat|Seats], [N|Weights]) :- N > 0, weights(Room, Seats, Weights).
weights([_-0|Room], Seats, Weights) :- weights(Room, Seats, Weights).

less(Seat, [Seat-N|Room], [Seat-M|Room]) :- M is N - 1.
less(Seat, [Other-N|Room], [Other-N|Left]) :- Seat \= Other, less(Seat, Room, Left).

% ---------------------------------------------------------------- asking

% A legal ask: an opponent with cards, and a card the asker lacks, of a set it holds a card of and
% that is in play (R.3.1, R.3.2).
legal(Table, Asker, ask(Asked, card(K, I))) :-
    opponent(Table, Asker, Asked),
    member(set(K, Holders), Table),
    memberchk(Asker, Holders),
    nth0(I, Holders, Holder),
    Holder \= Asker.

opponent(Table, Asker, Asked) :-
    team(Asker, Mine), team(Asked, Theirs), Mine \= Theirs,
    member(set(_, Holders), Table),
    memberchk(Asked, Holders).

holder(Table, card(K, I), Seat) :- member(set(K, Holders), Table), nth0(I, Holders, Seat).

% The answer, the table and the turn after an ask (R.3.3).
after(yes, Table, Asker, Asked, Card, New, Asker) :-
    holder(Table, Card, Asked),
    give(Table, Card, Asker, New).
after(no, Table, _, Asked, Card, Table, Asked) :-
    holder(Table, Card, Holder), Holder \= Asked.

give([set(K, Holders)|Sets], card(K, I), Seat, [set(K, New)|Sets]) :- put(I, Holders, Seat, New).
give([set(K, Holders)|Sets], card(L, I), Seat, [set(K, Holders)|New]) :-
    K \= L, give(Sets, card(L, I), Seat, New).
put(0, [_|Rest], Seat, [Seat|Rest]).
put(I, [Holder|Rest], Seat, [Holder|New]) :- I > 0, J is I - 1, put(J, Rest, Seat, New).

% ---------------------------------------------------------------- the story

% story(What is still to come, which event it is, the table, whose turn, the table at the end).
% findall gives an ask as often as there are reasons for it to be legal, and sort keeps it once.
% That the seen ask is legal and gets that answer is looked at first only to save time.
story([], _, Table, _, Table).
story([ask(Asker, Asked, Card, Answer)|More], T, Table, Asker, End) :-
    after(Answer, Table, Asker, Asked, Card, New, Next),
    legal(Table, Asker, ask(Asked, Card)),
    findall(Ask, legal(Table, Asker, Ask), Found),
    sort(Found, Asks),
    select_uniform(pick(T), Asks, ask(Asked, Card), _),
    U is T + 1,
    story(More, U, New, Next, End).
story([called(K)|More], T, Table, Turn, End) :-
    select(set(K, _), Table, Rest),
    U is T + 1,
    story(More, U, Rest, Turn, End).
story([turn(Seat)|More], T, Table, _, End) :- U is T + 1, story(More, U, Table, Seat, End).

game(End) :-
    dealt(Cards), room(Room), deal(Cards, Room, Table),
    seen(Seen), first(Seat), story(Seen, 1, Table, Seat, End).

happened :- game(_).
at(Card, Seat) :- game(End), wanted(Card), holder(End, Card, Seat).
