// A card as a player reads it: `10♥`, red for diamonds, hearts and the red joker. CardFace is
// the card in a line of text; PlayingCard draws it as a playing card (D134), with the same
// words, and its large suit sign added by the stylesheet so it is not read twice.
import { cardLabel, isRed, type Card } from "../game/cards.ts";

export function CardFace({ card }: { card: Card }) {
  return <span className={isRed(card) ? "card red" : "card"}>{cardLabel(card)}</span>;
}

/** The sign in a playing card's middle: its suit, or a star for a joker. */
function pip(card: Card): string {
  const label = cardLabel(card);
  return label.endsWith("joker") ? "★" : label.slice(-1);
}

export function PlayingCard({ card, small = false }: { card: Card; small?: boolean }) {
  const label = cardLabel(card);
  const classes = ["playing-card"];
  if (isRed(card)) {
    classes.push("red");
  }
  if (small) {
    classes.push("small");
  }
  if (label.endsWith("joker")) {
    classes.push("joker");
  }
  return (
    <span className={classes.join(" ")} data-pip={pip(card)}>
      <span className="corner">{label}</span>
    </span>
  );
}
