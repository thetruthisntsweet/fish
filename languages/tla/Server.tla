------------------------------- MODULE Server -------------------------------
(* The table with the server around it: connections, inputs waiting their turn, what each page
   was last sent, and the bots' waits (LG9; docs/server.md sections 4 to 6).

   The server is one loop. Between its steps, connections open and close and players' messages
   arrive; each becomes an input that waits in the game's queue. A step takes one input, or wakes
   for a timer or a bot. Either way the timers due fire first; then the input is applied, or bots
   whose waits are over move; then each page is sent what has changed for it. Nothing comes in the
   middle of a step.

   The timers run out in any order (Table's AnyOrder), so this covers every speed of player, bot
   and network. What it checks does not depend on how long anything takes.

   Mended = FALSE is the server as it was until D175. *)
EXTENDS Table, Sequences

CONSTANTS MaxQueue,  \* how many inputs may wait at once
          Mended

VARIABLES page,   \* what each person's newest connection shows: "none" (there is none), "blank"
                  \* (nothing sent yet), "current", "old" (the game has moved on), or "lobby"
          queue,  \* the inputs waiting: <<kind, seat>>
          step,   \* where the loop is: "idle", "handle", "wake" or "send"
          need,   \* the seats to send to at the end of this step
          held,   \* the seats people held at the end of the last step
          moved,  \* something was applied in this step, so every bot's wait is out of date
          event,  \* an event happened in this step, so bots decide afresh whether to press
          canAsk, \* whether the player whose turn it is has an ask to make
          wait,   \* the bots waiting to move
          press,  \* the bots waiting to press Call
          ended

table == vars
server == <<page, queue, step, need, held, moved, event, canAsk, wait, press, ended>>
all == <<table, server>>

Live(s) == page[s] # "none"

----------------------------------------------------------------------------
(* Between steps. *)

Push(kind, s) == Len(queue) < MaxQueue /\ queue' = Append(queue, <<kind, s>>)

(* A player opens Fish. An older connection may still be open, or may be dead without the server
   having noticed: the new one takes its place. *)
Open(s) ==
  /\ step = "idle" /\ s \in People
  /\ IF s \in people /\ ~ended
     THEN page' = [page EXCEPT ![s] = "blank"] /\ Push("connected", s)
     ELSE page' = [page EXCEPT ![s] = "lobby"] /\ UNCHANGED queue
  /\ UNCHANGED <<table, step, need, held, moved, event, canAsk, wait, press, ended>>

(* The server notices that a player's newest connection has closed. *)
Close(s) ==
  /\ step = "idle" /\ Live(s)
  /\ page' = [page EXCEPT ![s] = "none"]
  /\ IF s \in people /\ ~ended THEN Push("gone", s) ELSE UNCHANGED queue
  /\ UNCHANGED <<table, step, need, held, moved, event, canAsk, wait, press, ended>>

(* A press or a move arrives. It may come from an older page that has not closed yet. *)
Arrive(s) ==
  /\ step = "idle" /\ ~ended /\ s \in people
  /\ Push("input", s)
  /\ UNCHANGED <<table, page, step, need, held, moved, event, canAsk, wait, press, ended>>

----------------------------------------------------------------------------
(* One step of the loop. *)

Begin ==
  /\ step = "idle" /\ ~ended
  /\ step' \in (IF queue # <<>> THEN {"handle", "wake"} ELSE {"wake"})
  /\ UNCHANGED <<table, page, queue, need, held, moved, event, canAsk, wait, press, ended>>

(* A page is out of date as soon as what its seat may see has changed, whether or not the server
   sends it anything. *)
Outdate(S) == page' = [x \in Seats |-> IF x \in S /\ page[x] = "current" THEN "old" ELSE page[x]]

(* What follows from a change at the table in which seat s moved (0 for a timer). A declaration in
   an open window, or a vote that decides nothing, can be seen only by the seat that made it, and
   is sent only there. *)
Private == phase' = phase /\ phase \in {"window", "vote"}
Quiet == phase' \in {"window", "assign"} \/ Private  \* not an event (R.4.2)

Note(s) ==
  /\ Outdate(IF Private THEN {s} ELSE Seats)
  /\ need' = need \cup (IF Private THEN {s} ELSE Seats)
  /\ moved' = TRUE
  /\ event' = (event \/ ~Quiet)
  /\ canAsk' \in (IF phase' = "turn" THEN BOOLEAN ELSE {TRUE})

Playable(s) == Move(s) /\ ((phase = "turn" /\ phase' # "window") => canAsk)

(* Timers fire before the input, or before the bots move. *)
Timer ==
  /\ step \in {"handle", "wake"} /\ phase # "over"
  /\ Fire
  /\ IF people' # people
     THEN Outdate(Seats) /\ need' = Seats /\ UNCHANGED <<moved, event, canAsk>>
     ELSE Note(0)
  /\ UNCHANGED <<queue, step, held, wait, press, ended>>

Nothing == UNCHANGED <<table, page, need, moved, event, canAsk>>
ShowOnly(s) == need' = need \cup {s} /\ UNCHANGED <<table, page, moved, event, canAsk>>

Handle ==
  /\ step = "handle"
  /\ LET kind == Head(queue)[1]
         s == Head(queue)[2]
     IN CASE kind = "connected" ->
               IF s \in people \ conn /\ phase # "over"
               THEN Connect(s) /\ need' = need \cup {s} /\ UNCHANGED <<page, moved, event, canAsk>>
               ELSE IF Mended /\ s \in conn THEN ShowOnly(s) ELSE Nothing
          [] kind = "gone" ->
               IF s \in conn /\ phase # "over"
               THEN Disconnect(s) /\ UNCHANGED <<page, need, moved, event, canAsk>>
               ELSE Nothing
          [] kind = "input" ->
               IF Mended /\ s \notin people THEN Nothing
               ELSE \/ ShowOnly(s)  \* refused: the sender is told, and shown the game as it is
                    \/ phase # "over" /\ Playable(s) /\ Note(s)
  /\ queue' = Tail(queue)
  /\ step' = "send"
  /\ UNCHANGED <<held, wait, press, ended>>

(* A bot whose wait is over moves, if the table is still as it was when the wait began. *)
BotMoves(s) ==
  /\ step = "wake" /\ people # {} /\ phase \notin {"over", "window"}
  /\ s \in wait /\ ~moved
  /\ Playable(s) /\ phase' # "window"
  /\ Note(s)
  /\ wait' = wait \ {s}
  /\ UNCHANGED <<queue, step, held, press, ended>>

(* Its press, if no event has come since it decided; it is dropped unless it is a turn. *)
BotPresses(s) ==
  /\ step = "wake" /\ people # {} /\ s \in press /\ ~event
  /\ press' = press \ {s}
  /\ IF phase = "turn" THEN Press(s) /\ Note(s) ELSE Nothing
  /\ UNCHANGED <<queue, step, held, wait, ended>>

Woken ==
  /\ step = "wake" /\ step' = "send"
  /\ UNCHANGED <<table, page, queue, need, held, moved, event, canAsk, wait, press, ended>>

(* The bots that may move now; on a turn only by asking, since a call starts with a press. *)
Movers ==
  {s \in Seats \ people :
     \/ phase = "turn" /\ s = current /\ canAsk
     \/ phase = "runout" /\ s = current
     \/ phase \in {"assign", "choose"} /\ s = caller
     \/ phase = "vote" /\ Team(s) = team /\ voted[s] = 0}

(* The end of a step. Pages are sent what changed; people whose seats went to bots are let go; the
   bots wait afresh; and the game ends if the rules ended it or nobody is left. *)
Send ==
  /\ step = "send"
  /\ LET handed == held \ people
         over == phase = "over" \/ people = {}
         free == IF over THEN People ELSE People \ people
         deciding == IF event THEN Seats \ people ELSE handed
         must == IF phase = "turn" /\ ~canAsk THEN {current} ELSE {}
     IN /\ page' = [s \in Seats |->
                      IF page[s] = "none" THEN "none"
                      ELSE IF s \in free THEN "lobby"
                      ELSE IF s \in need \cap conn THEN "current" ELSE page[s]]
        /\ wait' = IF over THEN {} ELSE (IF moved THEN {} ELSE wait) \cup Movers
        /\ IF over THEN press' = {}
           ELSE \E yes \in SUBSET deciding :
                  /\ must \cap deciding \subseteq yes  \* it holds only whole sets, and can prove one
                  /\ press' = (press \ deciding) \cup yes
        /\ ended' = over
        /\ queue' = IF over THEN <<>> ELSE queue
  /\ step' = "idle" /\ need' = {} /\ held' = people /\ moved' = FALSE /\ event' = FALSE
  /\ UNCHANGED <<table, canAsk>>

----------------------------------------------------------------------------
(* At the deal, some of the players are connected, and the first inputs say so. *)
InOrder(S) ==
  LET f[T \in SUBSET S] ==
        IF T = {} THEN <<>>
        ELSE LET s == CHOOSE x \in T : \A y \in T : x <= y
             IN <<<<"connected", s>>>> \o f[T \ {s}]
  IN f[S]

ServerInit ==
  /\ Init
  /\ \E there \in SUBSET People :
       /\ page = [s \in Seats |-> IF s \in there THEN "blank" ELSE "none"]
       /\ queue = InOrder(there)
  /\ step = "idle" /\ need = {} /\ held = People /\ moved = FALSE /\ event = FALSE
  /\ canAsk \in BOOLEAN
  /\ wait = Movers /\ press = IF current \notin People THEN {current} ELSE {}
  /\ ended = FALSE

ServerNext ==
  \/ \E s \in Seats : Open(s) \/ Close(s) \/ Arrive(s) \/ BotMoves(s) \/ BotPresses(s)
  \/ Begin \/ Timer \/ Handle \/ Woken \/ Send

ServerSpec == ServerInit /\ [][ServerNext]_all

----------------------------------------------------------------------------
(* What has to be true, with the numbers of the LG9 plan, section 5. *)

ServerTypeOK ==
  /\ page \in [Seats -> {"none", "blank", "current", "old", "lobby"}]
  /\ step \in {"idle", "handle", "wake", "send"}
  /\ need \subseteq Seats /\ wait \subseteq Seats \ people /\ press \subseteq Seats \ people

(* 2. R.8.4: nothing a person sent is applied once a bot has their seat. *)
NothingLate ==
  [][(step = "handle" /\ step' = "send" /\ Head(queue)[2] \notin people) => UNCHANGED table]_all

(* 6. With nothing waiting, every player's newest page shows the game as it is, and the table knows
   who is there. *)
Settled == step = "idle" /\ queue = <<>> /\ ~ended
PagesCurrent == Settled => \A s \in people : Live(s) => page[s] = "current"
KnowsWhoIsThere == Settled => \A s \in people : Live(s) = (s \in conn)

(* 7. R.8.8: a bot moves only on the state it waited for, presses only if no event has come since it
   decided to, and never declares in an open window. *)
BotsWait ==
  [][/\ (step = "wake" /\ wait' # wait) => ~moved
     /\ (step = "wake" /\ press' # press) => ~event]_all
WaitsAreCurrent == (step = "idle" /\ ~ended) => wait = Movers
BotsOpenOnly ==
  [][(step = "wake" /\ phase = "window" /\ phase' = "window") => declared' = declared]_all

(* 8. The game ends once: when the rules end it or nobody is left. Everyone is let go, and nothing
   happens at the table after. *)
EndsWhenDone == step = "idle" => (ended = (phase = "over" \/ people = {}))
LetGo == step = "idle" => \A s \in People : (ended \/ s \notin people) => page[s] \in {"none", "lobby"}
EndedOnce == [][ended => ended' /\ UNCHANGED table]_all

(* 9. Until then a timer is running, or the bot whose turn it is will move or press. *)
NeverStuckServer ==
  (step = "idle" /\ ~ended) =>
    \/ phaseT # Off \/ turnT # Off
    \/ phase \in Turns /\ current \in wait \cup press
=============================================================================
