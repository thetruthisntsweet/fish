------------------------------- MODULE Table -------------------------------
(* One table of the website's game, and every order in which presses, moves, votes, dropped
   connections and timers can come (LG9; docs/server.md section 4, rules R.4 to R.6 and R.8).

   The cards are left out. Wherever the rules engine would decide something (whether an ask or a
   call was right, who gets the turn, whether the game ends), every answer is tried. So this
   allows everything a real table can do, and some things it cannot.

   Time goes in steps, and each timer is the number of steps it has left. The durations keep the
   real ones' order: the window, the choice, then the assignment and coming back (equal), then the
   turn. The server may notice a timer late, by up to MaxLate steps, so a timer can stand below
   zero: it fell due that many steps ago. Before any input is taken, every timer due fires, the
   earliest first, as if at the moment it fell due.

   With AnyOrder there is no clock: any running timer may run out at any moment. *)
EXTENDS Integers, FiniteSets

CONSTANTS Seats,    \* 1..n; the first half play the rest (R.1.1)
          People,   \* the seats people hold at the deal; bots hold the rest
          MaxLate,
          AnyOrder

VARIABLES phase,    \* what the game waits for
          current,  \* whose turn it is, or was when a window or call broke in; 0 for nobody
          caller,   \* who assigns the call, or then chooses; else 0
          team,     \* the team that votes; else -1
          holding,  \* in run-out, the team that still has cards; else -1
          declared, \* how often each seat has declared in this window
          voted,    \* how often each seat has voted in this vote
          people,   \* the seats people hold now
          conn,     \* the seats whose person is connected
          phaseT, turnT, awayT, \* the timers
          ago       \* steps since the last thing was recorded, as far as MaxLate + 1

vars == <<phase, current, caller, team, holding, declared, voted, people, conn,
          phaseT, turnT, awayT, ago>>

Off == 100
None == [s \in Seats |-> 0]
Team(s) == IF 2 * s <= Cardinality(Seats) THEN 0 ELSE 1
Members(t) == {s \in Seats : Team(s) = t}
Teams == {0, 1}
Turns == {"turn", "runout"}

WindowLasts == 1
ChoiceLasts == 2
AssignLasts == 3
AwayLasts == 3
TurnLasts == 4

(* How long the timer of a phase lasts; Off if it has none (R.8.5). *)
Lasts(p) == CASE p = "window" -> WindowLasts
              [] p = "assign" -> AssignLasts
              [] p \in {"choose", "vote"} -> ChoiceLasts
              [] OTHER -> Off

(* A timer started at the moment `at` (0 now, -2 two steps ago). *)
Started(duration, at) == IF AnyOrder THEN 1 ELSE duration + at

----------------------------------------------------------------------------
(* The timers running, each as <<steps left, kind, seat>>. Those that fall due together go in this
   order: the phase's own, the turn's, then people away, by seat. *)
Running == (IF phaseT # Off THEN {<<phaseT, 0, 0>>} ELSE {})
             \cup (IF turnT # Off THEN {<<turnT, 1, current>>} ELSE {})
             \cup {<<awayT[s], 2, s>> : s \in {x \in Seats : awayT[x] # Off}}

Before(a, b) == \/ a[1] < b[1]
                \/ a[1] = b[1] /\ a[2] < b[2]
                \/ a[1] = b[1] /\ a[2] = b[2] /\ a[3] <= b[3]

Due == {t \in Running : t[1] <= 0}
First == {t \in Due : \A u \in Due : Before(t, u)}
CanFire == IF AnyOrder THEN Running ELSE First

(* An input is taken only once every timer due has fired. *)
Ready == phase # "over" /\ (AnyOrder \/ Due = {})

(* Who can send anything: a connected person, or a bot. *)
Present(s) == s \in conn \/ s \notin people

----------------------------------------------------------------------------
(* The game goes to phase p at the moment `at`. *)
Go(p, cur, cal, tm, hold, at) ==
  /\ phase' = p /\ current' = cur /\ caller' = cal /\ team' = tm /\ holding' = hold
  /\ phaseT' = IF Lasts(p) = Off THEN Off ELSE Started(Lasts(p), at)
  /\ turnT' = IF p \in Turns /\ cur \in people THEN Started(TurnLasts, at) ELSE Off
  /\ awayT' = IF p = "over" THEN [s \in Seats |-> Off] ELSE awayT
  /\ voted' = None
  /\ ago' = -at
  /\ UNCHANGED <<people, conn>>

Over(at) == Go("over", 0, 0, -1, -1, at)
Runout(t, at) == \E s \in Members(t) : Go("runout", s, 0, -1, t, at)
Turn(s, at) == Go("turn", s, 0, -1, -1, at)

(* What can follow a call (R.5, R.6.2, R.7). *)
AfterCall(correct, at) ==
  /\ declared' = None
  /\ \/ Over(at)
     \/ \E t \in (IF holding = -1 THEN Teams ELSE {holding}) : Runout(t, at)
     \/ /\ holding = -1
        /\ IF correct THEN Go("choose", 0, caller, -1, -1, at)
                      ELSE Go("vote", 0, 0, 1 - Team(caller), -1, at)

----------------------------------------------------------------------------
(* What players do. A refused input changes nothing, so it is not written here. *)

Ask(s) ==
  /\ phase = "turn" /\ s = current
  /\ declared' = None
  /\ \/ Turn(s, 0)
     \/ \E o \in Members(1 - Team(s)) : Turn(o, 0)
     \/ \E t \in Teams : Runout(t, 0)
     \/ Over(0)

(* The first press opens the window (R.8.3). *)
Press(s) ==
  \/ /\ phase = "turn"
     /\ declared' = [None EXCEPT ![s] = 1]
     /\ Go("window", current, 0, -1, -1, 0)
  \/ /\ phase = "window" /\ declared[s] = 0
     /\ declared' = [declared EXCEPT ![s] = @ + 1]
     /\ ago' = 0
     /\ UNCHANGED <<phase, current, caller, team, holding, voted, people, conn, phaseT, turnT, awayT>>

(* In run-out the selected caller names a set, and then has the time to assign it. *)
Name(s) ==
  /\ phase = "runout" /\ s = current
  /\ declared' = None
  /\ Go("assign", current, s, -1, holding, 0)

Assign(s) ==
  /\ phase = "assign" /\ s = caller
  /\ \E correct \in BOOLEAN : AfterCall(correct, 0)

Choose(s) ==
  /\ phase = "choose" /\ s = caller
  /\ declared' = None
  /\ \E t \in Members(Team(s)) : Turn(t, 0)

Vote(s) ==
  /\ phase = "vote" /\ Team(s) = team /\ voted[s] = 0
  /\ declared' = None
  /\ IF \A m \in Members(team) \ {s} : voted[m] > 0
     THEN \E t \in Members(team) : Turn(t, 0)
     ELSE /\ voted' = [voted EXCEPT ![s] = @ + 1]
          /\ ago' = 0
          /\ UNCHANGED <<phase, current, caller, team, holding, people, conn, phaseT, turnT, awayT>>

Move(s) == Ask(s) \/ Press(s) \/ Name(s) \/ Assign(s) \/ Choose(s) \/ Vote(s)

(* A bot never declares in a window someone else opened (R.8.8). *)
Act(s) == Ready /\ Present(s) /\ (phase = "window" => s \in people) /\ Move(s)

Connect(s) ==
  /\ Ready /\ s \in people \ conn
  /\ conn' = conn \cup {s}
  /\ awayT' = [awayT EXCEPT ![s] = Off]
  /\ ago' = 0
  /\ UNCHANGED <<phase, current, caller, team, holding, declared, voted, people, phaseT, turnT>>

Disconnect(s) ==
  /\ Ready /\ s \in conn
  /\ conn' = conn \ {s}
  /\ awayT' = [awayT EXCEPT ![s] = Started(AwayLasts, 0)]
  /\ ago' = 0
  /\ UNCHANGED <<phase, current, caller, team, holding, declared, voted, people, phaseT, turnT>>

----------------------------------------------------------------------------
(* What the clock does. *)

HandOver(s, at) ==
  /\ people' = people \ {s}
  /\ conn' = conn \ {s}
  /\ awayT' = [awayT EXCEPT ![s] = Off]
  /\ turnT' = IF s = current THEN Off ELSE turnT
  /\ ago' = -at
  /\ UNCHANGED <<phase, current, caller, team, holding, declared, voted, phaseT>>

(* A phase's timer runs out: the window closes and one of the calls declared goes ahead; a call
   not assigned in time is wrong; the seed chooses for whoever did not. *)
PhaseEnds(at) ==
  \/ /\ phase = "window"
     /\ declared' = None
     /\ \E s \in {x \in Seats : declared[x] > 0} : Go("assign", current, s, -1, -1, at)
  \/ phase = "assign" /\ AfterCall(FALSE, at)
  \/ /\ phase \in {"choose", "vote"}
     /\ declared' = None
     /\ \E s \in Members(IF phase = "vote" THEN team ELSE Team(caller)) : Turn(s, at)

Fire ==
  \E t \in CanFire :
    LET at == IF AnyOrder THEN 0 ELSE t[1]
    IN IF t[2] = 0 THEN PhaseEnds(at) ELSE HandOver(t[3], at)

Less(t) == IF t = Off THEN Off ELSE t - 1

Tick ==
  /\ ~AnyOrder /\ Running # {}
  /\ \A t \in Running : t[1] > -MaxLate
  /\ phaseT' = Less(phaseT) /\ turnT' = Less(turnT)
  /\ awayT' = [s \in Seats |-> Less(awayT[s])]
  /\ ago' = IF ago > MaxLate THEN ago ELSE ago + 1
  /\ UNCHANGED <<phase, current, caller, team, holding, declared, voted, people, conn>>

----------------------------------------------------------------------------
(* At the deal nobody has connected yet, and each person has the time to come back to do it. *)
Init ==
  /\ phase = "turn" /\ current \in Seats /\ caller = 0 /\ team = -1 /\ holding = -1
  /\ declared = None /\ voted = None
  /\ people = People /\ conn = {}
  /\ phaseT = Off
  /\ turnT = IF current \in People THEN Started(TurnLasts, 0) ELSE Off
  /\ awayT = [s \in Seats |-> IF s \in People THEN Started(AwayLasts, 0) ELSE Off]
  /\ ago = 0

Next == Tick \/ Fire \/ \E s \in Seats : Act(s) \/ Connect(s) \/ Disconnect(s)

Spec == Init /\ [][Next]_vars

----------------------------------------------------------------------------
(* What has to be true. The numbers are those of the LG9 plan, section 5; lines 6, 7 and part of 2
   and 8 need the messages, and are in Server.tla. *)

TypeOK ==
  /\ phase \in {"turn", "window", "assign", "choose", "vote", "runout", "over"}
  /\ current \in Seats \cup {0} /\ caller \in Seats \cup {0}
  /\ people \subseteq People /\ conn \subseteq people
  /\ (phase \in Turns) => current # 0
  /\ (phase \in {"assign", "choose"}) => caller # 0
  /\ (phase = "vote") = (team # -1)

(* 1. R.8.4: the turn timer runs exactly while a person has the turn, and never beside a phase's. *)
TurnTimer == (turnT # Off) = (phase \in Turns /\ current \in people)
OneTimer == ~(turnT # Off /\ phaseT # Off)

(* 2. R.8.4: a person away has the time to come back running, exactly while they are away. *)
AwayTimer == \A s \in Seats : (awayT[s] # Off) = (s \in people \ conn /\ phase # "over")

(* 4. R.4.3, R.5.2: once each, and only those who may. *)
OnceEach ==
  /\ \A s \in Seats : declared[s] <= 1 /\ voted[s] <= 1
  /\ \A s \in Seats : declared[s] > 0 => phase = "window"
  /\ \A s \in Seats : voted[s] > 0 => phase = "vote" /\ Team(s) = team
  /\ phase = "window" => \E s \in Seats : declared[s] > 0

(* 5. R.8.5: no timer has more left than its length less the time since the last record, which is
   what a timer that was started late, or never, would have. *)
OnTime ==
  AnyOrder \/ /\ phaseT # Off => phaseT <= Lasts(phase) - ago
              /\ turnT # Off => turnT <= TurnLasts - ago
              /\ \A s \in Seats : awayT[s] # Off => awayT[s] <= AwayLasts - ago

(* 9. Until the game is over a timer is running, or a bot has the turn. *)
NeverStuck ==
  phase # "over" => (phaseT # Off \/ turnT # Off \/ (phase \in Turns /\ current \notin people))

(* 2. A seat a bot has stays the bot's; and nobody loses a seat but by a turn that ran out, or by
   being away too long. Someone back in time keeps it. *)
SeatsKept ==
  [][/\ people' \subseteq people
     /\ \A s \in people \ people' :
          \/ s = current /\ phase \in Turns /\ (AnyOrder \/ turnT <= 0)
          \/ s \notin conn /\ (AnyOrder \/ awayT[s] <= 0)
     /\ \A s \in conn' \ conn : s \in people /\ (AnyOrder \/ awayT[s] > 0)]_vars

(* 3. R.8.3: a window opens only on a turn, ends only when its time is up, and then only with one of
   the calls declared in it. *)
Windows ==
  [][/\ (phase = "window" /\ phase' # "window") =>
          /\ phase' = "assign" /\ (AnyOrder \/ phaseT <= 0)
          /\ caller' \in Seats /\ declared[caller'] > 0
     /\ (phase # "window" /\ phase' = "window") => phase = "turn"
     /\ phase = "window" => current' = current]_vars

(* 5. R.8.5: what a timer does is recorded at the moment it fell due, and the log never goes back. *)
Recorded ==
  [][(~AnyOrder /\ Fire) => \E t \in First : ago' = -t[1] /\ -t[1] <= ago]_vars

(* 8. Nothing happens after the end. *)
Ended == [][phase # "over"]_vars
=============================================================================
