//! What a team can win from every history, and a plan that wins it.
//!
//! Teams of up to three. A smaller team is given empty places, each with one type that never
//! moves, so that every table has three sides.

use crate::game::{End, Game, Link, Node};
use rayon::prelude::*;
use std::collections::{BTreeMap, HashMap};

const NEVER: f64 = f64::NEG_INFINITY;

/// A number for each of the team's three places: a set of types as bits, or the side of a table.
type Three = [usize; 3];

/// An end that leaves the team nothing to decide. For each of its types here, the place of what it
/// is worth, or the last place, which holds 0, if those types cannot get there.
struct Finish {
    chance: f64,
    cells: Vec<u32>,
}

/// A history beyond which the team may still decide. `place[p]`: which place player p has there.
/// `becomes[p]`: for each set of its types that is tabulated here, the row there. `types[p]`: for
/// each of its types, the type there, if it can have got there.
struct Onward {
    child: usize,
    chance: f64,
    place: Three,
    becomes: [Vec<u32>; 3],
    types: [Vec<i32>; 3],
}

struct Way {
    /// The mover's types that may go this way.
    legal: usize,
    /// Whether every type must rank it the same.
    ranked: bool,
    finishes: Vec<Finish>,
    onward: Vec<Onward>,
}

struct Guess {
    right: f64,
    wrong: f64,
    /// Where the team's own cells for this end start.
    first: usize,
    players: usize,
}

struct Place {
    types: Three,
    /// The sides of the table of values: every set of a player who has moved before, and only the
    /// whole of one who has not.
    sides: Three,
    /// The same, with every set of the one to move too.
    wide: Three,
    mover: Option<usize>,
    ways: Vec<Way>,
    guess: Option<Guess>,
}

pub struct Team {
    pub cells: usize,
    /// None for an end where the team has nothing to decide.
    places: Vec<Option<Place>>,
    /// The histories to work out, those that need none of the others first.
    levels: Vec<Vec<usize>>,
}

fn whole(types: usize) -> usize {
    (1 << types) - 1
}

fn size(sides: Three) -> usize {
    sides.iter().product()
}

/// A set of types, as it is beyond a link.
fn moved(types: &[i32], set: usize) -> usize {
    let there = |(t, &to): (usize, &i32)| {
        if set >> t & 1 == 1 && to >= 0 {
            1 << to
        } else {
            0
        }
    };
    types.iter().enumerate().map(there).sum()
}

fn each(sides: Three) -> impl Iterator<Item = Three> {
    let [a, b, c] = sides;
    (0..a).flat_map(move |i| (0..b).flat_map(move |j| (0..c).map(move |k| [i, j, k])))
}

/// From a number for each type to the total for each set of types, on every side of the table. A
/// side of length 1 has the total for the whole, and one as long as before is left as it is.
fn by_set(own: &[f64], types: Three, sides: Three) -> Vec<f64> {
    let mut table = own.to_vec();
    let mut now = types;
    for side in 0..3 {
        let before: usize = now[..side].iter().product();
        let after: usize = now[side + 1..].iter().product();
        let (k, size) = (now[side], sides[side]);
        if size == k {
            continue;
        }
        let mut out = vec![0.0; before * size * after];
        for b in 0..before {
            let (from, to) = (&table[b * k * after..], &mut out[b * size * after..]);
            for t in 0..k {
                let row = &from[t * after..][..after];
                if size == 1 {
                    to.iter_mut().zip(row).for_each(|(o, x)| *o += x);
                    continue;
                }
                // The sets with t as their highest: those of the types below it, and t.
                let half = after << t;
                let (low, high) = to[..2 * half].split_at_mut(half);
                for (h, l) in high.chunks_exact_mut(after).zip(low.chunks_exact(after)) {
                    h.iter_mut()
                        .zip(l)
                        .zip(row)
                        .for_each(|((h, l), x)| *h = l + x);
                }
            }
        }
        table = out;
        now[side] = size;
    }
    table
}

/// The table with one side taken out and put first, or, with `back`, put back where it was.
fn turned(table: Vec<f64>, sides: Three, first: usize, back: bool) -> Vec<f64> {
    if first == 0 {
        return table;
    }
    let before: usize = sides[..first].iter().product();
    let after: usize = sides[first + 1..].iter().product();
    let mut out = vec![0.0; table.len()];
    for b in 0..before {
        for s in 0..sides[first] {
            let (there, here) = ((s * before + b) * after, (b * sides[first] + s) * after);
            let (from, to) = if back { (there, here) } else { (here, there) };
            out[to..][..after].copy_from_slice(&table[from..][..after]);
        }
    }
    out
}

/// What each option is worth to each set of the mover's types, as `rest` numbers for each set.
struct Offer {
    gain: Vec<f64>,
    legal: usize,
}

/// One order of the ranked options for all types: each type takes the first that is legal for it.
/// For each set of types still to be served, what the best order is worth to each set of types, and
/// which option is best next.
struct Orders {
    best: HashMap<usize, (Vec<f64>, Vec<usize>)>,
}

impl Orders {
    fn new(ranked: &[Offer], room: usize, sets: usize, rest: usize) -> Orders {
        let mut orders = Orders {
            best: HashMap::new(),
        };
        orders.best.insert(0, (vec![0.0; sets * rest], vec![]));
        orders.serve(ranked, room, sets, rest);
        orders
    }

    fn serve(&mut self, ranked: &[Offer], room: usize, sets: usize, rest: usize) {
        if self.best.contains_key(&room) {
            return;
        }
        let mut best = vec![NEVER; sets * rest];
        let mut next = vec![usize::MAX; sets * rest];
        for (j, option) in ranked
            .iter()
            .enumerate()
            .filter(|(_, o)| o.legal & room != 0)
        {
            self.serve(ranked, room & !option.legal, sets, rest);
            let later = &self.best[&(room & !option.legal)].0;
            for set in 0..sets {
                let taken = set & room & option.legal;
                for r in 0..rest {
                    let worth = option.gain[taken * rest + r] + later[set * rest + r];
                    if worth > best[set * rest + r] {
                        best[set * rest + r] = worth;
                        next[set * rest + r] = j;
                    }
                }
            }
        }
        self.best.insert(room, (best, next));
    }
}

/// The best total for each set of types, sharing them among the options added so far.
struct Shared {
    best: Vec<f64>,
    /// The types that can take one of those options.
    seen: usize,
    rest: usize,
}

impl Shared {
    /// With no options, only the empty set is served.
    fn none(sets: usize, rest: usize) -> Shared {
        let mut best = vec![NEVER; sets * rest];
        best[..rest].fill(0.0);
        Shared {
            best,
            seen: 0,
            rest,
        }
    }

    /// One more option, for the sets of types within `all`.
    fn add(&mut self, option: &Offer, all: usize) {
        let rest = self.rest;
        // From the largest set down, so that the smaller ones are still without this option.
        let mut set = all & (self.seen | option.legal);
        let every = set;
        while set != 0 {
            let must = set & !self.seen; // nothing else will do for these
            let may = set & self.seen & option.legal;
            let (smaller, here) = self.best.split_at_mut(set * rest);
            let here = &mut here[..rest];
            let mut part = may;
            loop {
                let taken = must | part;
                if taken == 0 {
                    break;
                }
                let without = &smaller[(set ^ taken) * rest..][..rest];
                let gain = &option.gain[taken * rest..][..rest];
                here.iter_mut()
                    .zip(without)
                    .zip(gain)
                    .for_each(|((h, w), g)| *h = h.max(w + g));
                if part == 0 {
                    break;
                }
                part = (part - 1) & may;
            }
            set = (set - 1) & every;
        }
        self.seen |= option.legal;
    }

    /// A last step, in which each type may instead take what it can earn `alone`.
    fn finish(&mut self, alone: &[f64], all: usize) {
        let rest = self.rest;
        for (t, row) in alone
            .chunks_exact(rest)
            .enumerate()
            .filter(|(t, _)| all >> t & 1 == 1)
        {
            for set in (0..=all)
                .rev()
                .filter(|set| set >> t & 1 == 1 && set & !all == 0)
            {
                let (smaller, here) = self.best.split_at_mut(set * rest);
                let without = &smaller[(set ^ 1 << t) * rest..][..rest];
                let here = here[..rest].iter_mut();
                here.zip(without)
                    .zip(row)
                    .for_each(|((h, w), a)| *h = h.max(w + a));
            }
        }
    }
}

/// Which of the types `left` should take an option, the others being worth what `before` says.
fn takers(before: &[f64], gain: impl Fn(usize) -> f64, left: usize, legal: usize) -> usize {
    let room = left & legal;
    let (mut best, mut pick, mut part) = (NEVER, 0, room);
    loop {
        let worth = before[left ^ part] + gain(part);
        if worth > best {
            (best, pick) = (worth, part);
        }
        if part == 0 {
            return pick;
        }
        part = (part - 1) & room;
    }
}

impl Place {
    /// What the ends one way are worth to each of the team's types.
    fn finish(&self, way: &Way, faced: &[f64]) -> Vec<f64> {
        let mut own = vec![0.0; size(self.types)];
        for end in &way.finishes {
            for (o, &cell) in own.iter_mut().zip(&end.cells) {
                *o += end.chance * faced[cell as usize];
            }
        }
        own
    }

    /// What going one way is worth, for every set of types of each player.
    fn worth(&self, team: &Team, way: &Way, faced: &[f64], values: &[Vec<f64>]) -> Vec<f64> {
        let mut out = if way.finishes.is_empty() {
            vec![0.0; size(self.wide)]
        } else {
            by_set(&self.finish(way, faced), self.types, self.wide)
        };
        for link in &way.onward {
            let there = team.places[link.child].as_ref().unwrap().sides;
            let step = [there[1] * there[2], there[2], 1];
            let beyond = &values[link.child];
            let [x, y, z]: [Vec<usize>; 3] = std::array::from_fn(|p| {
                link.becomes[p]
                    .iter()
                    .map(|&row| row as usize * step[link.place[p]])
                    .collect()
            });
            let mut to = out.iter_mut();
            for i in &x {
                for j in &y {
                    for k in &z {
                        *to.next().unwrap() += link.chance * beyond[i + j + k];
                    }
                }
            }
        }
        out
    }

    /// The most the team can win from here, for every set of types of each player.
    fn value(&self, team: &Team, faced: &[f64], values: &[Vec<f64>]) -> Vec<f64> {
        if let Some(guess) = &self.guess {
            return self.guessed(guess, faced);
        }
        let Some(mover) = self.mover else {
            return self.worth(team, &self.ways[0], faced, values);
        };
        let sets = self.wide[mover];
        let rest = size(self.wide) / sets;
        let mut shared = Shared::none(sets, rest);
        let mut ranked = vec![];
        // An option that ends the game is worth to a set what it is worth to each type in it, so
        // each type can take the best of those by itself.
        let mut alone = vec![NEVER; self.types[mover] * rest];
        let mut by_type = self.wide;
        by_type[mover] = self.types[mover];
        for way in &self.ways {
            if way.onward.is_empty() && !way.ranked {
                let gain = by_set(&self.finish(way, faced), self.types, by_type);
                let gain = turned(gain, by_type, mover, false);
                for t in (0..self.types[mover]).filter(|t| way.legal >> t & 1 == 1) {
                    let row = &gain[t * rest..][..rest];
                    alone[t * rest..][..rest]
                        .iter_mut()
                        .zip(row)
                        .for_each(|(a, g)| *a = a.max(*g));
                }
                continue;
            }
            let gain = turned(
                self.worth(team, way, faced, values),
                self.wide,
                mover,
                false,
            );
            let option = Offer {
                gain,
                legal: way.legal,
            };
            if way.ranked {
                ranked.push(option);
            } else {
                shared.add(&option, sets - 1);
            }
        }
        if !ranked.is_empty() {
            let legal = ranked.iter().fold(0, |all, o| all | o.legal);
            let mut orders = Orders::new(&ranked, legal, sets, rest);
            let gain = orders.best.remove(&legal).unwrap().0;
            shared.add(&Offer { gain, legal }, sets - 1);
        }
        shared.finish(&alone, sets - 1);
        let mut best = shared.best;
        if self.sides[mover] == 1 {
            return best.split_off((sets - 1) * rest);
        }
        turned(best, self.wide, mover, true)
    }

    /// The last guess. Whoever makes it, each player as likely, knows its own type and which types
    /// the plan has kept, and names the likeliest types of the others.
    fn guessed(&self, guess: &Guess, faced: &[f64]) -> Vec<f64> {
        let own = &faced[guess.first..];
        let row = |sets: Three| {
            let mut total = 0.0;
            self.guesses(own, sets, guess.players, |sum, top, _, _| {
                total += guess.right * top + guess.wrong * (sum - top);
            });
            total / guess.players as f64
        };
        each(self.sides).map(|at| row(self.sets(at))).collect()
    }

    /// For each player that may guess and each type it may have: the total of `own` over the types
    /// its teammates may have, the largest of them, and where that is.
    fn guesses(
        &self,
        own: &[f64],
        sets: Three,
        players: usize,
        mut tell: impl FnMut(f64, f64, usize, Three),
    ) {
        for p in 0..players {
            for t in (0..self.types[p]).filter(|t| sets[p] >> t & 1 == 1) {
                let mut only = sets;
                only[p] = 1 << t;
                // If nothing is worth naming, name everyone's first type.
                let first: usize = self.types[p + 1..].iter().product::<usize>() * t;
                let (mut sum, mut top, mut which) = (0.0, 0.0, first);
                self.within(only, |at| {
                    sum += own[at];
                    if own[at] > top {
                        (top, which) = (own[at], at);
                    }
                });
                tell(sum, top, which, only);
            }
        }
    }

    /// Every way for the players to have types in these sets, by its place in a table of types.
    fn within(&self, sets: Three, mut tell: impl FnMut(usize)) {
        let [a, b, c] = self.types;
        for i in (0..a).filter(|t| sets[0] >> t & 1 == 1) {
            for j in (0..b).filter(|t| sets[1] >> t & 1 == 1) {
                for k in (0..c).filter(|t| sets[2] >> t & 1 == 1) {
                    tell((i * b + j) * c + k);
                }
            }
        }
    }

    /// The sets of types that a row of the table of values is for.
    fn sets(&self, at: Three) -> Three {
        std::array::from_fn(|p| {
            if self.sides[p] == 1 {
                whole(self.types[p])
            } else {
                at[p]
            }
        })
    }

    /// How the mover's types, `state[mover]`, best share the options when the team's sets of types
    /// are `state`: for each option, the types that take it.
    fn choose(
        &self,
        team: &Team,
        state: Three,
        own: &[Vec<f64>],
        values: &[Vec<f64>],
    ) -> Vec<usize> {
        let mover = self.mover.unwrap();
        let k = self.types[mover];
        let sets = 1 << k;
        let gain = |way: &Way, own: &[f64]| {
            let mut each = vec![0.0; k];
            let after: usize = self.types[mover + 1..].iter().product();
            self.within(state, |at| each[at / after % k] += own[at]);
            let mut gain = vec![0.0; sets];
            for set in 1..sets {
                let low = set.trailing_zeros() as usize;
                gain[set] = gain[set & (set - 1)] + each[low];
            }
            for link in &way.onward {
                let there = team.places[link.child].as_ref().unwrap().sides;
                for (set, gain) in gain.iter_mut().enumerate().skip(1) {
                    let mut at = [0; 3];
                    for p in 0..3 {
                        let from = if p == mover { set } else { state[p] };
                        if there[link.place[p]] > 1 {
                            at[link.place[p]] = moved(&link.types[p], from);
                        }
                    }
                    let row = (at[0] * there[1] + at[1]) * there[2] + at[2];
                    *gain += link.chance * values[link.child][row];
                }
            }
            gain
        };
        let mut taken = vec![0; self.ways.len()];
        let (mut open, mut which, mut ranked, mut ranks) = (vec![], vec![], vec![], vec![]);
        // What each type can earn by an option that ends the game, and by which.
        let mut alone = vec![(NEVER, 0); k];
        for (j, (way, own)) in self.ways.iter().zip(own).enumerate() {
            let option = Offer {
                gain: gain(way, own),
                legal: way.legal,
            };
            if way.ranked {
                ranked.push(option);
                ranks.push(j);
            } else if way.onward.is_empty() {
                for (t, best) in alone.iter_mut().enumerate() {
                    if way.legal >> t & 1 == 1 && option.gain[1 << t] > best.0 {
                        *best = (option.gain[1 << t], j);
                    }
                }
            } else {
                open.push(option);
                which.push(j);
            }
        }
        let legal = ranked.iter().fold(0, |all, o| all | o.legal);
        let orders = Orders::new(&ranked, legal, sets, 1);
        if !ranked.is_empty() {
            open.push(Offer {
                gain: orders.best[&legal].0.clone(),
                legal,
            });
        }
        // The best for each set with the first options, the first two, and so on.
        let mut left = state[mover];
        let mut shared = Shared::none(sets, 1);
        let mut steps = vec![shared.best.clone()];
        for option in &open {
            shared.add(option, left);
            steps.push(shared.best.clone());
        }
        // And back. First the types that do best to end the game.
        let earned = |set: usize| -> f64 {
            (0..k)
                .filter(|t| set >> t & 1 == 1)
                .map(|t| alone[t].0)
                .sum()
        };
        let pick = takers(steps.last().unwrap(), earned, left, whole(k));
        for t in (0..k).filter(|t| pick >> t & 1 == 1) {
            taken[alone[t].1] |= 1 << t;
        }
        left ^= pick;
        // Then those that must have taken the last option, then the one before.
        for (j, option) in open.iter().enumerate().rev() {
            let pick = takers(&steps[j], |set| option.gain[set], left, option.legal);
            left ^= pick;
            if j < which.len() {
                taken[which[j]] = pick;
                continue;
            }
            let mut room = legal;
            while room != 0 {
                let next = orders.best[&room].1[pick];
                taken[ranks[next]] = pick & room & ranked[next].legal;
                room &= !ranked[next].legal;
            }
        }
        assert_eq!(left, 0, "a type has nothing it may do");
        taken
    }
}

impl Team {
    pub fn new(game: &Game, side: usize) -> Team {
        let seats = &game.teams[side];
        assert!((1..=3).contains(&seats.len()), "teams of one to three");
        let count = game.nodes.len();
        let types = |node: &Node| -> Three {
            std::array::from_fn(|p| seats.get(p).map_or(1, |&s| node.types[s]))
        };
        let owned = |node: &Node| matches!(node.end, End::Guess { owner, .. } if owner == side);
        let over = |node: &Node| !matches!(node.end, End::No);
        assert!(!over(&game.nodes[0]), "the game is over before it starts");
        let mut first = vec![0; count];
        let mut cells = 0;
        for (i, node) in game.nodes.iter().enumerate().filter(|(_, node)| over(node)) {
            first[i] = cells;
            cells += size(types(node));
        }
        assert!(u32::try_from(cells).is_ok());

        let place = |i: usize| -> Option<Place> {
            let node = &game.nodes[i];
            let here = types(node);
            assert!(here.iter().all(|&k| k > 0), "a player with no types");
            if over(node) && !owned(node) {
                return None;
            }
            let mover = node
                .seat
                .and_then(|seat| seats.iter().position(|&s| s == seat));
            let acted = |p: usize| seats.get(p).is_some_and(|&s| node.acted[s]);
            let table = |every: &dyn Fn(usize) -> bool| -> Three {
                std::array::from_fn(|p| if every(p) { 1 << here[p] } else { 1 })
            };
            let wide = table(&|p| acted(p) || mover == Some(p));
            // Player p's place and types beyond a link.
            let to = |link: &Link, p: usize| -> (usize, Vec<i32>) {
                let Some(&seat) = seats.get(p) else {
                    return (p, vec![0]);
                };
                let (there, types) = &link.to[seat];
                (
                    seats.iter().position(|s| s == there).expect("a teammate"),
                    types.clone(),
                )
            };
            let way = |links: &mut dyn Iterator<Item = &Link>, legal: usize, ranked: bool| {
                let (mut finishes, mut onward) = (vec![], vec![]);
                for link in links {
                    let child = &game.nodes[link.child];
                    let there = types(child);
                    let moves: [(usize, Vec<i32>); 3] = std::array::from_fn(|p| to(link, p));
                    if over(child) && !owned(child) {
                        let step = [there[1] * there[2], there[2], 1];
                        let cell = |at: Three| {
                            let mut cell = first[link.child];
                            for p in 0..3 {
                                match usize::try_from(moves[p].1[at[p]]) {
                                    Ok(t) => cell += t * step[moves[p].0],
                                    Err(_) => return cells as u32,
                                }
                            }
                            cell as u32
                        };
                        let cells = each(here).map(cell).collect();
                        finishes.push(Finish {
                            chance: link.chance,
                            cells,
                        });
                        continue;
                    }
                    let known = |p: usize| seats.get(p).is_some_and(|&s| child.acted[s]);
                    let becomes = std::array::from_fn(|p| {
                        let (place, types) = &moves[p];
                        let least = if wide[p] == 1 { whole(here[p]) } else { 0 };
                        let row = |set| {
                            if known(*place) {
                                moved(types, set) as u32
                            } else {
                                0
                            }
                        };
                        (least..1 << here[p]).map(row).collect()
                    });
                    onward.push(Onward {
                        child: link.child,
                        chance: link.chance,
                        place: std::array::from_fn(|p| moves[p].0),
                        becomes,
                        types: moves.map(|(_, types)| types),
                    });
                }
                Way {
                    legal,
                    ranked,
                    finishes,
                    onward,
                }
            };
            let ways = if mover.is_some() {
                let blind = game.blind[side];
                let one =
                    |a: &crate::game::Action| way(&mut a.links.iter(), a.legal, a.ranked && blind);
                node.actions.iter().map(one).collect()
            } else {
                vec![way(
                    &mut node.actions.iter().flat_map(|a| &a.links),
                    0,
                    false,
                )]
            };
            let guess = match node.end {
                End::Guess { right, wrong, .. } => Some(Guess {
                    right,
                    wrong,
                    first: first[i],
                    players: seats.len(),
                }),
                _ => None,
            };
            Some(Place {
                types: here,
                sides: table(&acted),
                wide,
                mover,
                ways,
                guess,
            })
        };
        let places: Vec<Option<Place>> = (0..count).into_par_iter().map(place).collect();

        let mut level = vec![0; count];
        let mut levels: Vec<Vec<usize>> = vec![];
        for i in (0..count).rev() {
            let Some(place) = &places[i] else { continue };
            let below = place
                .ways
                .iter()
                .flat_map(|w| &w.onward)
                .map(|link| level[link.child] + 1);
            level[i] = below.max().unwrap_or(0);
            if levels.len() <= level[i] {
                levels.resize(level[i] + 1, vec![]);
            }
            levels[level[i]].push(i);
        }
        Team {
            cells,
            places,
            levels,
        }
    }

    /// The most the team can win from each history, for every set of types of each player.
    pub fn values(&self, faced: &[f64]) -> Vec<Vec<f64>> {
        let mut values = vec![vec![]; self.places.len()];
        for level in &self.levels {
            let one = |&i: &usize| {
                (
                    i,
                    self.places[i].as_ref().unwrap().value(self, faced, &values),
                )
            };
            let done: Vec<(usize, Vec<f64>)> = level.par_iter().with_min_len(8).map(one).collect();
            for (i, value) in done {
                values[i] = value;
            }
        }
        values
    }

    /// The plan behind `values`: for each of the team's types at each end, how many of the histories
    /// the end stands for the plan plays to. Where the team has the last guess, what the guess is
    /// worth in place of 1. And, if they are to be told, its choices: the history, the sets of types
    /// the team has there, and the mover's types that take each option.
    pub fn plan(&self, faced: &[f64], values: &[Vec<f64>], told: bool) -> (Vec<f64>, Vec<u32>) {
        let mut out = vec![0.0; self.cells + 1];
        let mut choices = vec![];
        let mut todo: Vec<BTreeMap<Three, f64>> = vec![BTreeMap::new(); self.places.len()];
        todo[0].insert(self.places[0].as_ref().unwrap().types.map(whole), 1.0);
        for i in 0..self.places.len() {
            let states = std::mem::take(&mut todo[i]);
            if states.is_empty() {
                continue;
            }
            let place = self.places[i].as_ref().unwrap();
            if let Some(guess) = &place.guess {
                for (state, times) in states {
                    let own = &faced[guess.first..];
                    let each = times / guess.players as f64;
                    place.guesses(own, state, guess.players, |_, _, which, only| {
                        place.within(only, |at| {
                            let worth = if at == which {
                                guess.right
                            } else {
                                guess.wrong
                            };
                            out[guess.first + at] += each * worth;
                        });
                    });
                }
                continue;
            }
            let own: Vec<Vec<f64>> = match place.mover {
                Some(_) => place
                    .ways
                    .iter()
                    .map(|way| place.finish(way, faced))
                    .collect(),
                None => vec![],
            };
            for (state, times) in states {
                let taken = place.mover.map(|_| place.choose(self, state, &own, values));
                if let (true, Some(taken)) = (told, &taken) {
                    choices.push(i as u32);
                    choices.extend(state.iter().chain(taken).map(|&set| set as u32));
                }
                for (j, way) in place.ways.iter().enumerate() {
                    let mut sets = state;
                    if let (Some(mover), Some(taken)) = (place.mover, &taken) {
                        sets[mover] = taken[j];
                    }
                    if sets.contains(&0) {
                        continue;
                    }
                    for end in &way.finishes {
                        place.within(sets, |at| out[end.cells[at] as usize] += times);
                    }
                    for link in &way.onward {
                        let mut there = [0; 3];
                        for p in 0..3 {
                            there[link.place[p]] = moved(&link.types[p], sets[p]);
                        }
                        if !there.contains(&0) {
                            *todo[link.child].entry(there).or_insert(0.0) += times;
                        }
                    }
                }
            }
        }
        (out, choices)
    }
}
