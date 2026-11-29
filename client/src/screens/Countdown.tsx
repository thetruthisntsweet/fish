// A timer counting down (R.2.6, R.8.5): from how long the server said it had left when the
// update was sent, ticking on this device's clock. Each update draws a new one (its key
// changes), so the count always starts from the server's latest figure. The turn timer also
// draws a ring round the current player's seat number (D134), from the same figures; the ring
// is drawn afresh at each tick, never eased between them.
import { useEffect, useState } from "react";

/** Milliseconds left now, from the figure an update brought, ticking four times a second. */
function useLeft(msLeft: number): number {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const started = performance.now();
    const tick = setInterval(() => {
      setElapsed(performance.now() - started);
    }, 250);
    return () => {
      clearInterval(tick);
    };
  }, []);
  return Math.max(0, msLeft - elapsed);
}

interface Props {
  /** Milliseconds left when the update arrived. */
  msLeft: number;
  label: string;
}

export function Countdown({ msLeft, label }: Props) {
  const seconds = Math.ceil(useLeft(msLeft) / 1000);
  return (
    <span className={seconds <= 10 ? "countdown low" : "countdown"} role="timer" aria-label={label}>
      {seconds}s
    </span>
  );
}

const RADIUS = 20;
const AROUND = 2 * Math.PI * RADIUS;

/** The ring round a seat's number: the share of `msTotal` still left. Hidden from screen
 * readers, which read the Countdown beside it. */
export function CountdownRing({ msLeft, msTotal }: { msLeft: number; msTotal: number }) {
  const left = useLeft(msLeft);
  const share = msTotal > 0 ? Math.min(1, left / msTotal) : 0;
  return (
    <svg className={left <= 10_000 ? "ring low" : "ring"} viewBox="0 0 46 46" aria-hidden="true">
      <circle className="ring-track" cx="23" cy="23" r={RADIUS} />
      <circle
        className="ring-left"
        cx="23"
        cy="23"
        r={RADIUS}
        strokeDasharray={`${String(share * AROUND)} ${String(AROUND)}`}
        transform="rotate(-90 23 23)"
      />
    </svg>
  );
}
