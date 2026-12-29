; The last two sets of a game of Fish, as a planner sees them (LG25; docs/common.md §8). Written from
; docs/rules.md, R.3, and docs/common.md §2.
;
; The planner picks one card from every hand and passes each one step round a ring of the six seats. That gives a
; second deal, the double, in which every hand is another. Then it looks for asks after which the table can
; tell the real deal and its double from all others, and not from each other. Those two deals are a split.
; So every ask has to be allowed, and answered the same, in both.
(define (domain endgame)
  (:requirements :typing :negative-preconditions :action-costs)
  (:types seat card kind way)
  (:predicates
    (against ?s ?t - seat)               ; they are on different teams (R.1.1)
    (of ?c - card ?k - kind)             ; the card is one of that set (R.1.3)
    (dealt ?s - seat ?c - card)          ; who held the card when seven sets had been called
    (holds ?s - seat ?c - card)          ; who has it now
    (double ?s - seat ?c - card)         ; who would have it now in the double
    (turn ?s - seat)
    (out ?c - card ?s - seat)            ; the table has seen that this seat did not hold the card
    (moved ?c - card)                    ; it has changed hands, so everybody knows where it is
    (next ?w - way ?s ?t - seat)         ; round this ring, ?t comes after ?s
    (start) (ring ?w - way) (asking)
    (picked ?s - seat) (passed ?c - card)
    (done ?c - card))                    ; the card is where the goal wants it
  (:functions (total-cost))

  ; Before the first ask, at no cost: a ring, and the card each seat passes on.
  (:action choose-ring
    :parameters (?w - way)
    :precondition (start)
    :effect (and (not (start)) (ring ?w)))
  (:action pass-on
    :parameters (?s ?t - seat ?c - card ?w - way)
    :precondition (and (ring ?w) (next ?w ?s ?t) (dealt ?s ?c) (not (picked ?s)))
    :effect (and (picked ?s) (passed ?c) (not (double ?s ?c)) (double ?t ?c)))
  (:action begin
    :parameters (?s ?t ?a ?b ?d ?e - seat ?w - way)
    :precondition (and (ring ?w) (not (asking)) (next ?w ?s ?t) (next ?w ?t ?a) (next ?w ?a ?b)
                       (next ?w ?b ?d) (next ?w ?d ?e) (picked ?s) (picked ?t) (picked ?a) (picked ?b)
                       (picked ?d) (picked ?e))
    :effect (asking))

  ; An ask that misses, in both deals. The asker holds another card of the set in each: ?x, and ?y in the double
  ; (R.3.2, R.3.3). That the seat asked holds a card is left out: hands may run out here, and the real engine,
  ; which plays every plan, would refuse such an ask.
  (:action miss
    :parameters (?s ?t - seat ?c ?x ?y - card ?k - kind)
    :precondition (and (asking) (turn ?s) (against ?s ?t) (of ?c ?k) (of ?x ?k) (of ?y ?k)
                       (holds ?s ?x) (double ?s ?y) (not (holds ?s ?c)) (not (double ?s ?c))
                       (not (holds ?t ?c)) (not (double ?t ?c)))
    :effect (and (not (turn ?s)) (turn ?t) (out ?c ?s) (out ?c ?t) (increase (total-cost) 1)))

  ; An ask that hits, in both. The card moves, and the asker goes on.
  (:action hit
    :parameters (?s ?t - seat ?c ?x ?y - card ?k - kind)
    :precondition (and (asking) (turn ?s) (against ?s ?t) (of ?c ?k) (of ?x ?k) (of ?y ?k)
                       (holds ?s ?x) (double ?s ?y) (holds ?t ?c) (double ?t ?c))
    :effect (and (not (holds ?t ?c)) (holds ?s ?c) (not (double ?t ?c)) (double ?s ?c) (moved ?c)
                 (increase (total-cost) 1)))

  ; At no cost: a card is done when it has moved, when it is ruled out for all seats but its own, or, if it was
  ; passed on, for all but its own and the next.
  (:action done-moved
    :parameters (?c - card)
    :precondition (and (asking) (moved ?c))
    :effect (done ?c))
  (:action done-out
    :parameters (?s ?t ?a ?b ?d ?e - seat ?c - card ?w - way)
    :precondition (and (asking) (ring ?w) (dealt ?s ?c) (next ?w ?s ?t) (next ?w ?t ?a) (next ?w ?a ?b)
                       (next ?w ?b ?d) (next ?w ?d ?e)
                       (out ?c ?t) (out ?c ?a) (out ?c ?b) (out ?c ?d) (out ?c ?e))
    :effect (done ?c))
  (:action done-ring
    :parameters (?s ?t ?a ?b ?d ?e - seat ?c - card ?w - way)
    :precondition (and (asking) (ring ?w) (passed ?c) (dealt ?s ?c) (next ?w ?s ?t) (next ?w ?t ?a)
                       (next ?w ?a ?b) (next ?w ?b ?d) (next ?w ?d ?e)
                       (out ?c ?a) (out ?c ?b) (out ?c ?d) (out ?c ?e))
    :effect (done ?c)))
