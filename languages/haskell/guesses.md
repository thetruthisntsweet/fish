# Guesses

Places where rules.md and determinism.md did not settle what to do. "Sure" is how likely I
think it is that the project's own program does the same. Guesses 1-34 were written before any
code; later ones are marked as added while coding or checking, and none has been removed.

## A. Windows

1. **R.4.2, R.8.6, §9: how does an environment window close?** Chose: by itself, the moment the
   sixth seat has answered (declared or passed). Why: "every agent is asked in every window", and
   there is a `Pass` action and a `responded` flag. Sure: 80%. Other reading: a separate "close"
   action is recorded after the sixth answer.
2. **R.4.2: how does an environment window open?** Chose: by itself, as part of the action (or the
   deal) that comes before it; there is never a visible "turn" position before the window.
   Sure: 75%. Other reading: a separate recorded "open window" step (§8 does say that openings
   are "recorded", which may mean only a log row).
3. **R.8.6: in which order do seats answer an environment window?** Chose: any order; the order
   has no effect. Sure: 85%. Other reading: a fixed order (seat 0 to 5, or priority order), others refused.
4. **R.4.3: may a seat answer twice, changing or withdrawing its declaration?** Chose: no, in both
   ways of playing; a second answer is refused. Why: "responded". Sure: 85%. Other reading: the last
   declaration replaces the earlier one.
5. **R.8.3: is there a "pass" in a website window?** Chose: no; seats declare or do nothing.
   Why: the text only speaks of presses. Sure: 60%. Other reading: the program accepts a pass in any
   window; "windows closed whoever has answered" (§12) hints at one engine for both.
6. **R.8.3: does a website window close early once all six have declared?** Chose: no, it lasts its
   second and only the clock closes it. Sure: 80%. Other reading: closes on the sixth answer, as in the environment.
7. **R.4.2, R.4.6: which sets may be declared?** Chose: any set still in play, whatever the
   declarer holds, and also one already declared by others in this window (I do not say it was
   taken). Sure: 95%. Other reading: only sets not yet declared.
8. **R.4.2, R.8.1: does the environment window stop early when the highest-priority seat declares?**
   Chose: no, all six answer. Sure: 90%. Other reading: stops as soon as the outcome is certain.
9. **R.4.2: "after every event" against "after a call, the choice is made first".** Chose: no
   window between a call and the after-call choice; one window after the choice. So a call plus a
   choice, two events, give one window. Sure: 95%. Other reading: one window per event.
10. **R.4.2: does a call made on a turn in the environment count as a window?** Chose: no.
    "Proceeds directly to assignment". Sure: 93%. Other reading: counts one.
11. **R.4.2: may the current player who passed (or everyone who passed) still call on the turn?**
    Chose: yes, the current player may. Sure: 97%.
12. **R.4.3, R.8.3: on the website, is there a direct `Call` on a turn?** Chose: no; the current
    player presses like everybody else, and I write it as a `declare`. Sure: 85%. Other reading: the
    engine accepts both, the website using only the press.
13. **R.8.1: when is the number of opened windows increased?** Chose: when the window opens, so
    while window number i is open the count shows i+1. Sure: 75%. Other reading: the program's
    counter still shows i until the window has closed. (Orders are the same either way.)

## B. Run-out

14. **R.6.2: when does run-out begin?** Chose: at once, after the ask or call that empties a team;
    no declaration window opens first, although R.4.2 says one opens "after every event".
    Sure: 90%. Other reading: one more ordinary window, or run-out only after the next turn.
15. **R.6.2, §7: can the selected caller be a member without cards?** Chose: yes, the first
    *member of the team* in priority order. "First seat of the team holding cards" can be read
    as "first seat holding cards", but R.6.2 is clear enough and R.6.1 lets such players call.
    Sure: 85%. Other reading: skip members without cards.
16. **R.6.2: when is the run-out selection counted as a window?** Chose: when the caller is
    selected, that is, as soon as run-out begins and again right after each run-out call that does not end
    the game. Sure: 75%. Other reading: when the caller names the set (the count shows one less until then).
17. **R.6.2: two steps or one?** Chose: two, naming the set (`call`), then assigning. The
    `runout` and `assign` phases (§10) point there. Sure: 90%. Other reading: one combined action.
18. **§10 `current`: whose turn is it in run-out?** Chose: the selected caller's. The text
    says R.6.1 "a player with no cards takes no turns", which conflicts if that caller has none, and nothing
    says that the turn moves. Sure: 60%. Other reading: `current` keeps its last value from before run-out.
19. **R.6.2 against R.5.1: is there no choice in run-out even if the call was wrong and the empty team scored?**
    Chose: right, no choice at all. Sure: 95%.
20. **R.4.2, R.6.2: the call that empties a team, when it was made in the ordinary game.** Chose: no
    choice after it, so no choice event either; run-out begins. Sure: 92%. Other reading: the scoring team, if it
    is the one with cards, still chooses.
21. **R.6.2, R.8.4: what if the run-out caller does not name a set in time?** The text gives only
    the 30 seconds for assigning. Chose: nothing in the position changes (as for a turn that runs
    out, see 31). Sure: 65%. Other reading: naming and assigning share the 30 seconds and running out makes
    it a wrong call (but then no set would be named to score).

## C. After a call

22. **R.5.1: is the choice still made when only one player holds cards?** Chose: yes, by the
    caller or a vote, as an ordinary numbered event. Why: R.9 "every call is followed by a choice"; the
    tie-break vectors contain a single seat. Sure: 85%. Other reading: made automatically.
23. **R.5.2: when does a vote end?** Chose: as soon as all three members have voted, in both ways of
    playing; on the website the 15 seconds can end it before. Sure: 88%. Other reading: the website always
    waits the full 15 seconds; or a vote ends when two votes agree.
24. **R.5.2: may a vote be changed?** Chose: no. Sure: 80%. Other reading: last vote counts (website).
25. **R.5.2: who wins the vote?** The text never says; only what a tie does. Chose: most votes
    wins; "the tied seats" are those that share the highest number. Sure: 97%.
26. **R.5.2: what may be voted for or chosen?** Chose: only members of the scoring team who hold
    cards after the six cards have left; oneself is allowed. Other votes are refused, not
    ignored. Sure: 95%.
27. **R.5.2: does a caller without cards still choose?** Chose: yes. The text says it for voters
    only. Sure: 93%.
28. **R.5.2, §8: is a choice made by the seed a numbered event?** Chose: yes. Sure: 93%.
29. **R.4.3, R.4.4: a call whose time ran out.** Chose: treated in every way as an incorrect call: numbered
    event, set to the other team, six cards leave play, other team votes (or run-out, or the end). Sure: 95%.
30. **§10 `current`: whose turn is it during a window, an assignment, a choice or a vote?** Chose: still the
    player whose turn it was before the call, until the choice is made; nobody once the game is over.
    The words "null once the game is over" suggest that it is never null earlier. Sure: 80%.
    Other reading: the caller during assignment, or none.

## D. Clocks, end of the game, the rest

31. **R.8.4: a turn that runs out.** Chose: no action for it. It hands the seat to a bot, which
    changes who decides but nothing in the position (cards, turn, counts). `timeout` is refused at that
    stage. Sure: 75% that nothing in the project's position changes. Other reading: the handover is part of the game's actions.
32. **R.8.2: what exactly happens at 1,000 asks?** Chose: the 1,000th ask is carried out (card moves,
    event numbered, turn irrelevant) and the game is over at once, with no window opened. Sure: 88%.
    Other reading: the game goes on until somebody tries the 1,001st ask, so a last call is still possible.
33. **R.8.2 with R.6.2: the 1,000th ask also empties a team.** Chose: unfinished; no run-out. Sure: 75%.
    Other reading: run-out goes ahead and the game finishes, as "asking ends" anyway.
34. **R.7.2: what happens to cards left in hands, and the turn, at the end?** Chose: the hands stay as they
    are and it is nobody's turn. The winner is recorded only for finished games. Sure: 88%. Other
    reading: hands are emptied.

## E. Added while coding and checking

35. **R.4.6: may a caller assign a card he holds himself to a teammate, or one he knows is elsewhere?**
    Chose: yes; it is valid and merely wrong. Sure: 95%. Other reading: refused.
36. **R.6.2, R.8.3: on the website, does the selected run-out caller "press Call"?** The text rejects
    presses in run-out, "only the selected caller may call". Chose: he uses the plain `call`, which
    opens no window. Sure: 88%. Other reading: his action has the same name as a press.
37. **R.8.3: an ask while a website window is open is "discarded".** Chose: the same as a refusal;
    the position does not change and the ask is not kept for later. Sure: 95%.
38. **R.8.2: do failed asks count towards 1,000?** Chose: yes, every accepted ask. Sure: 98%.
39. **R.4.1, §9: the order of the six names in an assignment.** Chose: the set's cards in ascending
    number ("the set's first card most significant"). Sure: 95%.
40. **R.8.1, §7: is the priority stream's index the same counter on the website, run-out included?** Chose: one
    counter of presses that opened a window plus run-out selections. A press inside an open window, and a rejected
    press, do not count. Sure: 93%.
41. **R.5.2: a vote that ends on the clock with some votes cast.** Chose: the cast votes are counted as
    usual, so one single vote decides. Sure: 95%. Other reading: needs a majority of the team.
42. **R.3.1, R.9: a current player with cards but no legal ask, on the website.** Chose: no special
    handling; the position waits for somebody to press. Sure: 90%.
43. **R.7.1, R.6.2: may the team without cards win during run-out, through the other team's wrong calls?**
    Chose: yes, it follows from R.4.4. Sure: 97%.

## F. Could not be implemented from these documents

* The bots: B1's policy (R.8.4) is not described, nor what draws it takes from `bot_policy`; the
  percentile delay table (R.8.8) has no numbers here. Outside the task in any case. That a bot does
  not declare in another player's window is a rule for the bot, not for the game; I did not enforce it.
* The seat handover (R.8.4): no action for it, see 21 and 31.
* `state_hash` (`fish-state-v1`), so golden games and the replay digest cannot be reproduced: the
  "fixed keys" are not listed.
* `fish-actions-v1`: the type names are partly guessable from §9 (Ask, Call, Declare, Pass, Assign,
  Choose, Vote), but neither the field names nor the names of the clock's actions (window closed, time
  ran out) are given anywhere. A game record of the project therefore cannot be read from the text.

## G. Things in the documents that look wrong, missing or at odds

* **How is the way of playing recorded?** §8 says that the seed and the actions reproduce every state,
  through `new_game(seed)`, and lists a record's keys; none says environment or website. But the two
  differ after the deal already (a window is open or not). Either the record is incomplete, or
  windows are opened by recorded actions that the documents do not mention (see 1 and 2).
* **R.4.2** says a window opens "after every event", then that none opens between a call and its choice,
  and does not mention that none opens when run-out begins or the game ends. **R.8.1** repeats "after every event".
* **R.6.1** "a player with no cards takes no turns" and **R.9** "the turn should never fall to a player
  without cards", against **R.6.2**, which may select a caller without cards. This did happen in my random
  games. It is a conflict only if the selected caller counts as having the turn.
* **R.8.4** gives the current player 60 seconds, and **R.6.2** the run-out caller 30 seconds to assign; no
  limit is given for naming the set in run-out.
* **R.9** "a player with cards always has a valid call available, so the current player can always act":
  on the website a call on one's turn is only a press, and somebody else's may proceed. Not an error, but the
  sentence describes the environment.
* **R.4.2** "proceeds directly to the 30-second assignment step (untimed in the environment)" is about the
  environment only, so the 30 seconds never apply there.
* **§5** says that rng_v1.json holds 223 values. I count 222: 60 outputs, 12 first outputs, 140 `below`
  results, 10 shuffles. (Adding the algorithm name makes 223.) It also says "the first output of every
  stream name"; the stream `cohort` of §2 is not in it (six names of seven).
* Otherwise nothing that R.9 says was contradicted by the random games: at most nine calls, 54 cards
  always, the turn always with a player holding cards outside run-out, and always something to do.
  "No legal ask" does occur, when the current player holds only whole sets.
