"""SS1: is the game the right unit to resample? Runs the simulation (SS1 Simulation Plan).

Run the full grid on the laptop (a few hours; it uses every core by default):

    uv run python scripts/ss1_simulate.py --out ~/FishResults/ss1

or a quick look at the machinery, a few minutes:

    uv run python scripts/ss1_simulate.py --smoke --out /tmp/ss1-smoke

For each setting of the grid (``fish_research.ss1.run.grid``: the central grid of rho by
participation shape, and the stress settings), it builds ``--corpora`` corpora from ``--root`` and
computes every interval in every cell: three test sets, two questions, and the game bootstrap,
two-way clustering and the pigeonhole bootstrap (RQ1's crossed methods with both kinds of share).
Each setting's rows, one per corpus, go to ``rows/<setting>.npz`` under ``--out``; a setting whose
file is already there, from the same root, corpora, resamples and pigeonhole version, is not run
again, so a stopped run can be resumed. A file with another pigeonhole version (before 9 December's
fallback shares and cancellation check) has only its pigeonhole cells run again and merged in: every
other cell, and each corpus, is unchanged. Then it writes ``summary.json`` and ``summary.md``:
coverage with its Monte Carlo error, widths, how often V came out negative, distinct players, the
shift-by-kind comparison, the checks of item 6 and the decision rule.

``--only`` runs the settings whose names contain any of its words. The root seed, corpora and
resamples are recorded in every file, for the decision log and T7.2.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from fish_research.ss1.evidence import centred_scores
from fish_research.ss1.run import (
    CENTRED_SETTINGS,
    PIGEONHOLE_CELLS,
    PIGEONHOLE_VERSION,
    Rows,
    grid,
    load,
    markdown,
    matches,
    merge,
    run_setting,
    save,
    settings_hash,
    summarize,
)

ROOT = 20261208
SMOKE = (
    "central/p1.0/rho0.0",
    "central/p1.0/rho0.1",
    "mix/rho0.0",
    "shift-proportional/rho0.0",
    "shift-by-kind/rho0.0",
    "fresh/rho0.2",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="the results folder")
    parser.add_argument("--root", type=int, default=ROOT, help=f"root seed (default {ROOT})")
    parser.add_argument("--corpora", type=int, default=2000, help="corpora per setting")
    parser.add_argument("--resamples", type=int, default=1999, help="resamples per bootstrap")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--only", nargs="*", default=None, help="settings containing these")
    parser.add_argument(
        "--smoke", action="store_true", help="six settings, 40 corpora, 199 resamples"
    )
    parser.add_argument(
        "--centred-corpora",
        type=int,
        default=500,
        help="corpora for the scores-centred check (no resampling; about a minute)",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        args.corpora, args.resamples, args.centred_corpora = 40, 199, 20

    settings = grid()
    if args.smoke:
        settings = {name: settings[name] for name in SMOKE}
    elif args.only:
        settings = {k: v for k, v in settings.items() if any(w in k for w in args.only)}
    if not settings:
        parser.error("no setting matches --only")
    base = {"root": args.root, "corpora": args.corpora, "resamples": args.resamples}
    rows_dir = args.out / "rows"
    rows_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Rows] = {}
    for i, (name, setting) in enumerate(settings.items(), 1):
        path = rows_dir / (name.replace("/", "__") + ".npz")
        meta = {**base, "pigeonhole": PIGEONHOLE_VERSION, "settings": settings_hash(setting)}
        start = time.monotonic()
        if path.exists():
            rows, saved = load(str(path))
            if matches(saved, meta, (*base, "pigeonhole", "settings")):
                results[name] = rows
                print(f"[{i}/{len(settings)}] {name}: already run", flush=True)
                continue
            if matches(saved, meta, (*base, "settings")):  # another pigeonhole version
                again = run_setting(
                    setting,
                    args.root,
                    args.corpora,
                    args.resamples,
                    args.workers,
                    cells=PIGEONHOLE_CELLS,
                )
                rows = merge(rows, again, PIGEONHOLE_CELLS)
                save(rows, str(path), meta)
                results[name] = rows
                elapsed = time.monotonic() - start
                print(
                    f"[{i}/{len(settings)}] {name}: pigeonhole cells, {elapsed:.0f} s", flush=True
                )
                continue
        rows = run_setting(setting, args.root, args.corpora, args.resamples, args.workers)
        save(rows, str(path), meta)
        results[name] = rows
        print(f"[{i}/{len(settings)}] {name}: {time.monotonic() - start:.0f} s", flush=True)

    centred = {
        name: centred_scores(settings[name], args.root, args.centred_corpora)
        for name in CENTRED_SETTINGS
        if name in settings
    }

    summary = summarize(results)
    if centred:
        summary["centred"] = {"corpora": args.centred_corpora, "settings": centred}
    summary["meta"] = {**base, "pigeonhole": PIGEONHOLE_VERSION}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    (args.out / "summary.md").write_text(markdown(summary).rstrip("\n") + "\n")
    print(f"Wrote {args.out / 'summary.md'} and summary.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
