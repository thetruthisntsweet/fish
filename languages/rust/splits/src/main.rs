//! Every way a small game of asks can go, and the first at which the public view is not common knowledge
//! (LG10; docs/common.md).
//!
//!     splits SEATS SETS CARDS-IN-A-SET MOST-ASKS [even]
//!
//! All that the table can know is which deals still fit and whose turn it is. So that is a position here:
//! the deals as they stand now, and the turn. The search goes breadth first, one ask at a time. Positions
//! that differ only in names are taken as one. It starts from every way to share out the cards that gives
//! each seat one or more, or with `even` from the same number each.
//!
//! It is written from docs/rules.md and docs/common.md §1, apart from the Alloy and from the Python.

use std::collections::{HashMap, HashSet};
use std::env;

/// Who holds each card: three bits a card.
type Deal = u32;
type Position = Vec<Deal>;

struct Game {
    seats: usize,
    size: usize,
    cards: usize,
    /// New names for the seats and the cards that change nothing about the game.
    names: Vec<(Vec<usize>, Vec<usize>)>,
}

fn holder(deal: Deal, card: usize) -> usize {
    (deal >> (3 * card) & 7) as usize
}

fn hand(deal: Deal, seat: usize, cards: usize) -> usize {
    (0..cards)
        .filter(|&c| holder(deal, c) == seat)
        .map(|c| 1 << c)
        .sum()
}

fn orders(items: &[usize]) -> Vec<Vec<usize>> {
    if items.is_empty() {
        return vec![vec![]];
    }
    let mut out = vec![];
    for (i, &first) in items.iter().enumerate() {
        let mut rest = items.to_vec();
        rest.remove(i);
        out.extend(orders(&rest).into_iter().map(|mut o| {
            o.insert(0, first);
            o
        }));
    }
    out
}

impl Game {
    fn new(seats: usize, sets: usize, size: usize) -> Game {
        let (half, cards) = (seats / 2, sets * size);
        let one: Vec<usize> = (0..half).collect();
        let mut seat_names = vec![];
        for a in orders(&one) {
            for b in orders(&one) {
                let kept: Vec<usize> = a
                    .iter()
                    .copied()
                    .chain(b.iter().map(|s| s + half))
                    .collect();
                seat_names.push(kept.iter().map(|s| (s + half) % seats).collect());
                seat_names.push(kept);
            }
        }
        let mut within: Vec<Vec<usize>> = vec![vec![]];
        for _ in 0..sets {
            within = within
                .iter()
                .flat_map(|w| {
                    orders(&(0..size).collect::<Vec<_>>())
                        .into_iter()
                        .map(move |o| [w.clone(), o].concat())
                })
                .collect();
        }
        let mut names = vec![];
        for order in orders(&(0..sets).collect::<Vec<_>>()) {
            for w in &within {
                let card_names: Vec<usize> =
                    (0..cards).map(|c| order[c / size] * size + w[c]).collect();
                names.extend(seat_names.iter().map(|s| (s.clone(), card_names.clone())));
            }
        }
        Game {
            seats,
            size,
            cards,
            names,
        }
    }

    /// The position under the names that make it smallest, with the turn at seat 0.
    fn named(&self, position: &[Deal], turn: usize) -> Position {
        let renamed = |(seats, cards): &(Vec<usize>, Vec<usize>)| {
            let mut new: Position = position
                .iter()
                .map(|&d| {
                    (0..self.cards)
                        .map(|c| (seats[holder(d, c)] as Deal) << (3 * cards[c]))
                        .sum()
                })
                .collect();
            new.sort_unstable();
            new
        };
        self.names
            .iter()
            .filter(|(seats, _)| seats[turn] == 0)
            .map(renamed)
            .min()
            .expect("a name")
    }

    /// Into how many groups the deals fall, two being joined when some seat has the same hand in both.
    fn groups(&self, position: &[Deal]) -> usize {
        fn top(up: &mut [usize], mut i: usize) -> usize {
            while up[i] != i {
                up[i] = up[up[i]];
                i = up[i];
            }
            i
        }
        let mut up: Vec<usize> = (0..position.len()).collect();
        let mut groups = position.len();
        for seat in 0..self.seats {
            let mut first: HashMap<usize, usize> = HashMap::new();
            for (i, &deal) in position.iter().enumerate() {
                let same = *first.entry(hand(deal, seat, self.cards)).or_insert(i);
                let (a, b) = (top(&mut up, i), top(&mut up, same));
                if a != b {
                    up[a] = b;
                    groups -= 1;
                }
            }
        }
        groups
    }

    /// Whether the cards in doubt are as in the theorem of docs/common.md §2: each with exactly two seats, and
    /// those pairs one ring through every seat.
    fn ring(&self, position: &[Deal]) -> bool {
        let mut beside = vec![0u32; self.seats];
        for card in 0..self.cards {
            let may = position.iter().fold(0u32, |m, &d| m | 1 << holder(d, card));
            match may.count_ones() {
                1 => {}
                2 => {
                    let (a, b) = (may.trailing_zeros(), may.ilog2());
                    beside[a as usize] |= 1 << b;
                    beside[b as usize] |= 1 << a;
                }
                _ => return false,
            }
        }
        let mut reached = 1u32;
        for _ in 0..self.seats {
            reached |= (0..self.seats)
                .filter(|s| reached >> s & 1 == 1)
                .fold(0, |m, s| m | beside[s]);
        }
        beside.iter().all(|b| b.count_ones() == 2) && reached == (1 << self.seats) - 1
    }

    /// The deals that fit after seat 0 asks for a card (R.3.2, R.3.3), and whose turn it then is.
    fn after(&self, position: &[Deal], of: usize, card: usize, hit: bool) -> (Position, usize) {
        let set = card / self.size * self.size;
        let left = position
            .iter()
            .copied()
            .filter(|&d| holder(d, card) != 0 && (holder(d, card) == of) == hit)
            .filter(|&d| (0..self.cards).any(|c| holder(d, c) == of))
            .filter(|&d| (set..set + self.size).any(|c| holder(d, c) == 0))
            .map(|d| if hit { d & !(7 << (3 * card)) } else { d })
            .collect();
        (left, if hit { 0 } else { of })
    }

    /// Some seat's hand is known to all. It stays so, and that seat joins every two deals.
    fn settled(&self, position: &[Deal]) -> bool {
        (0..self.seats).any(|s| {
            position
                .iter()
                .all(|&d| hand(d, s, self.cards) == hand(position[0], s, self.cards))
        })
    }
}

fn starts(game: &Game, even: bool) -> HashMap<Position, String> {
    let mut by_sizes: HashMap<Vec<usize>, Position> = HashMap::new();
    for n in 0..(game.seats as u64).pow(game.cards as u32) {
        let (mut left, mut deal, mut sizes) = (n, 0, vec![0; game.seats]);
        for card in 0..game.cards {
            let seat = (left % game.seats as u64) as usize;
            left /= game.seats as u64;
            deal |= (seat as Deal) << (3 * card);
            sizes[seat] += 1;
        }
        if sizes.iter().all(|&s| {
            if even {
                s * game.seats == game.cards
            } else {
                s > 0
            }
        }) {
            by_sizes.entry(sizes).or_default().push(deal);
        }
    }
    let mut out = HashMap::new();
    for (sizes, deals) in by_sizes {
        for turn in 0..game.seats {
            out.entry(game.named(&deals, turn))
                .or_insert(format!("{sizes:?}"));
        }
    }
    out
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let numbers: Vec<usize> = args.iter().filter_map(|a| a.parse().ok()).collect();
    let [seats, sets, size, most] = numbers[..] else {
        panic!("splits SEATS SETS CARDS-IN-A-SET MOST-ASKS [even]")
    };
    assert!(
        seats % 2 == 0 && seats <= 8 && sets * size <= 10,
        "two teams, at most 8 seats and 10 cards"
    );
    let game = Game::new(seats, sets, size);
    let mut now = starts(&game, args.iter().any(|a| a == "even"));
    let mut seen: HashSet<Position> = now.keys().cloned().collect();
    for asks in 0..=most {
        let split: Vec<_> = now.iter().filter(|(p, _)| game.groups(p) > 1).collect();
        let (rings, others): (Vec<_>, Vec<_>) = split.into_iter().partition(|(p, _)| game.ring(p));
        println!(
            "{asks} asks: {} positions, {} split by a ring, {} split otherwise",
            now.len(),
            rings.len(),
            others.len()
        );
        if let Some((position, sizes)) = others.iter().min() {
            println!(
                "first split that is no ring: {asks} asks, from hands of {sizes}, {} deals in {} groups",
                position.len(),
                game.groups(position)
            );
            return;
        }
        let mut next = HashMap::new();
        for (position, sizes) in &now {
            for (of, card) in
                (seats / 2..seats).flat_map(|of| (0..game.cards).map(move |c| (of, c)))
            {
                for hit in [false, true] {
                    let (left, turn) = game.after(position, of, card, hit);
                    if left.is_empty() || game.settled(&left) {
                        continue;
                    }
                    let left = game.named(&left, turn);
                    if seen.insert(left.clone()) {
                        next.insert(left, sizes.clone());
                    }
                }
            }
        }
        now = next;
        if now.is_empty() {
            println!("none: no position is left that is not settled");
            return;
        }
    }
    println!("none in {most} asks");
}
