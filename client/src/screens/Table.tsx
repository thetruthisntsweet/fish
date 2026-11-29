// The table (T3.4, D134), drawn from the seat's update alone: the six seats around a felt
// table, with bots labelled as bots and nothing about which kind (Research Plan §5), every
// hand size, the score and the sets each team has scored (R.2.2), this player's own hand by
// set, the most recent event and nothing older (R.2.2), with an ask drawn as an arrow from
// asker to target, what the game is waiting for, and the running timers, the current player's
// turn timer shown at their seat (R.2.6). Everything appears with the update that brings it:
// nothing moves or eases in (T3.7).
import type { CSSProperties } from "react";
import type { Update } from "../generated/Update.ts";
import {
  NUM_SETS,
  SET_NAMES,
  opponents,
  relation,
  setCards,
  setLabel,
  setOf,
  teamOf,
  teammates,
  type Card,
  type Seat,
  type SetId,
} from "../game/cards.ts";
import {
  callHolders,
  eventSentence,
  phaseSentence,
  score,
  seatName,
  seatNumber,
  type LastEvent,
} from "../game/describe.ts";
import { keyFor } from "../game/keys.ts";
import { NARROW, WIDE, arrowPath, percent, slotOf, type Layout } from "../game/layout.ts";
import type { Rejected } from "../generated/Rejected.ts";
import type { ClientMessage, Notice } from "../game/connection.ts";
import { Actions } from "./Actions.tsx";
import { CardFace, PlayingCard } from "./CardFace.tsx";
import { Countdown, CountdownRing } from "./Countdown.tsx";

type Timer = Update["timers"][number];

const TIMER_NAMES: Record<Timer["name"], string> = {
  turn: "Turn",
  window: "Call window",
  assignment: "Time to assign the call",
  choice: "Time to choose",
};

/** A turn's full length, for the ring round the current seat (R.8.4). */
const TURN_MS = 60_000;

/** How many card backs a seat shows at most; its hand size is written beside them. */
const BACKS = 5;

interface Props {
  update: Update;
  /** How many updates have arrived, shown as `data-updates` (T3.7; GameState.updates). */
  drawn?: number;
  rejected?: Notice<Rejected> | null;
  send?: (message: ClientMessage) => boolean;
}

export function Table({ update, drawn, rejected = null, send = () => false }: Props) {
  const view = update.view;
  const own = view.seat;
  const [ours, theirs] = score(view);
  const turn = update.timers.find((timer) => timer.name === "turn");
  const others = update.timers.filter((timer) => timer.name !== "turn");

  function seat(at: Seat) {
    const bot = update.bots.includes(at);
    const current = view.current === at && (view.phase === "turn" || view.phase === "runout");
    const size = view.hand_sizes[at] ?? 0;
    const slot = slotOf(own, at);
    const wide = percent(WIDE, slot);
    const narrow = percent(NARROW, slot);
    const place = {
      "--wide-x": wide.x,
      "--wide-y": wide.y,
      "--narrow-x": narrow.x,
      "--narrow-y": narrow.y,
    } as CSSProperties;
    return (
      <li
        key={at}
        className={`seat ${relation(own, at)}${current ? " current" : ""}`}
        style={place}
        aria-current={current ? "true" : undefined}
      >
        <span className="avatar" data-number={seatNumber(at)} aria-hidden="true">
          {current && turn !== undefined && (
            <CountdownRing key={keyFor(update, "turn")} msLeft={turn.ms_left} msTotal={TURN_MS} />
          )}
        </span>
        <span className="seat-text">
          <span className="seat-name">{seatName(own, at)}</span>
          <span className="seat-line">
            <span className="backs" aria-hidden="true">
              {Array.from({ length: Math.min(size, BACKS) }, (_, i) => (
                <span key={i} className="back" />
              ))}
            </span>
            <span className="seat-size">
              {size} {size === 1 ? "card" : "cards"}
            </span>
            {bot && <span className="badge">bot</span>}
          </span>
          {current && turn !== undefined && (
            <Countdown
              key={keyFor(update, "turn")}
              msLeft={turn.ms_left}
              label={TIMER_NAMES.turn}
            />
          )}
        </span>
      </li>
    );
  }

  return (
    <div className="table" data-updates={drawn}>
      <div className="table-layout">
        <div className="table-top">
          <div className="table-bar">
            <p className="score" aria-label="Score">
              Your team <strong>{ours}</strong> · Other team <strong>{theirs}</strong>
            </p>
            <Scored view={view} />
          </div>

          <div className="felt">
            {view.last_event?.type === "AskEvent" && <AskArrow own={own} event={view.last_event} />}

            <ul className="seats" aria-label="The other team">
              {opponents(own).map(seat)}
            </ul>
            <ul className="seats" aria-label="Your team">
              {teammates(own).map(seat)}
            </ul>

            <section className={`now phase-${view.phase}`} aria-label="Now">
              {view.last_event !== null && <LatestEvent own={own} event={view.last_event} />}
              <p className="phase" role="status">
                {phaseSentence(view)}
                {others.map((timer) => (
                  <Countdown
                    key={keyFor(update, timer.name)}
                    msLeft={timer.ms_left}
                    label={TIMER_NAMES[timer.name]}
                  />
                ))}
              </p>
              {view.window?.own_declaration != null && (
                <p className="quiet">You declared {setLabel(view.window.own_declaration)}.</p>
              )}
            </section>
          </div>
        </div>

        <div className="table-lower">
          <Actions update={update} rejected={rejected} send={send} />
          <Hand cards={view.hand} />
        </div>
      </div>
    </div>
  );
}

/** The latest ask as an arrow from asker to target, one drawing for each layout; the
 * stylesheet shows the one that fits the table's width. */
function AskArrow({ own, event }: { own: Seat; event: Extract<LastEvent, { type: "AskEvent" }> }) {
  const from = slotOf(own, event.asker);
  const to = slotOf(own, event.target);
  const drawing = (layout: Layout, name: string) => (
    <svg
      className={`arrow arrow-${name}`}
      viewBox={`0 0 ${String(layout.width)} ${String(layout.height)}`}
      aria-hidden="true"
      data-arrow={`${from} ${to}`}
    >
      <defs>
        <marker
          id={`arrowhead-${name}`}
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="7"
          markerHeight="7"
          orient="auto-start-reverse"
        >
          <path d="M0,0 L10,5 L0,10 z" className="arrowhead" />
        </marker>
      </defs>
      <path
        d={arrowPath(layout, from, to)}
        className="arrow-line"
        markerEnd={`url(#arrowhead-${name})`}
      />
    </svg>
  );
  return (
    <>
      {drawing(WIDE, "wide")}
      {drawing(NARROW, "narrow")}
    </>
  );
}

function LatestEvent({ own, event }: { own: Seat; event: LastEvent }) {
  const holders = callHolders(own, event);
  const cards = event.type === "CallEvent" ? setCards(event.set_id) : [];
  return (
    <div className="event">
      {event.type === "AskEvent" && (
        <div className="asked" aria-hidden="true">
          <CardFace card={event.card} />
          <span className={event.success ? "asked-result got" : "asked-result"}>
            {event.success ? "Got it" : "Not there"}
          </span>
        </div>
      )}
      <p>{eventSentence(own, event)}</p>
      {holders.length > 0 && (
        <ul className="holders" aria-label="Where the cards were">
          {holders.map(({ card, holder }, i) => (
            <li key={card}>
              <CardFace card={cards[i] ?? 0} />
              <span className="holder">{holder}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** The player's own hand, as playing cards grouped by set, each set named under its cards. */
// A set's name with its range kept on one line, so "High diamonds (9–A)" never breaks
// inside "(9–A)" under a narrow fan.
function SetName({ set }: { set: SetId }) {
  const label = setLabel(set);
  const open = label.indexOf(" (");
  if (open < 0) return <span className="set-name">{label}</span>;
  return (
    <span className="set-name">
      {label.slice(0, open)} <span className="nowrap">{label.slice(open + 1)}</span>
    </span>
  );
}

function Hand({ cards }: { cards: readonly Card[] }) {
  const sets = [...new Set(cards.map(setOf))];
  return (
    <section className="hand-area" aria-label="Your hand">
      <h2>Your hand</h2>
      {cards.length === 0 ? (
        <p className="quiet">You have no cards.</p>
      ) : (
        <ul className="hand">
          {sets.map((set) => (
            <li key={set}>
              <SetName set={set} />
              <span className="fan">
                {cards
                  .filter((card) => setOf(card) === set)
                  .map((card) => (
                    <PlayingCard key={card} card={card} />
                  ))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const SUIT_SYMBOL: Record<string, string> = { C: "♣", D: "♦", H: "♥", S: "♠" };

/** A set's short name for its tile: `L♣`, `H♥`, `8J`. */
function shortName(set: number): string {
  const name = SET_NAMES[set] ?? "";
  if (name === "eights") {
    return "8J";
  }
  const [height, suit] = name.split("-");
  return (height === "low" ? "L" : "H") + (SUIT_SYMBOL[suit ?? ""] ?? "");
}

/** Every set as a tile, marked by the team that scored it, if any (R.2.2). */
function Scored({ view }: { view: Update["view"] }) {
  const mine = teamOf(view.seat);
  return (
    <ul className="tiles" aria-label="Sets scored">
      {Array.from({ length: NUM_SETS }, (_, set) => {
        const by = view.scored_by[set];
        const state = by == null ? "open" : by === mine ? "ours" : "theirs";
        const who = by == null ? "not scored yet" : by === mine ? "your team" : "the other team";
        return (
          <li key={set} className={`tile ${state}`} title={`${setLabel(set)}: ${who}`}>
            <span aria-hidden="true">{shortName(set)}</span>
            <span className="visually-hidden">
              {setLabel(set)}: {who}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
