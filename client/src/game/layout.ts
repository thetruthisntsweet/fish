// Where each seat sits on the table (D134), from the player's own seat: the other team's three
// along the far side, the player's teammates to the left and right, and the player at the near
// side. One layout for a wide table and one for a narrow one (a phone); the stylesheet picks
// between them by the table's width, and the ask arrow is drawn from the same numbers, so the
// two always agree. Nothing here decides a rule; it only places what the update holds.
import { opponents, teammates, type Seat } from "./cards.ts";

export type Slot = "far-left" | "far-middle" | "far-right" | "left" | "right" | "near";

interface Point {
  x: number;
  y: number;
}

export interface Layout {
  /** The felt's size in the layout's own units; the felt keeps this aspect ratio. */
  width: number;
  height: number;
  /** Each slot's centre. */
  slots: Readonly<Record<Slot, Point>>;
  /** Half a seat's width and height, for ending the arrow at the seat's edge. */
  seat: Point;
}

export const WIDE: Layout = {
  width: 960,
  height: 520,
  slots: {
    "far-left": { x: 175, y: 92 },
    "far-middle": { x: 480, y: 50 },
    "far-right": { x: 785, y: 92 },
    left: { x: 110, y: 275 },
    right: { x: 850, y: 275 },
    near: { x: 480, y: 462 },
  },
  seat: { x: 80, y: 30 },
};

export const NARROW: Layout = {
  width: 320,
  height: 470,
  slots: {
    "far-left": { x: 54, y: 58 },
    "far-middle": { x: 160, y: 42 },
    "far-right": { x: 266, y: 58 },
    left: { x: 54, y: 340 },
    right: { x: 266, y: 340 },
    near: { x: 160, y: 410 },
  },
  seat: { x: 50, y: 36 },
};

const FAR: readonly Slot[] = ["far-left", "far-middle", "far-right"];

/** Where `seat` sits, seen from `own`: opponents left to right in seat order, the lower-numbered
 * teammate on the left. */
export function slotOf(own: Seat, seat: Seat): Slot {
  if (seat === own) {
    return "near";
  }
  const far = opponents(own).indexOf(seat);
  if (far >= 0) {
    return FAR[far] ?? "far-middle";
  }
  const [first] = teammates(own).filter((mate) => mate !== own);
  return seat === first ? "left" : "right";
}

/** A slot's centre as percentages of the felt, for the stylesheet. */
export function percent(layout: Layout, slot: Slot): { x: string; y: string } {
  const { x, y } = layout.slots[slot];
  const round = (value: number) => `${String(Math.round(value * 100) / 100)}%`;
  return { x: round((100 * x) / layout.width), y: round((100 * y) / layout.height) };
}

function along(p0: Point, p1: Point, p2: Point, t: number): Point {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
    y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
  };
}

function inside(point: Point, centre: Point, half: Point): boolean {
  return Math.abs(point.x - centre.x) < half.x && Math.abs(point.y - centre.y) < half.y;
}

/** The arrow for an ask, as an SVG path in the layout's units: a curve from the asker's seat
 * that bows away from the middle of the table, where the latest event is written, and ends at
 * the edge of the target's seat, where the arrowhead goes. */
export function arrowPath(layout: Layout, from: Slot, to: Slot): string {
  const start = layout.slots[from];
  const end = layout.slots[to];
  const middle = { x: (start.x + end.x) / 2, y: (start.y + end.y) / 2 };
  const length = Math.hypot(end.x - start.x, end.y - start.y);
  let normal = { x: -(end.y - start.y) / length, y: (end.x - start.x) / length };
  const centre = { x: layout.width / 2, y: layout.height / 2 };
  const outward = (middle.x - centre.x) * normal.x + (middle.y - centre.y) * normal.y;
  if (outward < 0) {
    normal = { x: -normal.x, y: -normal.y };
  }
  const bow = 0.3 * length;
  const control = { x: middle.x + bow * normal.x, y: middle.y + bow * normal.y };
  const margin = { x: layout.seat.x + 6, y: layout.seat.y + 6 };
  let t = 1;
  while (t > 0.5 && inside(along(start, control, end, t), end, margin)) {
    t -= 0.01;
  }
  // The curve from 0 to t has its control point a fraction t of the way to the full one.
  const cut = {
    x: start.x + t * (control.x - start.x),
    y: start.y + t * (control.y - start.y),
  };
  const tip = along(start, control, end, t);
  const n = (value: number) => String(Math.round(value));
  return `M ${n(start.x)} ${n(start.y)} Q ${n(cut.x)} ${n(cut.y)} ${n(tip.x)} ${n(tip.y)}`;
}
