------------------------------- MODULE Trace -------------------------------
(* Follows runs of the real server (scripts/server_runs.py) through Server.tla: each step the
   server took has to be one the model allows, ending in the state the server was in (LG9).

   Every variable of the model is compared after every step but two: `need`, which no one outside
   the server's loop can see and which shows in the pages, and `ago`, which has no use without a
   clock. A step the model does not allow leaves TLC with nowhere to go, and it reports a deadlock
   at that step of that run. *)
EXTENDS Server, Json, IOUtils

Runs == ndJsonDeserialize(IOEnv.RUNS)

VARIABLES run, at

SetOf(list) == {list[i] : i \in DOMAIN list}
On(timer) == timer # Off

(* The model's state is the one written down in row r. *)
Is(r) ==
  /\ phase = r.phase /\ current = r.current /\ caller = r.caller /\ team = r.team
  /\ holding = r.holding /\ declared = r.declared /\ voted = r.voted
  /\ people = SetOf(r.people) /\ conn = SetOf(r.conn)
  /\ On(phaseT) = r.phaseT /\ On(turnT) = r.turnT /\ \A s \in Seats : On(awayT[s]) = r.awayT[s]
  /\ page = r.page /\ queue = r.queue /\ step = r.step /\ held = SetOf(r.held)
  /\ moved = r.moved /\ event = r.event /\ canAsk = r.canAsk
  /\ wait = SetOf(r.wait) /\ press = SetOf(r.press) /\ ended = r.ended

Step(r) ==
  CASE r.kind = "Open" -> Open(r.seat)
    [] r.kind = "Close" -> Close(r.seat)
    [] r.kind = "Arrive" -> Arrive(r.seat)
    [] r.kind = "Nothing" -> UNCHANGED all  \* an older page's connection ended
    [] r.kind = "Begin" -> Begin
    [] r.kind = "Timer" -> Timer
    [] r.kind = "Handle" -> Handle
    [] r.kind = "BotMoves" -> BotMoves(r.seat)
    [] r.kind = "BotPresses" -> BotPresses(r.seat)
    [] r.kind = "Woken" -> Woken
    [] r.kind = "Send" -> Send

TraceInit ==
  /\ run \in DOMAIN Runs /\ at = 1
  /\ ServerInit
  /\ Is(Runs[run][1])

TraceNext ==
  \/ /\ at < Len(Runs[run])
     /\ at' = at + 1 /\ run' = run
     /\ Step(Runs[run][at + 1])
     /\ Is(Runs[run][at])'  \* with at' = at + 1
  \/ at = Len(Runs[run]) /\ UNCHANGED <<all, run, at>>  \* the whole run has been followed

TraceSpec == TraceInit /\ [][TraceNext]_<<all, run, at>>
=============================================================================
