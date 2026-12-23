"""Make the synthetic set (T5.4; docs/synthetic.md §4): every game of ``fish_research.mix``.

Plays each part's games in shards of 250, on ``--workers`` processes, into ``--out``. Shards
already there are kept, so a stopped run is continued by running the same command again. Then it
reads every shard back from disk, replays and checks every game, plays one in a hundred again
with its bots, and writes ``manifest.json``, whose SHA-256 names the set. The shards' contents
and the manifest are the same on every machine, for any ``--workers`` and however often the run
was stopped. Exits 1, writing no manifest, if a shard fails; it names the shard.

``times.jsonl`` beside the shards keeps how long each took to play, for the throughput it
reports; nothing reads it but this script. Two runs cannot share a folder: the second stops.

``--games N`` makes only the first N games of each part, and ``--parts`` only some parts: both
to try it out. The manifest then lists what was made.

Run: ``uv run python scripts/make_synthetic.py --out ~/fish-synthetic``.
"""

import argparse
import fcntl
import json
import os
import signal
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from fish_research.mix import PARTS
from fish_research.synthetic_set import (
    MANIFEST,
    REMAKE_EVERY,
    SHARD,
    Checked,
    Shard,
    check_shard,
    make_shard,
    shards,
    write_manifest,
)

TIMES = "times.jsonl"
LOCK = ".lock"


def make(directory: str, place: int, number: int, size: int) -> float:
    """Play one shard; the seconds it took. Shards are sent to workers by their part's place,
    since a part's seating function cannot be sent."""
    started = time.perf_counter()
    make_shard(Path(directory), Shard(PARTS[place], number, size))
    return time.perf_counter() - started


def check(directory: str, place: int, number: int, size: int, remake_every: int) -> Checked:
    """Check one shard on disk."""
    return check_shard(Path(directory), Shard(PARTS[place], number, size), remake_every)


def leave_ctrl_c_to_the_parent() -> None:
    """Ctrl-C reaches every process. A worker would only report it and take the next file, so
    the workers ignore it and ``spread`` stops them."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def spread[T](
    what: str, call: Callable[..., T], jobs: Sequence[Shard], out: Path, workers: int, *more: int
) -> dict[Shard, T]:
    """``call`` on every shard of ``jobs``, saying how far it is. The first failure stops it."""
    done: dict[Shard, T] = {}
    total = sum(len(shard.seeds) for shard in jobs)
    games, started = 0, time.monotonic()
    pool = ProcessPoolExecutor(workers, initializer=leave_ctrl_c_to_the_parent)
    waiting = {
        pool.submit(call, str(out), shard.part.place, shard.number, shard.size, *more): shard
        for shard in jobs
    }
    try:
        for future in as_completed(waiting):
            shard = waiting[future]
            try:
                done[shard] = future.result()
            except Exception as error:
                raise RuntimeError(f"{shard.file}: {type(error).__name__}: {error}") from error
            if call is make:
                row = {"file": shard.file, "seconds": done[shard]}
                with (out / TIMES).open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row) + "\n")
            games += len(shard.seeds)
            minutes = (time.monotonic() - started) / 60
            print(
                f"{what}: {games:,} of {total:,} games, {minutes:.0f} min ({shard.file})",
                file=sys.stderr,
                flush=True,
            )
    except BaseException:
        pool.terminate_workers()  # now, not when their files are done
        raise
    pool.shutdown()
    return done


def report(out: Path, checked: Sequence[Checked]) -> list[str]:
    """A table of the parts: games, finishes, asks, bytes on disk, and seconds of one core."""
    seconds: dict[str, float] = {}
    if (out / TIMES).exists():
        for line in (out / TIMES).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            seconds[row["file"]] = row["seconds"]
    by_part: dict[str, list[Checked]] = defaultdict(list)
    for shard in checked:
        by_part[shard.part].append(shard)
    lines = [
        "| Part | Games | Finished | Mean asks | MB on disk | Core-seconds a game |",
        "|---|---|---|---|---|---|",
    ]
    for part, rows in by_part.items():
        games = sum(row.games for row in rows)
        size = sum((out / row.file).stat().st_size for row in rows) / 1e6
        timed = [row for row in rows if row.file in seconds]
        each = sum(seconds[r.file] for r in timed) / max(1, sum(r.games for r in timed))
        lines.append(
            f"| {part} | {games:,} | {sum(row.finished for row in rows) / games:.2%} "
            f"| {sum(row.asks for row in rows) / games:.1f} | {size:.1f} "
            f"| {f'{each:.3f}' if timed else '-'} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the synthetic set.")
    parser.add_argument("--out", type=Path, required=True, help="the folder it goes in")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--games", type=int, help="only the first N games of each part")
    names = [part.name for part in PARTS]
    parser.add_argument("--parts", nargs="+", choices=names, default=names)
    parser.add_argument("--shard", type=int, default=SHARD, help="games in a file")
    parser.add_argument("--remake-every", type=int, default=REMAKE_EVERY)
    args = parser.parse_args(argv)
    out: Path = args.out.expanduser()
    out.mkdir(parents=True, exist_ok=True)
    with (out / LOCK).open("w") as lock:  # let go when this process ends, however it ends
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"another run is already making {out}", file=sys.stderr)
            return 1
        return fill(out, args)


def fill(out: Path, args: argparse.Namespace) -> int:
    """Make what is missing in ``out``, check all of it and write its manifest."""
    # A manifest left from a smaller run would not list the shards made now.
    (out / MANIFEST).unlink(missing_ok=True)
    wanted = [
        shard
        for part in PARTS
        if part.name in args.parts
        for shard in shards(part, args.games, args.shard)
    ]
    missing = [shard for shard in wanted if not (out / shard.file).exists()]
    if len(missing) < len(wanted):
        print(f"{len(wanted) - len(missing)} of {len(wanted)} files already made", file=sys.stderr)
    try:
        spread("played", make, missing, out, args.workers)
        found = spread("checked", check, wanted, out, args.workers, args.remake_every)
    except KeyboardInterrupt:
        print("stopped; run the same command again to go on", file=sys.stderr)
        return 130
    except RuntimeError as failure:
        print(
            f"FAILED {failure}\nDelete that file and run the same command again to remake it.",
            file=sys.stderr,
        )
        return 1
    digest = write_manifest(out, (found[shard] for shard in wanted))
    print("\n".join(report(out, [found[shard] for shard in wanted])))
    print(f"\n{sum(c.games for c in found.values()):,} games; manifest SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
