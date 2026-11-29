// Where each seat sits on the table (D134), from the player's own seat: the other team's three
// along the far side, the player's teammates to the left and right, and the player at the near
// side. On a narrow table (a phone, or a felt with the ask panel beside it on a small laptop) the
// player's team sits in one row along the near side, so the felt stays short enough to leave
// the ask panel on screen and wide enough apart for the latest event between the rows. One
// layout for a wide table and one for a narrow one; the stylesheet picks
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
  height: 620,
  slots: {
    "far-left": { x: 175, y: 100 },
    "far-middle": { x: 480, y: 55 },
    "far-right": { x: 785, y: 100 },
    left: { x: 110, y: 330 },
    right: { x: 850, y: 330 },
    near: { x: 480, y: 560 },
  },
  seat: { x: 80, y: 30 },
};

export const NARROW: Layout = {
  width: 320,
  height: 280,
  slots: {
    "far-left": { x: 54, y: 31 },
    "far-middle": { x: 160, y: 31 },
    "far-right": { x: 266, y: 31 },
    left: { x: 54, y: 249 },
    right: { x: 266, y: 249 },
    near: { x: 160, y: 249 },
  },
  seat: { x: 50, y: 29 },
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

/** The arrow for an ask, as an SVG path in the layout's units: a curve from the asker's seat
 * that bows away from the middle of the table, where the latest event is written, and ends at
 * the middle of the target seat's edge that faces the asker, where the arrowhead goes. Ending
 * there, not at a corner, keeps the arrowhead clear of the seats beside the target's. */
export function arrowPath(layout: Layout, from: Slot, to: Slot): string {
  const start = layout.slots[from];
  const target = layout.slots[to];
  const side = start.y < target.y ? -1 : 1;
  const tip = { x: target.x, y: target.y + side * (layout.seat.y + 6) };
  const middle = { x: (start.x + tip.x) / 2, y: (start.y + tip.y) / 2 };
  const length = Math.hypot(tip.x - start.x, tip.y - start.y);
  let normal = { x: -(tip.y - start.y) / length, y: (tip.x - start.x) / length };
  const centre = { x: layout.width / 2, y: layout.height / 2 };
  const outward = (middle.x - centre.x) * normal.x + (middle.y - centre.y) * normal.y;
  if (outward < 0) {
    normal = { x: -normal.x, y: -normal.y };
  }
  const bow = 0.3 * length;
  const control = { x: middle.x + bow * normal.x, y: middle.y + bow * normal.y };
  const n = (value: number) => String(Math.round(value));
  return `M ${n(start.x)} ${n(start.y)} Q ${n(control.x)} ${n(control.y)} ${n(tip.x)} ${n(tip.y)}`;
}
