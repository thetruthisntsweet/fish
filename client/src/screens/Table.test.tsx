// The table (T3.4): every seat with its hand size, bots labelled as bots and nothing more, the
// player's hand by set, only the most recent event and no earlier one redisplayed (R.2.2,
// R.2.5), a window that hides who declared (R.8.3), and the timers, the turn timer at the
// current player's seat (R.2.6).
import { act, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { update } from "../test/updates.ts";
import { Table } from "./Table.tsx";

afterEach(() => {
  vi.useRealTimers();
});

test("six seats, the other team's and the player's, each with a hand size", () => {
  render(<Table update={update({ hand_sizes: [9, 9, 9, 8, 1, 10] })} />);
  const theirs = within(screen.getByRole("list", { name: "The other team" }));
  const ours = within(screen.getByRole("list", { name: "Your team" }));
  expect(theirs.getAllByRole("listitem").map((seat) => seat.textContent)).toEqual([
    "Opponent 48 cards",
    "Opponent 51 card",
    "Opponent 610 cards",
  ]);
  expect(ours.getAllByRole("listitem").map((seat) => seat.textContent)).toEqual([
    "Teammate 19 cards",
    "You9 cards",
    "Teammate 39 cards",
  ]);
});

test("a bot's seat says bot, and nothing about which kind", () => {
  render(<Table update={update({}, { bots: [2, 5] })} />);
  const badges = screen.getAllByText("bot");
  expect(
    badges.map((badge) => badge.closest("li")?.querySelector(".seat-name")?.textContent),
  ).toEqual(["Opponent 6", "Teammate 3"]);
  expect(document.body.textContent).not.toMatch(/B0|B1|B2|B3|random|stand-in/);
});

test("the player's hand, as playing cards set by set, red cards marked", () => {
  render(<Table update={update()} />);
  const region = screen.getByRole("region", { name: "Your hand" });
  const hand = within(region);
  expect(hand.getByRole("heading", { name: "Your hand" })).toBeInTheDocument();
  const rows = region.querySelectorAll("li");
  expect([...rows].map((row) => row.textContent)).toEqual([
    "Low clubs (2–7)2♣3♣",
    "Low diamonds (2–7)3♦",
    "Low hearts (2–7)2♥",
    "High clubs (9–A)10♣",
    "High hearts (9–A)10♥",
    "Eights and jokers8♣Red jokerBlack joker",
  ]);
  const card = (label: string) => hand.getByText(label).closest(".playing-card");
  expect(card("10♥")).toHaveClass("red");
  expect(card("Black joker")).not.toHaveClass("red");
  expect(card("Red joker")).toHaveClass("red");
  expect(card("10♥")).toHaveAttribute("data-pip", "♥"); // drawn by the stylesheet, not read
  expect(card("Red joker")).toHaveAttribute("data-pip", "★");
  // A set's range stays on one line under a narrow fan; names without one are left whole.
  expect([...region.querySelectorAll(".set-name .nowrap")].map((s) => s.textContent)).toEqual([
    "(2–7)",
    "(2–7)",
    "(2–7)",
    "(9–A)",
    "(9–A)",
  ]);
});

test("only the most recent event is shown, never an earlier one (R.2.2, R.2.5)", () => {
  const first = update({
    last_event: { type: "AskEvent", number: 0, asker: 4, target: 1, card: 0, success: true },
  });
  const { rerender } = render(<Table update={first} />);
  expect(screen.getByText("Opponent 5 asked you for the 2♣: you had it.")).toBeInTheDocument();
  const second = update({
    last_event: { type: "AskEvent", number: 1, asker: 4, target: 0, card: 9, success: false },
  });
  rerender(<Table update={second} />);
  expect(screen.queryByText(/asked you for the 2♣/)).toBeNull();
  expect(
    screen.getByText("Opponent 5 asked Teammate 1 for the 5♦: they did not have it."),
  ).toBeInTheDocument();
});

test("a call's result shows where all six cards were (R.2.3)", () => {
  render(
    <Table
      update={update({
        last_event: {
          type: "CallEvent",
          number: 4,
          caller: 1,
          set_id: 0,
          source: "turn",
          assignment: [1, 1, 0, 0, 2, 2],
          holders: [1, 1, 0, 0, 2, 2],
          correct: true,
          scored_by: 0,
        },
        scored_by: [0, null, null, null, null, null, null, null, null],
      })}
    />,
  );
  expect(
    screen.getByText("You called Low clubs (2–7): right, and your team scored it."),
  ).toBeInTheDocument();
  expect(
    within(screen.getByRole("list", { name: "Where the cards were" })).getAllByRole("listitem"),
  ).toHaveLength(6);
  expect(screen.getByLabelText("Score")).toHaveTextContent("Your team 1 · Other team 0");
  const tiles = within(screen.getByRole("list", { name: "Sets scored" })).getAllByRole("listitem");
  expect(tiles).toHaveLength(9);
  expect(tiles[0]).toHaveTextContent("Low clubs (2–7): your team");
  expect(tiles[0]).toHaveClass("ours");
  expect(tiles[1]).toHaveTextContent("Low diamonds (2–7): not scored yet");
});

test("a window says a call was declared, and shows only the player's own declaration", () => {
  render(
    <Table
      update={update(
        { phase: "window", window: { own_declaration: 2, responded: true } },
        { timers: [{ name: "window", ms_left: 800 }] },
      )}
    />,
  );
  expect(screen.getByRole("status")).toHaveTextContent("A call has been declared.");
  expect(screen.getByRole("region", { name: "Now" })).toHaveClass("phase-window"); // stands out
  expect(screen.getByText("You declared Low hearts (2–7).")).toBeInTheDocument();
  expect(screen.getByRole("timer", { name: "Call window" })).toHaveTextContent("1s");
});

test("the turn timer runs at the current player's seat, from the server's figure", () => {
  vi.useFakeTimers();
  const first = update({ current: 4 }, { timers: [{ name: "turn", ms_left: 60_000 }] });
  const { rerender } = render(<Table update={first} />);
  const current = screen.getByText("Opponent 5").closest("li");
  expect(current).toHaveAttribute("aria-current", "true");
  expect(within(current as HTMLElement).getByRole("timer", { name: "Turn" })).toHaveTextContent(
    "60s",
  );
  expect((current as HTMLElement).querySelector("svg.ring")).not.toBeNull(); // the ring, hidden
  expect(screen.getAllByRole("timer")).toHaveLength(1);
  act(() => {
    vi.advanceTimersByTime(50_250);
  });
  const timer = screen.getByRole("timer", { name: "Turn" });
  expect(timer).toHaveTextContent("10s");
  expect(timer).toHaveClass("low");
  rerender(
    <Table update={update({ current: 1 }, { timers: [{ name: "turn", ms_left: 60_000 }] })} />,
  );
  expect(screen.getByRole("timer", { name: "Turn" })).toHaveTextContent("60s"); // a new turn
  expect(screen.getByText("You").closest("li")).toHaveAttribute("aria-current", "true");
  act(() => {
    vi.advanceTimersByTime(120_000);
  });
  expect(screen.getByRole("timer", { name: "Turn" })).toHaveTextContent("0s");
});

test("an empty hand says so", () => {
  render(<Table update={update({ hand: [], hand_sizes: [9, 0, 9, 9, 9, 9] })} />);
  expect(screen.getByText("You have no cards.")).toBeInTheDocument();
});

test("every set has a tile, marked by the team that scored it (R.2.2)", () => {
  render(
    <Table update={update({ scored_by: [null, 0, null, null, 1, null, null, null, null] })} />,
  );
  const tiles = within(screen.getByRole("list", { name: "Sets scored" })).getAllByRole("listitem");
  expect(tiles.map((tile) => tile.className)).toEqual([
    "tile open",
    "tile ours",
    "tile open",
    "tile open",
    "tile theirs",
    "tile open",
    "tile open",
    "tile open",
    "tile open",
  ]);
  expect(tiles[4]).toHaveTextContent("High clubs (9–A): the other team");
  expect(tiles.map((tile) => tile.querySelector("[aria-hidden]")?.textContent)).toEqual([
    "L♣",
    "L♦",
    "L♥",
    "L♠",
    "H♣",
    "H♦",
    "H♥",
    "H♠",
    "8J",
  ]);
});

test("an ask is drawn as an arrow from asker to target; nothing else is", () => {
  const ask = update({
    last_event: { type: "AskEvent", number: 0, asker: 4, target: 1, card: 0, success: false },
  });
  const { rerender, container } = render(<Table update={ask} />);
  const arrows = container.querySelectorAll("svg.arrow");
  expect([...arrows].map((arrow) => arrow.getAttribute("data-arrow"))).toEqual([
    "far-middle near",
    "far-middle near",
  ]);
  expect([...arrows].every((arrow) => arrow.getAttribute("aria-hidden") === "true")).toBe(true);
  expect(screen.getByText("Not there")).toBeInTheDocument();
  rerender(
    <Table update={update({ last_event: { type: "ChoiceEvent", number: 3, team: 0, seat: 1 } })} />,
  );
  expect(container.querySelectorAll("svg.arrow")).toHaveLength(0);
});

test("the seats sit around the table from the player's side", () => {
  render(<Table update={update({}, { bots: [] })} />);
  const place = (name: string) => {
    const seat = screen.getByText(name).closest("li") as HTMLElement;
    return [seat.style.getPropertyValue("--wide-x"), seat.style.getPropertyValue("--wide-y")];
  };
  expect(place("Opponent 4")[0]).toBe("18.23%");
  expect(place("Opponent 5")[0]).toBe("50%");
  expect(place("Opponent 6")[0]).toBe("81.77%");
  expect(place("Teammate 1")[0]).toBe("11.46%");
  expect(place("Teammate 3")[0]).toBe("88.54%");
  expect(place("You")).toEqual(["50%", "90.32%"]);
});
