//! A game as `scripts/fast_teams.py` writes it: whole numbers, then fractions.

/// Where one way of playing on leads. For each seat here, which seat it is there, and for each of
/// its types the type there, or -1 if that type cannot have got there.
pub struct Link {
    pub child: usize,
    pub chance: f64,
    pub to: Vec<(usize, Vec<i32>)>,
}

/// An action: the types that may take it, as bits, and where it can lead. `ranked`: a team that must
/// act the same way whatever it holds may not let a type choose this for itself.
pub struct Action {
    pub legal: usize,
    pub ranked: bool,
    pub links: Vec<Link>,
}

pub enum End {
    /// The game goes on.
    No,
    /// It is over, and what each deal pays is Python's business.
    Over,
    /// One team has a last guess: one of its seats, each as likely, names its teammates' types.
    Guess {
        owner: usize,
        right: f64,
        wrong: f64,
    },
}

pub struct Node {
    /// How many types each seat still has.
    pub types: Vec<usize>,
    /// Whether each seat has moved before, so that its plan may have kept some types from here.
    pub acted: Vec<bool>,
    /// Who moves, unless it is chance.
    pub seat: Option<usize>,
    pub end: End,
    pub actions: Vec<Action>,
}

pub struct Game {
    pub teams: [Vec<usize>; 2],
    /// Teams whose players put their ranked actions in one order, for all their types.
    pub blind: [bool; 2],
    pub nodes: Vec<Node>,
}

struct Reader<'a> {
    whole: std::slice::ChunksExact<'a, u8>,
    parts: std::slice::ChunksExact<'a, u8>,
}

impl Reader<'_> {
    fn int(&mut self) -> i32 {
        i32::from_le_bytes(
            self.whole
                .next()
                .expect("the game ends early")
                .try_into()
                .unwrap(),
        )
    }
    fn size(&mut self) -> usize {
        usize::try_from(self.int()).expect("a count or a seat is never negative")
    }
    fn sizes(&mut self, n: usize) -> Vec<usize> {
        (0..n).map(|_| self.size()).collect()
    }
    fn part(&mut self) -> f64 {
        f64::from_le_bytes(
            self.parts
                .next()
                .expect("the game ends early")
                .try_into()
                .unwrap(),
        )
    }
}

impl Game {
    pub fn read(bytes: &[u8]) -> Game {
        let wholes = u64::from_le_bytes(bytes[..8].try_into().unwrap()) as usize;
        let (whole, parts) = bytes[8..].split_at(4 * wholes);
        let mut r = Reader {
            whole: whole.chunks_exact(4),
            parts: parts.chunks_exact(8),
        };
        let seats = r.size();
        let mut team = || {
            let n = r.size();
            r.sizes(n)
        };
        let teams = [team(), team()];
        let blind = [r.size() == 1, r.size() == 1];
        let count = r.size();
        let nodes: Vec<Node> = (0..count).map(|_| Node::read(&mut r, seats)).collect();
        assert!(
            r.whole.next().is_none() && r.parts.next().is_none(),
            "the game goes on too long"
        );
        for (i, node) in nodes.iter().enumerate() {
            for link in node.actions.iter().flat_map(|a| &a.links) {
                assert!(
                    link.child > i && link.child < count,
                    "a child comes after its parent"
                );
            }
        }
        Game {
            teams,
            blind,
            nodes,
        }
    }
}

impl Node {
    fn read(r: &mut Reader, seats: usize) -> Node {
        let types = r.sizes(seats);
        let acted = r.sizes(seats).iter().map(|&a| a == 1).collect();
        let seat = usize::try_from(r.int()).ok();
        let end = match r.int() {
            0 => End::No,
            1 => End::Over,
            n => End::Guess {
                owner: n as usize - 2,
                right: r.part(),
                wrong: r.part(),
            },
        };
        let actions = (0..r.size())
            .map(|_| Action {
                legal: r.size(),
                ranked: r.size() == 1,
                links: (0..r.size())
                    .map(|_| Link {
                        child: r.size(),
                        chance: r.part(),
                        to: types
                            .iter()
                            .map(|&n| (r.size(), (0..n).map(|_| r.int()).collect()))
                            .collect(),
                    })
                    .collect(),
            })
            .collect();
        Node {
            types,
            acted,
            seat,
            end,
            actions,
        }
    }
}
