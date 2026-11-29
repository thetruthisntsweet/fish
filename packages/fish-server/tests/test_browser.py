"""The website in a real browser (T3.3; Consent Screen §2): the built client, served by the real
server on a real port with a real database, driven in Chromium at phone width.

The key points fit on the first screen at phone width, in both texts and both colour
schemes, with nothing wider than the screen. Then one person goes all the way: the consent
screen with nothing stored before Continue, the email field, the emailed link and its
button, signed in with the acceptance recorded, a room made and left in the lobby, the text
they accepted reread, the account page, a confirmed withdrawal recorded once, and signing
out. And six people sign up, sit together through a room (its link or its code), and play a
whole game (T3.4): an ask, Calls pressed and assigned, choices and votes, the result, and
the note-taking question answered and written. And one person's connection drops at a table
(T3.6): back at once, they see the table again; back too late, they are told a bot took
their seat. And the privacy policy holds in the browser (T3.8): the terms open from the
consent screen in a new tab, leaving it as it was; every page links both; and after signing in
and visiting every page, there is one cookie, unreadable by scripts, nothing was loaded from
any other site, and nothing is in the browser's storage.

Marked ``browser``: the ordinary test run leaves these out, because they need the client
built first. ``scripts/check.sh`` and CI run them after the build with ``pytest -m browser``.
Chromium comes from ``uv run playwright install chromium`` (once). Skipped without
FISH_TEST_DATABASE_URL."""

import contextlib
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Final, Literal

import pytest
import uvicorn
from playwright.sync_api import (
    Browser,
    Page,
    ViewportSize,
    WebSocketRoute,
    expect,
    sync_playwright,
)
from playwright.sync_api import Error as PlaywrightError
from sqlalchemy import Engine, Table, create_engine, func, pool, select

from fish_server import db, table
from fish_server.app import app as server
from fish_server.auth import limiter
from fish_server.mailer import MemoryMailer, mailer
from fish_server.settings import (
    CLIENT_DIR_VAR,
    COHORT_SEED_VAR,
    CONSENT_VERSION_VAR,
    database_url,
)

pytestmark = pytest.mark.browser

CLIENT: Final = Path(__file__).resolve().parents[3] / "client" / "dist"
PHONE: Final[ViewportSize] = {"width": 390, "height": 664}
"""An iPhone's width, and the height its browser leaves for the page with its bars showing."""
ASKING_SCREENS: Final[list[ViewportSize]] = [
    {"width": 1280, "height": 800},
    {"width": 390, "height": 844},
    PHONE,
]
"""A laptop's screen, a phone's whole screen and a phone with its browser bars showing, on
which an ask needs no scrolling (D134)."""

type Site = tuple[str, MemoryMailer, Engine]


@pytest.fixture
def site(
    request: pytest.FixtureRequest, server_env: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Site]:
    """The server with the built client, running on a free local port: its address, the
    emails it sends, and its database. The text shown is ``v1.0`` unless parametrized."""
    if not (CLIENT / "index.html").is_file():
        pytest.fail("Build the client first: npm --prefix client run build")
    monkeypatch.setenv(CLIENT_DIR_VAR, str(CLIENT))
    monkeypatch.setenv(COHORT_SEED_VAR, "7")
    monkeypatch.setenv(CONSENT_VERSION_VAR, getattr(request, "param", "v1.0"))
    mail = MemoryMailer()
    server.dependency_overrides[mailer] = lambda: mail
    limiter._seen.clear()  # pyright: ignore[reportPrivateUsage]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    running = uvicorn.Server(uvicorn.Config(server, port=port, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not running.started:
        assert time.monotonic() < deadline, "the server did not start"
        time.sleep(0.05)
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    yield f"http://127.0.0.1:{port}", mail, engine
    engine.dispose()
    running.should_exit = True
    thread.join(20)
    server.dependency_overrides.clear()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            chromium = playwright.chromium.launch()
        except Exception as missing:
            pytest.fail(f"Install Chromium first: uv run playwright install chromium ({missing})")
        yield chromium
        chromium.close()


def rows(engine: Engine, *tables: Table) -> list[int]:
    with engine.connect() as conn:
        return [conn.execute(select(func.count()).select_from(t)).scalar_one() for t in tables]


@pytest.mark.parametrize("site", ["v1.0", "v1.0-pilot"], indirect=True)
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_key_points_fit_on_the_first_screen_of_a_phone(
    site: Site, browser: Browser, scheme: Literal["light", "dark"]
) -> None:
    """Consent Screen §2.2: the key points fit on the first screen at phone width."""
    base, _, _ = site
    page = browser.new_page(viewport=PHONE, color_scheme=scheme)
    page.goto(base + "/")
    key_points = page.locator(".study > section").first
    expect(key_points.get_by_role("heading", name="Key points")).to_be_visible()
    box = key_points.bounding_box()
    assert box is not None
    assert box["y"] + box["height"] <= PHONE["height"]
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
    page.close()


def test_a_person_joins_rereads_withdraws_and_signs_out(site: Site, browser: Browser) -> None:
    base, mail, engine = site
    page: Page = browser.new_page(viewport=PHONE)
    page.goto(base + "/")

    # The consent screen first, Continue disabled until all three are ticked (§2.1, §2.3).
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Fish research study: before you play"
    )
    boxes = page.get_by_role("checkbox")
    expect(boxes).to_have_count(3)
    proceed = page.get_by_role("button", name="Continue")
    for box in boxes.all():
        expect(proceed).to_be_disabled()
        box.check()
    expect(proceed).to_be_enabled()
    assert rows(engine, db.players, db.sign_in_links, db.consents) == [0, 0, 0]  # nothing yet

    # Continue, the email field, the emailed link and its one button (§2.5).
    proceed.click()
    page.get_by_label("Email address").fill("browser@example.org")
    page.get_by_role("button", name="Send sign-in link").click()
    expect(page.get_by_role("heading", name="Check your email")).to_be_visible()
    assert rows(engine, db.players, db.consents) == [0, 0]  # the acceptance rides the link
    token = re.search(r"token=([A-Za-z0-9_\-]+)", mail.sent[-1]["text"])
    assert token is not None
    page.goto(f"{base}/sign-in?token={token.group(1)}")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Play Fish")).to_be_visible()
    with engine.connect() as conn:
        (accepted,) = conn.execute(select(db.consents)).mappings()
    confirmed = ("us_resident_adult", "agrees", "no_outside_communication")
    assert (accepted["version"], *(accepted[name] for name in confirmed)) == ("v1.0", *[True] * 3)

    # The lobby, over the game socket (T3.4): a room made, its code shown, and left.
    page.get_by_role("button", name="Make a room for friends").click()
    expect(page.get_by_role("status")).to_have_text(
        "1 of 6 players are here. The game starts when six are here."
    )
    expect(page.get_by_label("Room code")).to_have_text(re.compile(r"^[A-HJ-NP-Z2-9]{6}$"))
    page.get_by_role("button", name="Leave").click()
    expect(page.get_by_role("button", name="Find a table")).to_be_enabled()

    # The text they accepted, from the footer (§2.6).
    page.get_by_role("contentinfo").get_by_role("link", name="Study information").click()
    expect(page.get_by_text("Version v1.0, the version you accepted.")).to_be_visible()
    expect(page.get_by_role("heading", name="Before you continue, please confirm:")).to_be_visible()

    # The account page: withdrawing asks first, then is recorded once (§2.7).
    page.get_by_role("contentinfo").get_by_role("link", name="Your account").click()
    expect(page.get_by_text("You accepted version v1.0.")).to_be_visible()
    page.get_by_role("button", name="Withdraw from the study").click()
    page.get_by_role("button", name="Cancel").click()
    assert rows(engine, db.withdrawals) == [0]
    page.get_by_role("button", name="Withdraw from the study").click()
    page.get_by_role("button", name="Yes, withdraw").click()
    expect(
        page.get_by_text("You have withdrawn from the study. You cannot play again.")
    ).to_be_visible()
    with engine.connect() as conn:
        assert conn.execute(select(db.withdrawals.c.channel)).scalars().all() == ["website"]
    page.goto(base + "/")  # a fresh visit
    expect(page.get_by_role("heading", name="You have withdrawn from the study")).to_be_visible()

    # Signing out: back to the consent screen, with no account link.
    page.goto(base + "/account")
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("checkbox")).to_have_count(3)
    expect(page.get_by_role("contentinfo").get_by_role("link", name="Your account")).to_have_count(
        0
    )
    assert page.context.cookies() == []
    page.close()


# ---------------------------------------------------------------- a whole game (T3.4)

GAME_S: Final = 180
"""The longest a game may take here: a few seconds a call, and 15 for a vote nobody finishes."""


def sign_up(browser: Browser, base: str, mail: MemoryMailer, email: str) -> Page:
    """A new person, in a browser of their own, through the consent screen and the emailed
    link, at the lobby."""
    page = browser.new_context(viewport=PHONE).new_page()
    page.set_default_timeout(5_000)  # a click on a screen that changed fails fast, and is retried
    page.goto(base + "/")
    expect(page.get_by_role("checkbox")).to_have_count(3)
    for box in page.get_by_role("checkbox").all():
        box.check()
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Email address").fill(email)
    page.get_by_role("button", name="Send sign-in link").click()
    expect(page.get_by_role("heading", name="Check your email")).to_be_visible()
    token = re.search(r"token=([A-Za-z0-9_\-]+)", mail.sent[-1]["text"])
    assert token is not None
    page.goto(f"{base}/sign-in?token={token.group(1)}")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("button", name="Find a table")).to_be_enabled()
    return page


def shown(page: Page, role: Literal["region", "heading", "button"], name: str) -> bool:
    """Whether ``page`` shows it now, without waiting."""
    return page.get_by_role(role, name=name, exact=True).count() > 0


def play_a_move(pages: list[Page], pressed: list[int]) -> None:
    """One step of play, by whoever the screens show can act: a choice or a vote, a call's
    assignment (every card put with the caller, so most calls are wrong and end the game
    fast), run-out's next set, or else Call pressed on the first set offered."""
    for page in pages:
        for name in ("Choose", "Vote"):
            choosing = page.get_by_role("region", name=name, exact=True)
            if choosing.count() > 0 and "You voted for" not in choosing.inner_text():
                choosing.get_by_role("button").first.click()
                return
        if shown(page, "region", "Assign your call"):
            call = page.get_by_role("region", name="Assign your call")
            for row in call.get_by_role("group").all():
                row.get_by_role("button", name="You").click()
            call.get_by_role("button", name="Make the call").click()
            return
        if shown(page, "region", "Name the set to call"):
            sets = page.get_by_role("region", name="Name the set to call")
            sets.get_by_role("button").first.click()
            sets.get_by_role("button", name=re.compile("^Call ")).click()
            return
    for i, page in enumerate(pages):
        if (
            shown(page, "button", "Call a set")
            and page.get_by_role("button", name="Call a set").is_enabled()
        ):
            page.get_by_role("button", name="Call a set").click()
            sets = page.get_by_role("region", name="Call a set")
            sets.get_by_role("button").first.click()
            sets.get_by_role("button", name=re.compile("^Call ")).click()
            pressed.append(i)
            return


def test_six_people_play_a_whole_game(site: Site, browser: Browser) -> None:
    """Six people sign up, sit together through a room, and play a game to its end at phone
    width: an ask, Call pressed and every call assigned, choices and votes, until a team has
    five sets; then each sees the result and answers the note-taking question."""
    base, mail, engine = site
    pages = [sign_up(browser, base, mail, f"player{i}@example.org") for i in range(6)]

    # A room: two open its shared link, three type its code; the game starts with the sixth.
    pages[0].get_by_role("button", name="Make a room for friends").click()
    code = pages[0].get_by_label("Room code").inner_text()
    link = pages[0].get_by_label("Room link").inner_text()
    assert link == f"{base}/?room={code}"
    for i, page in enumerate(pages[1:]):
        if i < 2:
            page.goto(link)
            expect(page.get_by_placeholder("Room code")).to_have_value(code)
        else:
            page.get_by_placeholder("Room code").fill(code.lower())
        page.get_by_role("button", name="Join").click()
    for page in pages:
        expect(page.get_by_role("region", name="Your hand")).to_be_visible()
        expect(page.locator(".seat")).to_have_count(6)
        expect(page.get_by_text("bot", exact=True)).to_have_count(0)  # six people
        expect(page.locator(".seat.you")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]

    # The player whose turn it is asks; everyone sees the ask and its answer.
    asker = next(p for p in pages if p.get_by_role("status").inner_text().startswith("Your turn"))
    asking = asker.get_by_role("region", name="Ask for a card")
    asking.get_by_role("button").first.click()
    asking.get_by_role("group").first.get_by_role("button").first.click()
    asking.get_by_role("button", name=re.compile("^Ask ")).click()
    for page in pages:
        expect(page.get_by_text(re.compile(r" asked .* for the "))).to_be_visible()

    # Calls until the game ends: each pressed, assigned, scored, and the turn chosen.
    pressed: list[int] = []
    deadline = time.monotonic() + GAME_S
    while not shown(pages[0], "region", "Your last game"):
        assert time.monotonic() < deadline, "the game did not end"
        with contextlib.suppress(PlaywrightError):  # the screen changed under a click: again
            play_a_move(pages, pressed)
        pages[0].wait_for_timeout(150)
    assert pressed, "no Call was pressed"

    # The result, the question, and the lobby, for all six.
    for page in pages:
        ending = page.get_by_role("region", name="Your last game")
        expect(ending).to_contain_text(re.compile(r"team won, 5 sets to [0-4]\."))
        expect(
            page.get_by_role("heading", name="Did you take notes during this game?")
        ).to_be_visible()
        page.get_by_role("button", name="No", exact=True).click()
        expect(page.get_by_role("button", name="Find a table")).to_be_enabled()
    deadline = time.monotonic() + 10
    while rows(engine, db.note_answers) != [6]:
        assert time.monotonic() < deadline, "the answers were not written"
        time.sleep(0.1)
    with engine.connect() as conn:
        assert conn.execute(select(db.game_endings.c.completion)).scalars().all() == ["finished"]
        assert set(conn.execute(select(db.note_answers.c.answer)).scalars()) == {"no"}
    for page in pages:
        page.context.close()


# ---------------------------------------------------------------- coming back (T3.6)


class Line:
    """A page's game connection, routed through Playwright so a test can cut it as a network
    drop does (the browser's offline mode leaves open WebSockets alone). While it is cut, a
    new connection reaches nothing: the page hears no hello, as with no network, until the
    line is restored and that attempt fails, so the page tries again."""

    def __init__(self, page: Page) -> None:
        self.offline = False
        self.routes: list[tuple[WebSocketRoute, WebSocketRoute]] = []
        self.waiting: list[WebSocketRoute] = []  # attempts made while cut
        page.route_web_socket(re.compile(r"/ws$"), self._open)

    def _open(self, ws: WebSocketRoute) -> None:
        if self.offline:
            self.waiting.append(ws)  # never connected; closed on restore (closing here hangs)
        else:
            self.routes.append((ws, ws.connect_to_server()))

    def cut(self) -> None:
        """Go offline: the open connection drops, on both sides."""
        self.offline = True
        for page_side, server_side in self.routes:
            server_side.close()
            page_side.close(code=4000, reason="offline")
        self.routes.clear()

    def restore(self) -> None:
        """Come back online: an attempt made while cut fails, and the page's next one works."""
        self.offline = False
        for attempt in self.waiting:
            attempt.close(code=4000, reason="offline")
        self.waiting.clear()


def six_at_a_table(browser: Browser, base: str, mail: MemoryMailer) -> tuple[list[Page], Line]:
    """Six people signed up and seated together through a room, each seeing the table; the
    second one's connection can be cut."""
    pages = [sign_up(browser, base, mail, f"back{i}@example.org") for i in range(6)]
    line = Line(pages[1])
    pages[1].reload()  # its game connection now goes through the line
    expect(pages[1].get_by_role("button", name="Find a table")).to_be_enabled()
    pages[0].get_by_role("button", name="Make a room for friends").click()
    code = pages[0].get_by_label("Room code").inner_text()
    for page in pages[1:]:
        page.get_by_placeholder("Room code").fill(code)
        page.get_by_role("button", name="Join").click()
    for page in pages:
        expect(page.get_by_role("region", name="Your hand")).to_be_visible()
    return pages, line


def test_a_player_who_goes_offline_comes_back_to_the_table_or_is_told(
    site: Site, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R.8.4 in the browser: offline for a moment, the page says it is reconnecting, then shows
    the table again; offline longer than the reconnection time (30 seconds, made 3 here), it
    comes back to the lobby, told that a bot took the seat, and the others see the bot."""
    monkeypatch.setattr(table, "RECONNECT_US", 3 * table.SECOND_US)
    base, mail, engine = site
    pages, line = six_at_a_table(browser, base, mail)
    away = pages[1]

    line.cut()
    expect(away.get_by_text("The connection was lost. Reconnecting…")).to_be_visible()
    line.restore()  # back within a second: the first retry gets through
    expect(away.get_by_role("region", name="Your hand")).to_be_visible()
    expect(away.get_by_text("Reconnecting…")).to_have_count(0)
    deadline = time.monotonic() + 5
    while "reconnected" not in connection_states(engine):
        assert time.monotonic() < deadline, "the server never saw the player come back"
        away.wait_for_timeout(100)

    line.cut()  # and now for longer than the seat is held
    expect(away.get_by_text("The connection was lost. Reconnecting…")).to_be_visible()
    deadline = time.monotonic() + 15
    while not handed_over(engine):
        assert time.monotonic() < deadline, "the seat was never handed over"
        away.wait_for_timeout(200)  # not time.sleep: the routed socket's callbacks need it
    expect(pages[0].get_by_text("bot", exact=True)).to_have_count(1)  # the others see it
    line.restore()
    ending = away.get_by_role("region", name="Your last game")
    expect(ending).to_contain_text("A bot took over your seat while you were away", timeout=20_000)
    expect(away.get_by_role("button", name="Find a table")).to_be_enabled()
    for page in pages:
        page.context.close()


def connection_states(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        data = conn.execute(
            select(db.server_log.c.data).where(db.server_log.c.type == "connection")
        ).scalars()
        return [d["state"] for d in data]


def handed_over(engine: Engine) -> bool:
    with engine.connect() as conn:
        query = select(func.count()).select_from(db.server_log)
        return conn.execute(query.where(db.server_log.c.type == "handover")).scalar_one() > 0


# ---------------------------------------------------------------- the privacy policy (T3.8)


def test_the_privacy_policy_holds_in_the_browser(site: Site, browser: Browser) -> None:
    """Terms and Privacy §2, §4: one cookie, ``fish_session``, httpOnly, 30 days; no request to
    any other site; nothing in local or session storage, IndexedDB or caches. And the terms
    open from the consent screen without losing its ticks."""
    base, mail, _ = site
    context = browser.new_context(viewport=PHONE)
    requested: list[str] = []
    context.on("request", lambda request: requested.append(request.url))
    sockets: list[str] = []
    page = context.new_page()
    page.on("websocket", lambda ws: sockets.append(ws.url))
    page.set_default_timeout(5_000)
    page.goto(base + "/")

    # The agreement line, with both documents a new tab away (the ticks stay).
    boxes = page.get_by_role("checkbox")
    expect(boxes).to_have_count(3)
    for box in boxes.all():
        box.check()
    line = page.locator(".agreement")
    expect(line).to_have_text(
        "By continuing you agree to the Terms of Use and have read the Privacy Policy."
    )
    for name, title in (
        ("Terms of Use", "Fish research study: terms of use"),
        ("Privacy Policy", "Fish research study: privacy policy"),
    ):
        with context.expect_page() as opened:
            line.get_by_role("link", name=name).click()
        tab = opened.value
        expect(tab.get_by_role("heading", level=1)).to_have_text(title)
        assert tab.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
        tab.close()
    for box in boxes.all():
        expect(box).to_be_checked()

    # Sign in, then every page the site has.
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Email address").fill("privacy@example.org")
    page.get_by_role("button", name="Send sign-in link").click()
    expect(page.get_by_role("heading", name="Check your email")).to_be_visible()
    token = re.search(r"token=([A-Za-z0-9_\-]+)", mail.sent[-1]["text"])
    assert token is not None
    page.goto(f"{base}/sign-in?token={token.group(1)}")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("button", name="Find a table")).to_be_enabled()
    footer = page.get_by_role("contentinfo")
    for link, heading in (
        ("Terms of use", "Fish research study: terms of use"),
        ("Privacy policy", "Fish research study: privacy policy"),
        ("Study information", "Fish research study: before you play"),
        ("Your account", "Your account"),
    ):
        footer.get_by_role("link", name=link).click()
        expect(page.get_by_role("heading", level=1)).to_have_text(heading)
    footer.get_by_role("link", name="Fish").click()
    expect(page.get_by_role("button", name="Find a table")).to_be_enabled()

    # One cookie, the session: unreadable by the page, sent only here, for 30 days.
    (cookie,) = context.cookies()
    assert cookie.get("name") == "fish_session"
    assert cookie.get("httpOnly") is True
    assert cookie.get("sameSite") == "Lax"
    assert cookie.get("domain") == "127.0.0.1"
    days = (cookie.get("expires", 0) - time.time()) / 86_400
    assert 29.9 < days <= 30.0
    assert page.evaluate("document.cookie") == ""

    # Nothing stored in the browser, and nothing asked of any other site.
    stored = page.evaluate(
        """async () => ({
            local: localStorage.length,
            session: sessionStorage.length,
            databases: (await indexedDB.databases()).length,
            caches: (await caches.keys()).length,
        })"""
    )
    assert stored == {"local": 0, "session": 0, "databases": 0, "caches": 0}
    assert sockets, "the game connection opened"
    elsewhere = [
        u for u in [*requested, *sockets] if not re.match(r"(http|ws)://127\.0\.0\.1:\d+/", u)
    ]
    assert elsewhere == [], f"requests to other sites: {elsewhere}"
    context.close()


# ---------------------------------------------------------------- drawn at once (T3.7)

WATCH_DRAWING = """
(() => {
  // After the page's own handler for each update returns, the table must already show it:
  // its data-updates count is how many updates the client has drawn (GameState.updates).
  const Native = window.WebSocket;
  const own = Object.getOwnPropertyDescriptor(Native.prototype, "onmessage");
  const drawn = { updates: 0, late: [] };
  window.__drawn = drawn;
  class Watched extends Native {
    set onmessage(handler) {
      own.set.call(this, handler === null ? null : (event) => {
        handler.call(this, event);
        let message;
        try { message = JSON.parse(event.data); } catch { return; }
        if (message.type !== "update") return;
        drawn.updates += 1;
        const table = document.querySelector(".table");
        const shown = table === null ? null : Number(table.dataset.updates);
        if (shown !== drawn.updates) drawn.late.push({ update: drawn.updates, shown });
      });
    }
    get onmessage() { return own.get.call(this); }
  }
  window.WebSocket = Watched;
})();
"""


def test_every_update_is_on_the_page_before_the_next_message_is_read(
    site: Site, browser: Browser
) -> None:
    """T3.7, R.2.6: in six real browsers playing a game, every update the server sends is drawn
    by the time the page has handled it, before the next message is read: no batching, no
    delay. Measured inside each page, so no clock is shared between processes."""
    base, mail, _ = site
    pages = [sign_up(browser, base, mail, f"drawn{i}@example.org") for i in range(6)]
    for page in pages:
        page.add_init_script(WATCH_DRAWING)
        page.reload()
        expect(page.get_by_role("button", name="Find a table")).to_be_enabled()
    pages[0].get_by_role("button", name="Make a room for friends").click()
    code = pages[0].get_by_label("Room code").inner_text()
    for page in pages[1:]:
        page.get_by_placeholder("Room code").fill(code)
        page.get_by_role("button", name="Join").click()
    for page in pages:
        expect(page.get_by_role("region", name="Your hand")).to_be_visible()
    pressed: list[int] = []
    for _ in range(40):
        if shown(pages[0], "region", "Your last game"):
            break
        with contextlib.suppress(PlaywrightError):
            play_a_move(pages, pressed)
        pages[0].wait_for_timeout(150)
    for i, page in enumerate(pages):
        drawn = page.evaluate("window.__drawn")
        assert drawn["late"] == [], f"player {i}: updates drawn late: {drawn['late'][:5]}"
        assert drawn["updates"] >= 5, f"player {i} saw only {drawn['updates']} updates"
    assert pressed, "nobody pressed Call: the game barely moved"
    for page in pages:
        page.context.close()


def test_an_ask_needs_no_scrolling_on_a_laptop_or_a_phone(site: Site, browser: Browser) -> None:
    """D134: at a laptop's 1280 by 800 and a phone's 390 by 844, the player whose turn it is
    sees the latest event, the opponents to ask, every card they may ask for and the button
    that asks, all without scrolling; on a phone with its browser bars showing, all but the
    picker's last lines. Response times set the bots' delays (R.8.8), so a scroll that depends
    on the screen should not be part of an ask."""
    base, mail, _ = site
    pages = [sign_up(browser, base, mail, f"asker{i}@example.org") for i in range(6)]
    pages[0].get_by_role("button", name="Make a room for friends").click()
    code = pages[0].get_by_label("Room code").inner_text()
    for page in pages[1:]:
        page.get_by_placeholder("Room code").fill(code)
        page.get_by_role("button", name="Join").click()
    for page in pages:
        expect(page.get_by_role("region", name="Your hand")).to_be_visible()
    asker = next(p for p in pages if p.get_by_role("status").inner_text().startswith("Your turn"))
    asking = asker.get_by_role("region", name="Ask for a card")
    for screen in ASKING_SCREENS:
        asker.set_viewport_size(screen)
        asker.evaluate("window.scrollTo(0, 0)")
        asking.get_by_role("button", name=re.compile(r"^Opponent ")).first.click()
        asking.get_by_role("group").first.get_by_role("button").first.click()
        confirm = asking.get_by_role("button", name=re.compile(r"^Ask "))
        must_show = [
            asker.get_by_role("region", name="Now"),
            *asking.get_by_role("button", name=re.compile(r"^Opponent ")).all(),
            confirm,
        ]
        if screen != PHONE:
            # With the bars showing, the picker's last lines may run under the bar that holds
            # the button; the button itself stays in view.
            must_show += asking.get_by_role("group").get_by_role("button").all()
        assert len(must_show) > 3
        for item in must_show:
            box = item.bounding_box()
            assert box is not None
            assert box["y"] >= 0, f"{screen}: {item} is above the screen at {box}"
            assert box["y"] + box["height"] <= screen["height"], (
                f"{screen}: {item} is below the screen at {box}"
            )
        assert asker.evaluate("window.scrollY") == 0, f"{screen}: the page scrolled"
        assert asker.evaluate("document.documentElement.scrollWidth") <= screen["width"]
    for page in pages:
        page.context.close()
