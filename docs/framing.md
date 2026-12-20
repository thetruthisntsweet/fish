# Framing: which game Fish is

What the paper's results mean in game theory's terms (GT1). Nothing here is a new result and
nothing changes what is registered: RQ3's measure, its gate G1 and RQ1's metric stay as they
are. It gives the paper's introduction and discussion precise words for what RQ3 measures.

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

## References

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
