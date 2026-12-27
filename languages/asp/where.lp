% Where can each card be? Everything the rules say about it, and nothing else (LG2).
%
% Moment 0 is just before the first event the player remembers, and moment T+1 just after event T.
% Given, for one player at one moment of a game:
%   last(N)              N events are remembered, numbered 0 to N-1
%   ask(T,A,B,C,yes/no)  event T: seat A asked seat B for card C, and the answer
%   call(T,S)            event T: a call of set S; and for each of its cards
%   shown(T,C,P)         ... card C was seen to be with seat P
%   scored(S)            set S is out of play now
%   size(P,N)            seat P holds N cards now
%   hand(P,C)            the player looking is seat P, and holds card C (none for the public view)
% Each answer set is one way the cards can lie, now and at every moment remembered.

seat(0..5).  card(0..53).  in_set(C, C/6) :- card(C).
moment(0..N) :- last(N).

% The cards in play at the first moment: those still in play, and those of sets called since.
in_play(C, 0) :- in_set(C,S), not scored(S).
in_play(C, 0) :- in_set(C,S), call(_,S).

% Every card in play is with exactly one seat. (R.1.4)
{ at(C,P,0) : seat(P) } = 1 :- in_play(C,0).

% A card moves only when an ask succeeds, and then it goes to the asker. (R.3.3)
at(C,A,T+1) :- ask(T,A,_,C,yes).
taken(C,T)  :- ask(T,_,_,C,yes).

% A called set's cards leave play. Every other card stays where it is. (R.4.5)
taken(C,T)  :- call(T,S), in_set(C,S).
at(C,P,T+1) :- at(C,P,T), not taken(C,T), moment(T+1).

% Whoever asks for a card does not hold it, but holds another of its set. (R.3.2)
:- ask(T,A,_,C,_), at(C,A,T).
holds_of(P,S,T) :- at(C,P,T), in_set(C,S), ask(T,P,_,_,_).
:- ask(T,A,_,C,_), in_set(C,S), not holds_of(A,S,T).

% The seat asked holds a card. (R.3.2)
holds_any(P,T) :- at(_,P,T), ask(T,_,P,_,_).
:- ask(T,_,B,_,_), not holds_any(B,T).

% The answer is true. (R.2.4, R.3.3)
:- ask(T,_,B,C,yes), not at(C,B,T).
:- ask(T,_,B,C,no), at(C,B,T).

% A call shows who held each of its cards. (R.2.3)
:- shown(T,C,P), not at(C,P,T).

% The hand sizes on the screen are true now, and so is the player's own hand. (R.2.1, R.2.2)
:- size(P,N), last(M), #count { C : at(C,P,M) } != N.
:- hand(P,C), last(M), not at(C,P,M).

#show.
#show at(C,P) : at(C,P,M), last(M).
#defined ask/5.  #defined call/2.  #defined shown/3.  #defined scored/1.  #defined hand/2.
