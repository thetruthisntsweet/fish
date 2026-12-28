//! The best reply of one team to the other's lottery, in a small game of public histories (LG12).
//!
//! `docs/miniature.md` §3 says what this is for: the slow step of GT2's solver. The game comes in a
//! file, once. Then, for as long as it is asked: a team, and what each way for that team to reach
//! each end is worth against the other's lottery. Back go the most the team can earn and how a plan
//! that earns it reaches the ends. If asked, so does every choice that plan makes, so that Python
//! can play it again and see that it is a plan at all.
//!
//! What is hidden at any point is which hand each player was dealt: its *type*. A team can still win
//! from a history an amount that depends on which types of each player its plan would have brought
//! there, so that is tabulated for every set of types of each player, from the ends of the game
//! back. The player to move shares its set among the actions.

mod game;
mod solve;

use std::io::{self, BufReader, BufWriter, Read, Write};

fn main() -> io::Result<()> {
    let path = std::env::args().nth(1).expect("usage: reply GAME");
    let game = game::Game::read(&std::fs::read(path)?);
    let teams = [solve::Team::new(&game, 0), solve::Team::new(&game, 1)];
    let mut input = BufReader::new(io::stdin().lock());
    let mut output = BufWriter::new(io::stdout().lock());
    // First, how many cells each team has, for Python to compare with its own.
    for team in &teams {
        output.write_all(&(team.cells as u64).to_le_bytes())?;
    }
    output.flush()?;
    let mut ask = [0u8; 2]; // which team, and whether to tell its choices
    while input.read_exact(&mut ask).is_ok() {
        let team = &teams[ask[0] as usize];
        let mut bytes = vec![0u8; team.cells * 8];
        input.read_exact(&mut bytes)?;
        let mut faced: Vec<f64> = bytes
            .chunks_exact(8)
            .map(|b| f64::from_le_bytes(b.try_into().unwrap()))
            .collect();
        faced.push(0.0); // the place of types that cannot get there
        let values = team.values(&faced);
        let (reach, choices) = team.plan(&faced, &values, ask[1] == 1);
        output.write_all(&values[0].last().unwrap().to_le_bytes())?;
        for x in &reach[..team.cells] {
            output.write_all(&x.to_le_bytes())?;
        }
        if ask[1] == 1 {
            output.write_all(&(choices.len() as u64).to_le_bytes())?;
            for x in &choices {
                output.write_all(&x.to_le_bytes())?;
            }
        }
        output.flush()?;
    }
    Ok(())
}
