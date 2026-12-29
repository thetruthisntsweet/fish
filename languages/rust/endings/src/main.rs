//! How few asks could split the end of a game of six, with two sets left (LG25; docs/common.md)?
//!
//!     endings SECONDS SEED MOST-ASKS CARDS-IN-DOUBT-OF-ONE-SET OF-THE-OTHER
//!
//! What asks show about the cards still in doubt is of two kinds: a seat does not hold a card (a miss says
//! so of two seats), and a seat holds a card of a set (an ask says so of the asker). A card that has moved is
//! not in doubt, and takes a hit.
//!
//! 1. Take two deals, X and Y, in which every seat's hand is another. Rule out every other place for every
//!    card, so that the two are split. Then take back what is not needed, in a random order, and try to
//!    improve on what is left.
//! 2. If the misses and hits that are left come to MOST-ASKS or fewer, look for a legal run of asks that is
//!    allowed, and answered alike, in both deals. Every miss has to rule out two things that are needed.
//!
//! The first step is a random search, so "none found" is not "there is none". A run that is found still has to be
//! played: that every seat has been shown to hold what it must is not checked here.

use std::collections::{HashMap, HashSet};
use std::env;
use std::time::Instant;

const SEATS: usize = 6;
/// More deals than this are not listed, and the position is taken as whole.
const LISTED: usize = 150_000;

type Deal = Vec<usize>;
/// For each card, the seats it is ruled out for, as a mask.
type Out = Vec<u32>;

struct Random(u64);

impl Random {
    fn below(&mut self, n: usize) -> usize {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as usize % n
    }

    fn shuffle<T>(&mut self, items: &mut [T]) {
        for i in (1..items.len()).rev() {
            items.swap(i, self.below(i + 1));
        }
    }
}

fn hand(deal: &[usize], seat: usize) -> u32 {
    deal.iter()
        .enumerate()
        .filter(|(_, h)| **h == seat)
        .map(|(c, _)| 1 << c)
        .sum()
}

fn apart(x: &[usize], y: &[usize]) -> bool {
    (0..SEATS).all(|s| hand(x, s) != hand(y, s))
}

fn count(out: &Out) -> usize {
    out.iter().map(|m| m.count_ones() as usize).sum()
}

struct Ending {
    /// The set of each card in doubt.
    set: Vec<usize>,
    x: Deal,
    y: Deal,
    /// Who holds a card of which set in both deals, and so may have been shown to.
    shown: Vec<(usize, usize)>,
}

impl Ending {
    fn holds(&self, deal: &[usize], seat: usize, set: usize) -> bool {
        (0..deal.len()).any(|c| self.set[c] == set && deal[c] == seat)
    }

    /// Every deal that fits, or None if there are too many.
    fn fitting(&self, out: &Out) -> Option<Vec<Deal>> {
        let mut room = [0; SEATS];
        self.x.iter().for_each(|&s| room[s] += 1);
        let (mut deal, mut found) = (vec![0; self.x.len()], vec![]);
        self.place(0, out, &mut room, &mut deal, &mut found)
            .then_some(found)
    }

    fn place(
        &self,
        card: usize,
        out: &Out,
        room: &mut [usize; SEATS],
        deal: &mut Deal,
        found: &mut Vec<Deal>,
    ) -> bool {
        if card == deal.len() {
            if self
                .shown
                .iter()
                .all(|&(seat, set)| self.holds(deal, seat, set))
            {
                found.push(deal.clone());
            }
            return found.len() < LISTED;
        }
        for seat in 0..SEATS {
            if room[seat] > 0 && out[card] >> seat & 1 == 0 {
                room[seat] -= 1;
                deal[card] = seat;
                let go_on = self.place(card + 1, out, room, deal, found);
                room[seat] += 1;
                if !go_on {
                    return false;
                }
            }
        }
        true
    }

    fn split(&self, out: &Out) -> bool {
        fn top(up: &mut [usize], mut i: usize) -> usize {
            while up[i] != i {
                up[i] = up[up[i]];
                i = up[i];
            }
            i
        }
        let Some(deals) = self.fitting(out) else {
            return false;
        };
        let mut up: Vec<usize> = (0..deals.len()).collect();
        let mut groups = deals.len();
        for seat in 0..SEATS {
            let mut first: HashMap<u32, usize> = HashMap::new();
            for (i, deal) in deals.iter().enumerate() {
                let same = *first.entry(hand(deal, seat)).or_insert(i);
                let (a, b) = (top(&mut up, i), top(&mut up, same));
                if a != b {
                    up[a] = b;
                    groups -= 1;
                }
            }
        }
        groups > 1
    }

    /// Two deals made by passing cards round loops of two to six seats, until every hand is another.
    fn random(sizes: &[usize], random: &mut Random) -> Option<Ending> {
        let set: Vec<usize> = sizes
            .iter()
            .enumerate()
            .flat_map(|(i, &n)| vec![i; n])
            .collect();
        let mut x: Deal = (0..set.len())
            .map(|c| if c < SEATS { c } else { random.below(SEATS) })
            .collect();
        random.shuffle(&mut x);
        let mut y = x.clone();
        for _ in 0..50 {
            if apart(&x, &y) {
                break;
            }
            let mut seats: Vec<usize> = (0..SEATS).collect();
            random.shuffle(&mut seats);
            seats.truncate(2 + random.below(5));
            let cards: Vec<usize> = seats
                .iter()
                .map(|&s| {
                    let held: Vec<usize> = (0..y.len()).filter(|&c| y[c] == s).collect();
                    held[random.below(held.len())]
                })
                .collect();
            for (i, &card) in cards.iter().enumerate() {
                y[card] = seats[(i + 1) % seats.len()];
            }
        }
        let mut ending = Ending {
            set,
            x,
            y,
            shown: vec![],
        };
        ending.shown = (0..SEATS)
            .flat_map(|s| (0..sizes.len()).map(move |k| (s, k)))
            .filter(|&(s, k)| ending.holds(&ending.x, s, k) && ending.holds(&ending.y, s, k))
            .collect();
        apart(&ending.x, &ending.y).then_some(ending)
    }

    fn all_but_two(&self) -> Out {
        self.x
            .iter()
            .zip(&self.y)
            .map(|(&a, &b)| 0b111111 & !(1 << a | 1 << b))
            .collect()
    }
}

/// Takes back, in a random order, everything without which the deals are still split.
fn less(ending: &Ending, mut out: Out, random: &mut Random) -> Out {
    let mut each: Vec<(usize, usize)> = (0..out.len())
        .flat_map(|c| (0..SEATS).map(move |s| (c, s)))
        .filter(|&(c, s)| out[c] >> s & 1 == 1)
        .collect();
    random.shuffle(&mut each);
    for (card, seat) in each {
        out[card] &= !(1 << seat);
        if !ending.split(&out) {
            out[card] |= 1 << seat;
        }
    }
    out
}

// ---------------------------------------------------------------- legal runs

#[derive(Clone, Debug)]
enum Ask {
    Miss {
        by: usize,
        of: usize,
        card: usize,
    },
    /// The `known`-th card that has to move.
    Hit {
        by: usize,
        of: usize,
        known: usize,
    },
}

/// A card that a hit settles: its set, who has it first and who gets it.
type Known = (usize, usize, usize);

struct Runs<'a> {
    ending: &'a Ending,
    known: Vec<Known>,
}

impl Runs<'_> {
    /// Whether the seat holds a card of the set in both deals (R.3.2). Seats 0 to 2 are one team.
    fn may_ask(&self, seat: usize, set: usize, moved: u32) -> bool {
        self.known.iter().enumerate().any(|(i, &(k, from, to))| {
            k == set && seat == if moved >> i & 1 == 1 { to } else { from }
        }) || self.ending.holds(&self.ending.x, seat, set)
            && self.ending.holds(&self.ending.y, seat, set)
    }

    fn go_on(&self, turn: usize, left: &Out, moved: u32, run: &mut Vec<Ask>) -> bool {
        if left.iter().all(|&m| m == 0) && moved.count_ones() as usize == self.known.len() {
            return true;
        }
        for (i, &(set, of, by)) in self.known.iter().enumerate() {
            if moved >> i & 1 == 0 && by == turn && self.may_ask(by, set, moved) {
                run.push(Ask::Hit { by, of, known: i });
                if self.go_on(turn, left, moved | 1 << i, run) {
                    return true;
                }
                run.pop();
            }
        }
        for card in 0..left.len() {
            if left[card] >> turn & 1 == 0 || !self.may_ask(turn, self.ending.set[card], moved) {
                continue;
            }
            for of in (0..SEATS).filter(|s| s / 3 != turn / 3 && left[card] >> s & 1 == 1) {
                let mut rest = left.clone();
                rest[card] &= !(1 << turn | 1 << of);
                run.push(Ask::Miss { by: turn, of, card });
                if self.go_on(of, &rest, moved, run) {
                    return true;
                }
                run.pop();
            }
        }
        false
    }
}

/// A legal run whose misses rule out exactly `out`, with the names it takes: the search above does not say
/// which seats are a team, so all ten ways are tried.
fn legal(ending: &Ending, out: &Out) -> Option<(Vec<Ask>, Ending, Vec<Known>)> {
    let missing: Vec<usize> = (0..2)
        .flat_map(|k| vec![k; 6 - ending.set.iter().filter(|&&s| s == k).count()])
        .collect();
    for a in 1..SEATS {
        for b in a + 1..SEATS {
            let mut order = vec![0, a, b];
            order.extend((1..SEATS).filter(|&s| s != a && s != b));
            let mut name = [0; SEATS];
            order.iter().enumerate().for_each(|(i, &s)| name[s] = i);
            let named: Out = out
                .iter()
                .map(|&m| {
                    (0..SEATS)
                        .filter(|s| m >> s & 1 == 1)
                        .map(|s| 1 << name[s])
                        .sum()
                })
                .collect();
            // A miss rules out one seat of each team.
            if named
                .iter()
                .any(|m| (m & 7).count_ones() != (m >> 3).count_ones())
            {
                continue;
            }
            for ways in 0..18usize.pow(missing.len() as u32) {
                let mut way = ways;
                let known = missing
                    .iter()
                    .map(|&set| {
                        let (from, to) = (way % 18 / 3, way % 3);
                        way /= 18;
                        (set, from, if from < 3 { 3 + to } else { to })
                    })
                    .collect();
                let renamed = |d: &Deal| d.iter().map(|&s| name[s]).collect();
                let here = Ending {
                    set: ending.set.clone(),
                    x: renamed(&ending.x),
                    y: renamed(&ending.y),
                    shown: vec![],
                };
                let runs = Runs {
                    ending: &here,
                    known,
                };
                for turn in 0..SEATS {
                    let mut run = vec![];
                    if runs.go_on(turn, &named, 0, &mut run) {
                        let known = runs.known.clone();
                        return Some((run, here, known));
                    }
                }
            }
        }
    }
    None
}

/// The run as the Python reads it: who holds each card first, by number, and the asks.
fn told(run: &[Ask], ending: &Ending, known: &[Known]) -> String {
    let mut free = [0, 6];
    let mut number = |set: usize| {
        free[set] += 1;
        free[set] - 1
    };
    let cards: Vec<usize> = ending.set.iter().map(|&s| number(s)).collect();
    let moved: Vec<usize> = known.iter().map(|k| number(k.0)).collect();
    let mut holders = [0; 12];
    cards
        .iter()
        .zip(&ending.x)
        .for_each(|(&c, &s)| holders[c] = s);
    moved.iter().zip(known).for_each(|(&c, k)| holders[c] = k.1);
    let asks: Vec<String> = run
        .iter()
        .map(|ask| match *ask {
            Ask::Miss { by, of, card } => format!("{by}-{of}-{}", cards[card]),
            Ask::Hit { by, of, known } => format!("{by}-{of}-{}", moved[known]),
        })
        .collect();
    format!(
        "{} {}",
        holders.map(|s| s.to_string()).join(""),
        asks.join(" ")
    )
}

fn main() {
    let args: Vec<usize> = env::args()
        .skip(1)
        .map(|a| a.parse().expect("a number"))
        .collect();
    let [seconds, seed, most, one, other] = args[..] else {
        panic!("endings SECONDS SEED MOST-ASKS CARDS-IN-DOUBT-OF-ONE-SET OF-THE-OTHER")
    };
    assert!(
        one <= 6 && other <= 6 && one + other >= SEATS,
        "at most six of a set, and at least one for each seat"
    );
    let hits = 12 - one - other;
    let mut random = Random(0x9E37_79B9_7F4A_7C15 ^ (seed as u64 * 0x123_4567));
    let (began, mut tried, mut least) = (Instant::now(), 0u64, usize::MAX);
    let (mut cheap, mut runs) = (HashSet::new(), 0);
    while began.elapsed().as_secs() < seconds as u64 {
        let Some(ending) = Ending::random(&[one, other], &mut random) else {
            continue;
        };
        let every = ending.all_but_two();
        if !ending.split(&every) {
            continue;
        }
        let (mut now, mut stale) = (every.clone(), 0);
        let mut fewest = usize::MAX;
        while stale < 40 && began.elapsed().as_secs() < seconds as u64 {
            let mut more = now.clone();
            if fewest < usize::MAX {
                for _ in 0..1 + random.below(6) {
                    let card = random.below(more.len());
                    more[card] |= every[card] & 1 << random.below(SEATS);
                }
            }
            let out = less(&ending, more, &mut random);
            let n = count(&out);
            tried += 1;
            least = least.min(n);
            stale = if n < fewest { 0 } else { stale + 1 };
            if n.div_ceil(2) + hits <= most
                && cheap.insert((ending.x.clone(), ending.y.clone(), out.clone()))
                && let Some((run, named, known)) = legal(&ending, &out)
            {
                runs += 1;
                println!("run: {}", told(&run, &named, &known));
            }
            if n <= fewest {
                (fewest, now) = (n, out);
            }
        }
    }
    println!(
        "{one} and {other} cards in doubt: {tried} tried; at least {} misses and {hits} hits",
        least.div_ceil(2)
    );
    println!(
        "cheap enough for {most} asks: {}; with a legal run: {runs}",
        cheap.len()
    );
}
