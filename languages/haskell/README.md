# The rules, by a second reader

LG11 asks whether the written rules are enough to play Fish from. A second reader wrote them as
a program in Haskell, and listed every place where it had to guess. This folder holds what it
wrote, **exactly as it left it on 28 December 2026, before any of it was compared with the
engine**. It has not been changed since. What the comparison showed is in
[second-reader.md](../../docs/second-reader.md). The two pages have been made clearer
since (D177), so the guesses are about the pages as they were that day.

**Who the reader was.** An AI assistant, started new for this. It was given a folder with
[rules.md](../../docs/rules.md), [determinism.md](../../docs/determinism.md) and four of the
frozen vector files (rng, deal, priority and tiebreak), and told to use nothing else. It says
that it did so. No record of its commands could be found to check that against, so it is its
word. It is the same kind of assistant that wrote much of the engine, without any memory of
having done it.

| File | What it is |
| --- | --- |
| [Fish.hs](Fish.hs) | the rules: a position, an action, and the next position or a refusal |
| [Draws.hs](Draws.hs) | SHA-256 and the random numbers |
| [guesses.md](guesses.md) | 43 guesses, each with how sure the reader was |
| [Text.hs](Text.hs), [Main.hs](Main.hs), [FORMAT.md](FORMAT.md) | playing a game from lines of text, and the format |
| [Check.hs](Check.hs) | its own checks: the vectors, and 1,280 random games |

To build it, with GHC 9.12 and nothing else, in a copy of this folder:

```bash
ghc -O2 -Wall Main.hs -o fish
```

To play the same games in it and in the engine, from the repo's own folder:

```bash
ghc -O2 -outputdir /tmp/hs -ilanguages/haskell languages/haskell/Main.hs -o /tmp/reader
uv run python scripts/second_reader.py --reader /tmp/reader golden
uv run python scripts/second_reader.py --reader /tmp/reader random --games 2000 --workers 2
```

The first takes a second, and the 2,000 about 13 minutes with two workers.

`Check.hs` looks for the four vector files in `vectors/` beside it. They are in
`packages/fish-rules/tests/vectors/`.

The files as they were left, by SHA-256:

```text
b34e368fb2784b2d4f81d8603f42560d6b383f36643a07ba7f8929405d9b0d08  Fish.hs
f2020c019279388f6e3f8adfdd4672d591bfe08d176a4b7d8bbfb77c766179a5  Draws.hs
a73ec3e2a0d2d723a84aeee9e3fa8e6c09f08eaeca6eded42d24907b40a4f77e  Text.hs
ebeb2634c4207f59fdf6188fdb2985fb8fd365c82175c605b7b227ed8114bc11  Main.hs
e8f1d5815c10b9b8ac66808c5eb7ed61bf7645b82358465233c5f8a79382c48e  Check.hs
5b6170d5904346d4ea83ee7c8cb2ea66fed44c8881f046f2dbf36bfd2a0511a2  FORMAT.md
40e24ad7f842eca8a4f6bc6131792be2eb8af588b8c56e344373d730392b037f  guesses.md
```
