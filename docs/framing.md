# Framing: which game Fish is, and what a gain in bits buys

What the paper's headline numbers mean. Part 1 (GT1, §1–§3) says which game Fish is in game
theory's terms, so RQ3's cross-play gap has a precise meaning. Part 2 (N1, §4–§5) translates
RQ1's gain in bits per card into how much more often a card's holder can be named correctly,
and says what can and cannot check the assumption that takes. Nothing here changes what is
registered: RQ3's measure, its gate G1 and RQ1's metric stay as they are.

## 1. Which game Fish is

- **Two teams, zero-sum.** Six players sit in two teams of three (R.1.1). A team wins when it
  claims five sets (R.7.1), and the environment pays +1 to every member of the winning team and
  −1 to every member of the other; an unfinished game pays 0 to all (R.8.2). Payoffs are equal
  within a team and opposite across the teams: a two-team zero-sum game.
- **Extensive form, with chance and imperfect information.** The deal is a chance move (R.1.4),
  after which play is a sequence of asks, calls and after-call choices (R.3 to R.5). Each player
  sees only its own hand (R.2.1) and what is public: hand sizes, the score and each event as it
  happens (R.2.2, R.2.5), and how long each player takes to act (R.2.6).
- **No private channel within a team.** Teammates never see each other's hands, and everything a
  player does is seen by everyone, opponents included. Participants also agree not to
  communicate outside the game. Whatever a team signals, it signals through public actions and
  their timing, in front of the team it is signalling against. That is the setting the
  benchmark is named for.
- **A team is not one player.** Each teammate acts on its own information. So Fish is not a
  two-player zero-sum game between the teams, and von Neumann's minimax theorem need not hold
  for it. In two-team zero-sum games whose members randomise independently, the value can depend
  on which team commits to its strategy first: Schulman and Vazirani (2019) call the difference
  the duality gap, show that for every team size above one some games have a positive gap, and
  find how large it can be.

## 2. The solution concepts

Three ways a team can play, from least to most coordination, all defined for a team facing an
adversary (Celli and Gatti, 2018, who order their values the same way):

- **No coordination: the team-maxmin equilibrium** (von Stengel and Koller, 1997). Teammates
  share a payoff but randomise independently, and the team plays the product strategy that
  maximises its guaranteed payoff. Any such strategy is part of a Nash equilibrium, the one best
  for the team, and every team-maxmin equilibrium gives the team the same value. In generic games
  the strategy is unique too; Fish is not generic in that sense (§3).
- **Coordination before play: TMECor** (Celli and Gatti, 2018; Farina, Celli, Gatti and
  Sandholm, 2018). Before play the team agrees on a lottery over joint plans, a correlation
  device draws one, and each member follows its part, with no communication during play beyond
  public actions. Farina et al. model such a team as a single player with imperfect recall,
  since its members see different parts of the play. Agreeing in advance lets a team make its
  public moves carry private information, which is how a convention works.
- **Communication during play: TMECom.** A mediator hears each member's private information and
  recommends actions. Fish rules this out (§1), so it is only the upper end of the scale.

**Team against team.** If each team may coordinate before play, each team's strategy is a
lottery over its finitely many joint pure plans. The game between the teams is then a finite
two-player zero-sum game in normal form, and von Neumann's minimax theorem gives it a value. The
duality gap of §1 is what independent randomisation can cost relative to that.

## 3. What RQ3 measures

RQ3's cross-play gap is a self-play team's win rate with its own kind minus its win rate when
one or two of its seats are filled by B1, B2, B3 or people, against the same opponents
(Research Questions §4). In §2's terms:

- **A self-play team plays one coordinated plan.** Trained together, its seats have agreed, in
  effect, on one joint plan: something like one draw of a TMECor's device, reached by training
  rather than computed. Nothing makes that plan unique: relabelling a good plan by any of the
  symmetries below gives an equally good one, so good plans come in families, and different
  training runs land on different members of them.
- **A mixed team plays no coordinated plan.** A seat filled by another agent or a person plays
  its own plan, so the team plays a product of parts of different plans. Its public moves no
  longer mean to the newcomer what they mean to the rest.
- **So the gap is an equilibrium-selection problem inside a team**, not a gap in skill: two
  equally good self-play teams can each lose when their seats are mixed. It measures how much a
  team's results rest on an agreement its partners were not party to.
- **Where the conventions come from.** Many of Fish's labels are interchangeable: A1 found that
  any shuffle of the sets and of the cards within each is an exact symmetry of the rules, and
  so are 18 seat maps over random deals ([symmetry.md](symmetry.md)). A convention that uses the
  labels, say asking for a set's lowest card to signal its highest, has equivalent versions
  under every such map, and independently trained teams have no reason to pick the same one.
  This is the zero-shot coordination problem (Hu, Lerer, Peysakhovich and Foerster, 2020): agents
  trained in self-play settle on conventions that fail with partners they were not trained
  with, and the performance of agents from independent runs paired together is the cross-play
  that RQ3's gap is named after. Their remedy, other-play, trains against a game's known
  symmetries, which for Fish are A1's maps.
- **People.** In solo matchmaking, people paired with strangers cannot agree on a plan before
  play. Whatever coordination they show comes from conventions they bring with them. A gap
  between people's own teams and teams with a bot in them is a measure of how far those
  conventions are shared.

These are interpretations, worded as such in the paper; none is a theorem about Fish.

## 4. What a gain in bits buys (N1)

For one card at one decision point, let p be the stronger model's belief about who holds it
(B3's in RQ1) and q the weaker's (B2's), and g the gain of p over q in bits.

- **The assumption.** p is the true distribution of the card's holder given p's inputs, and
  those inputs include everything q uses (for B3 and B2: the public history and the observer's
  hand). Then, given both beliefs, the holder is distributed as p says, and p's expected gain
  over q, the average of log₂(p / q) at the true holder, is exactly KL(p ‖ q). Calibration in
  RQ1's sense, over bins of p's probabilities alone, is not enough for this: the gain depends on
  q too.
- **Pinsker.** With the divergence in nats, g ln 2, the total variation between p and q is at
  most √(g ln 2 / 2).
- **Naming the holder.** Name the likeliest seat a under p, or b under q. Under p, the chance of
  being right differs by p(a) − p(b) = [p(a) − q(a)] + [q(a) − q(b)] + [q(b) − p(b)]. The middle
  term is at most 0, since b is q's likeliest, and each of the others is at most the total
  variation. So the gain can change the chance of naming the holder right by at most

  ```math
  2\sqrt{\frac{g \ln 2}{2}} = \sqrt{2 g \ln 2},
  ```

  0.12 for g = 0.01 bits and 0.26 for g = 0.05. The factor 2 cannot be improved: with p certain
  of a and q split 0.49 to a, 0.51 to b, the change is 1 and the total variation 0.51.
- **Averaged over cards.** The square root is concave, so by Jensen's inequality the bound holds
  for the average change over cards with g the average gain.
- **One card only.** A call is about six cards at once. Per-card gains do not bound a joint
  distribution, and B3 gives none, so questions about whole calls are P1's.

The bound is a ceiling, not a prediction: a gain of g can buy at most this much, and may buy
much less.

## 5. Checking the assumption, and its limit

The obvious check: the average KL(p ‖ q), computed from the two beliefs alone, should match
the measured gain, computed against the true holders, up to sampling error. If they clearly
differ, the assumption has failed and the bound cannot be relied on. `fish_research.n1` makes
the check for any two beliefs, on exactly the cards RQ1 scores ([l1.md](l1.md) §5). With L1 as
p and the floor as q, over 40 B0 games (seeds 1,000,000 on, 302,065 scored cards):

| | |
| --- | --- |
| Measured gain of L1 over the floor | 0.04132 bits per card |
| Average KL(L1 ‖ floor) | 0.04132 bits per card |
| Holder named right from L1 / from the floor | 30.2% / 24.1% |
| The difference, against the bound √(2 g ln 2) | 6.1 points, against 23.9 |

The check passes, but it proves nothing here, because of an identity.

**The identity.** Take any p of the form a(c) · b(s) on the entries Layer 1 allows that gives
every seat its hand size, as L1 does, and a q of the same kind of form: log q(c, s) a term in
the card plus a term in the seat on the allowed entries, as the floor's 1 / (number of possible
holders) is. At one decision point, sum log₂(p / q) over the cards. Every term is then a card
term plus a seat term. A card term is the same at the true holder as averaged over p. The seat
terms add up, at the true holders, to Σ_s n_s times seat s's term, since the truth gives seat s
exactly n_s cards; and averaged over p they add up to the same, since p gives seat s exactly n_s
too. So the summed measured gain equals the summed KL(p ‖ q) exactly, at every decision point,
whether or not p is the truth. In
the 40 games the two totals differ by 4 × 10⁻⁶ bits over 302,065 cards, which is rounding. The
other way round, the floor against L1, there is no such identity: its gain is a loss while its
KL is positive.

**What follows.** For L1 against the floor the check passes by construction. Neither B3, a
trained network, nor B2, which counts whole deals, is of this form, so for B3 against B2 the
check is not an identity. But the lesson
stands: a match is necessary, not sufficient. The check can refute the assumption, never
confirm it, and the paper says so, with L1 as the example. When B3 exists (T5.5),
`fish_research.n1.check_game` runs on B3 and B2 for T6.4.

## References

- Cover, T. M. and Thomas, J. A. (2006). *Elements of Information Theory*, 2nd edition. Wiley.
  Chapter 11 (Pinsker's inequality).
- Celli, A. and Gatti, N. (2018). Computational results for extensive-form adversarial team
  games. *Proceedings of the AAAI Conference on Artificial Intelligence* 32(1).
- Farina, G., Celli, A., Gatti, N. and Sandholm, T. (2018). Ex ante coordination and collusion
  in zero-sum multi-player extensive-form games. *Advances in Neural Information Processing
  Systems* 31 (NeurIPS 2018).
- Hu, H., Lerer, A., Peysakhovich, A. and Foerster, J. (2020). "Other-play" for zero-shot
  coordination. *Proceedings of the 37th International Conference on Machine Learning*, PMLR
  119: 4399–4410.
- Schulman, L. J. and Vazirani, U. V. (2019). The duality gap for two-team zero-sum games.
  *Games and Economic Behavior* 115: 336–345.
- von Stengel, B. and Koller, D. (1997). Team-maxmin equilibria. *Games and Economic Behavior*
  21(1–2): 309–321.
