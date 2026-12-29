# Two drawings, in TikZ (LG20)

EL1's ring and the message in GT2's small game, drawn from the positions and results themselves. They are in
[docs/common.md](../../docs/common.md) §4 and [docs/miniature.md](../../docs/miniature.md) §6.

| File | Holds |
| --- | --- |
| [fish.sty](fish.sty) | what the drawings share: how a seat, a card and a branch look |
| [ring.tikz](ring.tikz) | the ring, as the script wrote it |
| [message.tikz](message.tikz) | the small game, as the script wrote it |

Change [`scripts/drawings.py`](../../scripts/drawings.py) or `fish.sty` and not the other two.

## Drawing them again

It needs LaTeX with TikZ (MacTeX has it) and `pdftocairo` (`brew install poppler`):

```bash
uv run python scripts/drawings.py ring
uv run python scripts/drawings.py message
uv run python scripts/drawings.py plants
```

The first two write the TikZ here and an SVG and a PDF into `docs/figures`. The third tries six mistakes, and the script has
to refuse to draw each one.

In a LaTeX paper, `\usepackage{fish}` and `\input{ring.tikz}` give the drawing in the paper's own size. Elsewhere use the PDF.
Both are made for the full width of a page: in a narrow column the type gets too small.
