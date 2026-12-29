; Asking in full-size Fish, as a planner sees it (LG25; docs/common.md §8). Written from docs/rules.md, R.3.
;
; The planner sees every hand and moves for everybody. What it works towards is what the table has seen:
; which seats a card is ruled out for, and who has been shown to hold a card of a set.
(define (domain fish)
  (:requirements :typing :negative-preconditions :action-costs)
  (:types seat card kind way)
  (:predicates
    (against ?s ?t - seat)               ; they are on different teams (R.1.1)
    (of ?c - card ?k - kind)             ; the card is one of that set (R.1.3)
    (dealt ?s - seat ?c - card)          ; who was given the card
    (holds ?s - seat ?c - card)          ; who has it now
    (turn ?s - seat)
    (out ?c - card ?s - seat)            ; the table has seen that this seat does not hold the card
    (moved ?c - card)                    ; it has changed hands, so everybody knows where it is
    (shown ?s - seat ?k - kind)          ; this seat has been shown to hold a card of the set
    ; the shape of split that is wanted
    (each ?k - kind)                     ; every hand was dealt one card of this set
    (next ?w - way ?s ?t - seat)         ; round this ring, ?t comes after ?s
    (chosen) (goal-is ?w - way ?k - kind)
    (left-two ?s - seat))                ; the seat's card of the set may be there or one step round, no more
  (:functions (total-cost))

  ; An ask that misses: the asker holds ?x, another card of the set, and does not hold ?c (R.3.2). Nor does the
  ; seat asked, whose turn it now is (R.3.3).
  ;
  ; The seat asked has to hold a card (R.3.2), and that is left out. A seat starts with nine, so it matters only
  ; after nine hits. Leaving it out allows more, so it cannot hide a shorter way, and every plan is played in the
  ; real engine, which would refuse such an ask.
  (:action miss
    :parameters (?s ?t - seat ?c ?x - card ?k - kind)
    :precondition (and (chosen) (turn ?s) (against ?s ?t) (of ?c ?k) (of ?x ?k) (holds ?s ?x)
                       (not (holds ?s ?c)) (not (holds ?t ?c)))
    :effect (and (not (turn ?s)) (turn ?t) (out ?c ?s) (out ?c ?t) (shown ?s ?k)
                 (increase (total-cost) 1)))

  ; An ask that hits: the card moves, and the asker goes on (R.3.3).
  (:action hit
    :parameters (?s ?t - seat ?c ?x - card ?k - kind)
    :precondition (and (chosen) (turn ?s) (against ?s ?t) (of ?c ?k) (of ?x ?k) (holds ?s ?x) (holds ?t ?c))
    :effect (and (not (holds ?t ?c)) (holds ?s ?c) (moved ?c) (shown ?s ?k)
                 (increase (total-cost) 1)))

  ; These two are not moves of the game and cost nothing. The planner first says which ring it is after, before
  ; any ask, since that tells it at once how many asks are left. It ticks a seat off when its card is where the
  ; ring wants it.
  (:action aim
    :parameters (?w - way ?k - kind)
    :precondition (and (not (chosen)) (each ?k))
    :effect (and (chosen) (goal-is ?w ?k)))
  (:action tick
    :parameters (?s ?t ?a ?b ?d ?e - seat ?c - card ?w - way ?k - kind)
    :precondition (and (goal-is ?w ?k) (of ?c ?k) (dealt ?s ?c) (not (moved ?c)) (shown ?s ?k)
                       ; ?t is next round the ring, and the card is ruled out for the four after it
                       (next ?w ?s ?t) (next ?w ?t ?a) (next ?w ?a ?b) (next ?w ?b ?d) (next ?w ?d ?e)
                       (out ?c ?a) (out ?c ?b) (out ?c ?d) (out ?c ?e))
    :effect (left-two ?s)))
