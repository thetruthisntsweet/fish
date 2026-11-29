// Where the seats sit (D134): every seat has its own place from every seat's side, no two seats
// overlap in either layout, and the ask arrow ends at the middle of the target seat's facing
// edge, not under it or at a corner beside a neighbour's seat.
import { describe, expect, test } from "vitest";
import { SEATS } from "./cards.ts";
import { NARROW, WIDE, arrowPath, slotOf, type Layout, type Slot } from "./layout.ts";

const SLOTS: readonly Slot[] = ["far-left", "far-middle", "far-right", "left", "right", "near"];

test("from every seat, the six seats take the six places", () => {
  for (const own of SEATS) {
    expect(SEATS.map((seat) => slotOf(own, seat)).sort()).toEqual([...SLOTS].sort());
  }
  expect(SEATS.map((seat) => slotOf(1, seat))).toEqual([
    "left",
    "near",
    "right",
    "far-left",
    "far-middle",
    "far-right",
  ]);
  expect(SEATS.map((seat) => slotOf(4, seat))).toEqual([
    "far-left",
    "far-middle",
    "far-right",
    "left",
    "near",
    "right",
  ]);
});

describe.each([
  ["wide", WIDE],
  ["narrow", NARROW],
] as [string, Layout][])("the %s layout", (_, layout) => {
  const box = (slot: Slot) => {
    const { x, y } = layout.slots[slot];
    return {
      left: x - layout.seat.x,
      right: x + layout.seat.x,
      top: y - layout.seat.y,
      bottom: y + layout.seat.y,
    };
  };

  test("no two seats overlap, and every seat is on the felt", () => {
    for (const a of SLOTS) {
      const one = box(a);
      expect(one.left).toBeGreaterThanOrEqual(0);
      expect(one.right).toBeLessThanOrEqual(layout.width);
      expect(one.top).toBeGreaterThanOrEqual(0);
      expect(one.bottom).toBeLessThanOrEqual(layout.height);
      for (const b of SLOTS) {
        if (a < b) {
          const two = box(b);
          const apart =
            one.right <= two.left ||
            two.right <= one.left ||
            one.bottom <= two.top ||
            two.bottom <= one.top;
          expect(apart, `${a} and ${b}`).toBe(true);
        }
      }
    }
  });

  test("every ask's arrow ends at the middle of the target seat's edge that faces the asker", () => {
    const far: Slot[] = ["far-left", "far-middle", "far-right"];
    const near: Slot[] = ["left", "right", "near"];
    for (const [from, to] of [
      ...far.flatMap((a) => near.map((b) => [a, b] as const)),
      ...near.flatMap((a) => far.map((b) => [a, b] as const)),
    ]) {
      const numbers = arrowPath(layout, from, to).match(/-?\d+/g)?.map(Number) ?? [];
      expect(numbers).toHaveLength(6);
      const [x0, y0, , , x, y] = numbers as [number, number, number, number, number, number];
      expect([x0, y0]).toEqual([layout.slots[from].x, layout.slots[from].y]);
      const target = box(to);
      const asked = far.includes(to) ? target.bottom + 6 : target.top - 6;
      expect([x, y], `${from} to ${to}`).toEqual([layout.slots[to].x, asked]);
    }
  });
});
