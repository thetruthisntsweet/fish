# Where can each card be? A page of rules in Clingo (LG2)

Layer 1 ([docs/deduction.md](../../docs/deduction.md)) names every seat that may hold each card, given what a player
has seen. `where.lp` says the same thing in Clingo, a language in which one writes down what must be true and a
solver finds every case that fits. It has no algorithm of ours in it. It is given the events as they happened, and
nothing that Layer 1 has worked out.

| File | Holds |
| --- | --- |
| `where.lp` | the rules, each with its number in the [Ruleset](../../docs/rules.md) |
| `by_hand.json` | 13 small positions with their answers worked out on paper, and the reasoning |
| `run.py` | gives positions to the solver and writes down its answers; imports nothing from this project |

[`scripts/asp_cases.py`](../../scripts/asp_cases.py) writes positions from bot games as facts.

What came of it is in [docs/rules-page.md](../../docs/rules-page.md): Layer 1 and the page agree at 12,000
positions.

**How the page itself was tested,** before it is compared with anything:

- **By hand:** all 13 positions come out right, the seats and the number of deals. Taking any one line out of the
  page makes at least one of them wrong.
- **On true deals:** at 1,000 positions from 40 bot games, with every hand shown to it, the page allows exactly one
  deal, the true one.

## Run it

Clingo is not part of the project; `uv` fetches it for the one command. From the top of the repository:

```
uv run --with clingo==5.8.3 python languages/asp/run.py --by-hand

uv run python scripts/asp_cases.py write /tmp/asp --positions 1000 --truth
uv run --with clingo==5.8.3 python languages/asp/run.py /tmp/asp/positions.jsonl /tmp/asp/clingo.jsonl
```

Without `--truth`, a position holds what one player sees, or the public view, and Layer 1's own answers go to
`layer1.jsonl`, which `run.py` is not given. Then `uv run python scripts/asp_cases.py compare /tmp/asp` holds the
two side by side. For 12,000 positions, writing them took about 35 minutes, nearly all of it playing the games, and
solving them 10 minutes on two cores.

`packages/fish-research/tests/test_rules_page.py` holds Layer 1 and Layer 2 to Clingo's answers at 47 of the
positions in every full check, without Clingo. `scripts/asp_cases.py keep` made its file, from 300 positions.
