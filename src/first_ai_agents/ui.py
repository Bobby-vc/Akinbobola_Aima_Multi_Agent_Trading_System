"""Presentation helpers for the dashboard.

Turns stored runs into the fields shown on the agent cards, and builds the
HTML for the custom components (top bar, pipeline, decision banner). Every
value that comes from an LLM, the user, or the database is escaped here
before it is placed in HTML.
"""
import base64
import html
import json
import math
from datetime import datetime

from first_ai_agents.signals import parse_evidence, parse_sentiment, parse_signal

ADVISOR_COLOR = "#58A6FF"
TRADER_COLOR = "#3DD6C6"
MONITOR_COLOR = "#A371F7"
BUY_COLOR = "#3FB950"
SELL_COLOR = "#F85149"
HOLD_COLOR = "#D29922"
MUTED_COLOR = "#8B98A5"

CSS = """
<style>
:root {
  --aima-surface: #111821; --aima-border: #223041; --aima-text: #E6EDF3; --aima-muted: #8B98A5;
  --aima-buy: #3FB950; --aima-sell: #F85149;
  --aima-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Consolas, monospace;
}
.block-container { padding-top: 1.25rem; max-width: 1280px; }
header[data-testid="stHeader"] { background: transparent; }
.stButton button p, .stFormSubmitButton button p { white-space: nowrap; }
[data-testid="stExpander"] h1, [data-testid="stExpander"] h2 { font-size: 1.2rem; padding-top: .4rem; }
[data-testid="stExpander"] h3, [data-testid="stExpander"] h4 { font-size: 1.02rem; padding-top: .3rem; }

.aima-topbar { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 30px; padding: 14px 20px;
  background: var(--aima-surface); border: 1px solid var(--aima-border); border-radius: 12px; }
.aima-brand { font-weight: 700; font-size: 1.1rem; letter-spacing: .16em; color: var(--aima-text); margin-right: 6px; }
.aima-brand small { display: block; font-weight: 500; font-size: .7rem; letter-spacing: .03em; color: var(--aima-muted); }
.aima-kpi { display: flex; flex-direction: column; gap: 2px; }
.aima-label { font-size: .66rem; font-weight: 600; text-transform: uppercase; letter-spacing: .09em; color: var(--aima-muted); }
.aima-value { font-family: var(--aima-mono); font-size: 1.02rem; color: var(--aima-text); }
.aima-change { font-family: var(--aima-mono); font-size: .78rem; }
.aima-up { color: var(--aima-buy); } .aima-down { color: var(--aima-sell); }
.aima-paper { margin-left: auto; font-size: .66rem; font-weight: 700; letter-spacing: .1em; color: #D29922;
  border: 1px solid #D29922; border-radius: 999px; padding: 3px 10px; }

.aima-pipeline { display: flex; align-items: stretch; gap: 10px; margin: 6px 0 14px; }
.aima-arrow { align-self: center; color: var(--aima-muted); font-size: 1.15rem; }
.aima-card { flex: 1; min-width: 0; background: var(--aima-surface); border: 1px solid var(--aima-border);
  border-top: 3px solid var(--card-accent); border-radius: 12px; padding: 14px 16px; transition: opacity .3s; }
.aima-card.waiting, .aima-card.idle { opacity: .55; }
.aima-card-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.aima-card-name { font-weight: 700; font-size: .78rem; letter-spacing: .12em; color: var(--card-accent); }
.aima-card-kind { font-size: .66rem; color: var(--aima-muted); white-space: nowrap; }
.aima-card-role { font-size: .76rem; color: var(--aima-muted); margin-top: 2px; }
.aima-state { display: flex; align-items: center; gap: 7px; font-size: .74rem; color: var(--aima-muted); margin: 10px 0 8px; }
.aima-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--aima-muted); flex: none; }
.aima-state.working .aima-dot { background: var(--card-accent); animation: aima-pulse 1.1s ease-in-out infinite; }
.aima-state.done .aima-dot { background: var(--aima-buy); }
.aima-state.blocked .aima-dot { background: var(--aima-sell); }
@keyframes aima-pulse { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: .3; transform: scale(.65); } }
.aima-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: .84rem; padding: 3px 0; }
.aima-row .k { color: var(--aima-muted); white-space: nowrap; }
.aima-row .v { font-family: var(--aima-mono); color: var(--aima-text); text-align: right; display: flex; align-items: center; gap: 8px; min-width: 0; }
.aima-note { font-size: .8rem; color: var(--aima-muted); line-height: 1.45; }

.aima-decision { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 20px; padding: 18px 22px; margin-bottom: 10px;
  border-radius: 12px; border: 1px solid var(--d-color);
  background: color-mix(in srgb, var(--d-color) 9%, var(--aima-surface)); }
.aima-decision .verb { font-family: var(--aima-mono); font-weight: 700; font-size: 1.55rem; letter-spacing: .05em; color: var(--d-color); }
.aima-decision .what { font-family: var(--aima-mono); font-size: 1.12rem; color: var(--aima-text); }
.aima-decision .meta { margin-left: auto; text-align: right; font-size: .78rem; color: var(--aima-muted); line-height: 1.5; }
.aima-decision .why { flex-basis: 100%; font-size: .86rem; color: var(--aima-muted); }
.aima-decision .question { flex-basis: 100%; font-size: .74rem; color: var(--aima-muted); }

.aima-steps { display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; margin: -4px 0 14px; }
.aima-step { background: var(--aima-surface); border: 1px solid var(--aima-border); border-radius: 10px;
  padding: 10px 12px; transition: opacity .3s, border-color .3s; }
.aima-step.waiting { opacity: .5; }
.aima-step.working { border-color: #58A6FF; }
.aima-step .s-head { display: flex; align-items: center; gap: 7px; font-weight: 600; font-size: .8rem; color: var(--aima-text); }
.aima-step .s-mark { width: 12px; display: inline-flex; justify-content: center; color: var(--aima-muted); }
.aima-step.done .s-mark { color: var(--aima-buy); }
.aima-step.working .aima-dot { background: #58A6FF; animation: aima-pulse 1.1s ease-in-out infinite; }
.aima-step .s-why { font-size: .74rem; color: var(--aima-muted); margin-top: 4px; line-height: 1.4; }

.aima-term { border-bottom: 1px dotted var(--aima-muted); cursor: help; }

.aima-explain { background: var(--aima-surface); border: 1px solid var(--aima-border); border-radius: 12px;
  padding: 16px 20px; margin-bottom: 10px; }
.aima-explain-head { font-weight: 700; font-size: .95rem; color: var(--aima-text); margin-bottom: 2px; }
.aima-explain-sub { font-size: .78rem; color: var(--aima-muted); margin-bottom: 10px; }
.aima-ev { display: grid; grid-template-columns: 118px 92px 1fr; gap: 4px 14px; align-items: baseline;
  padding: 9px 0; border-top: 1px solid var(--aima-border); font-size: .86rem; }
.aima-ev-factor { font-weight: 600; color: var(--aima-text); }
.aima-ev-lean { font-family: var(--aima-mono); font-size: .78rem; font-weight: 700; }
.aima-ev-reason { color: var(--aima-text); line-height: 1.5; }
.aima-explain-sum { border-top: 1px solid var(--aima-border); padding-top: 10px; margin-top: 2px;
  font-size: .86rem; color: var(--aima-text); line-height: 1.6; }
.aima-explain-sum b { color: var(--aima-text); }
.aima-explain-sum .muted { color: var(--aima-muted); }

.aima-limits { display: grid; grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); gap: 10px; margin: 4px 0 8px; }
.aima-limit { background: var(--aima-surface); border: 1px solid var(--aima-border); border-radius: 10px; padding: 12px 14px; }
.aima-limit .aima-value { font-size: 1.25rem; }

@media (max-width: 760px) {
  .aima-pipeline { flex-direction: column; }
  .aima-arrow { transform: rotate(90deg); }
  .aima-paper { margin-left: 0; }
  .aima-decision .meta { margin-left: 0; text-align: left; }
  .aima-steps { grid-template-columns: repeat(2, 1fr); }
  .aima-ev { grid-template-columns: 1fr auto; }
  .aima-ev-reason { grid-column: 1 / -1; }
}
</style>
"""


def esc(value) -> str:
    return "" if value is None else html.escape(str(value))


def markdown_safe(text: str | None) -> str:
    """Stops dollar amounts in agent output from being rendered as LaTeX math."""
    return (text or "").replace("$", "\\$")


def fmt_time(iso: str | None) -> str:
    if not iso:
        return "—"
    return datetime.fromisoformat(iso).strftime("%b %d, %H:%M UTC")


def _missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def fmt_money(value) -> str:
    return "—" if _missing(value) else f"${float(value):,.2f}"


def fmt_pct(value, signed: bool = True) -> str:
    """+1.23% (or 61% unsigned, for rates); a dash for missing values."""
    if _missing(value):
        return "—"
    return f"{float(value):+.2%}" if signed else f"{float(value):.0%}"


def fmt_confidence(signal: dict | None) -> str:
    """0.78 for numeric confidence; HIGH/MEDIUM/LOW for runs saved before it was numeric."""
    if not signal:
        return "—"
    if signal["confidence"] is not None:
        return f"{signal['confidence']:.2f}"
    return signal["label"] or "—"


# --- plain-English glossary ---
# Each term: (name shown in the glossary, what it means, why it matters).
# Written here, not by the LLM, so the definitions are always the same and always right.

GLOSSARY = {
    "price trend": ("Price trend",
                    "How the stock's price has moved recently, and where it sits between its lowest and "
                    "highest price of the past year (its 52-week range).",
                    "A stock near its yearly high has momentum; one near its low may be a bargain, or may "
                    "be in trouble."),
    "52-week range": ("52-week range",
                      "The lowest and highest prices the stock traded at over the past year.",
                      "It shows whether today's price is high or low compared with the recent past."),
    "valuation": ("Valuation",
                  "How expensive the stock is compared with the profit the company makes. The usual "
                  "measure is the P/E ratio.",
                  "A great company can still be a poor buy if its shares already cost too much."),
    "p/e ratio": ("P/E ratio",
                  "Price-to-earnings ratio: the share price divided by one year of profit per share. A P/E "
                  "of 20 means investors pay $20 for every $1 of yearly profit.",
                  "A high P/E means investors expect fast growth. If that growth doesn't come, the price "
                  "can fall hard."),
    "news": ("News sentiment",
             "Whether recent headlines about the company are mostly good, mostly bad, or mixed.",
             "News moves prices in the short term, and shows what other investors are reacting to."),
    "filings": ("SEC filings (10-K, 10-Q)",
                "Reports every public U.S. company must file with the Securities and Exchange Commission. "
                "The 10-K is the yearly report and the 10-Q the quarterly one.",
                "They are the company's own legally required account of its results and of the risks it "
                "faces, so they are harder to spin than headlines."),
    "sentiment": ("Bullish, bearish, neutral",
                  "Bullish means expecting the price to rise; bearish means expecting it to fall; neutral "
                  "means no clear direction.",
                  "The Advisor tags each kind of evidence this way, then weighs them together."),
    "confidence": ("Confidence",
                   "The Advisor's own 0 to 1 rating of how strong the evidence is: 0.80 or more when all "
                   "four kinds of evidence agree, 0.50 to 0.79 when they're mixed but lean one way, and "
                   "below 0.50 when they're weak or contradict each other.",
                   "It decides whether the Trader is allowed to act on the signal."),
    "threshold": ("Confidence threshold",
                  "The lowest confidence at which the Trader may place an order. The default is 0.70.",
                  "It's a safety rule: weak or mixed signals don't turn into trades."),
    "risk monitor": ("Risk Monitor",
                     "Fixed rules written in code, with no AI, that check every order: how many shares, how "
                     "many trades a day, and how much of the account goes into one stock.",
                     "Like the risk desk at a real trading firm, it stops mistakes no matter how confident "
                     "the AI is."),
    "pre-trade check": ("Pre-trade check",
                        "The Risk Monitor's check of an order against its limits, before the order is sent.",
                        "A bad order is stopped before it can do any damage."),
    "post-run checks": ("Post-run checks",
                        "After each run, the Risk Monitor updates the status of recent orders and flags "
                        "positions that have lost a lot of value.",
                        "Problems get noticed even when nobody is watching the account."),
    "fill price": ("Fill price",
                   "The price an order actually traded at.",
                   "It can differ a little from the last price shown, because prices move between quotes."),
    "position": ("Position",
                 "Shares of a company the account owns right now.",
                 "Each position gains or loses value as its stock price moves."),
    "paper trading": ("Paper trading",
                      "Trading with simulated money at real market prices, through Alpaca's practice account.",
                      "You can test a strategy without risking real money."),
    "hit rate": ("Hit rate",
                 "The share of BUY and SELL signals that went the right way: a BUY is a hit if the stock "
                 "rose, a SELL if it fell.",
                 "It's the simplest test of whether the signals beat a coin flip, but it needs about 20 "
                 "signals or more before it means much."),
    "s&p 500": ("S&P 500 benchmark",
                "The S&P 500 is an index of 500 large U.S. companies. AIMA compares each signal with SPY, a "
                "fund that tracks it.",
                "If the signals can't beat simply buying the whole market, they aren't adding value."),
}

# Dashboard labels that point at a glossary entry under another name
_TERM_ALIASES = {"price": "price trend", "news sentiment": "news",
                 "sec filings": "filings", "bullish": "sentiment", "bearish": "sentiment",
                 "neutral": "sentiment", "positions": "position", "warnings": "post-run checks"}


def term(label: str, key: str | None = None) -> str:
    """The label, escaped, with its plain-English definition shown on hover if it has one."""
    key = (key or label).lower()
    entry = GLOSSARY.get(_TERM_ALIASES.get(key, key))
    if not entry:
        return esc(label)
    return f'<span class="aima-term" title="{esc(entry[1] + " " + entry[2])}">{esc(label)}</span>'


def glossary_markdown() -> str:
    """The whole glossary as a Markdown list, for the "Key terms" panel."""
    return "\n".join(f"- **{name}:** {meaning} *Why it matters:* {why}"
                     for name, meaning, why in GLOSSARY.values()).replace("$", "\\$")


# --- the run view shown on the cards ---

def build_run_view(run, trades, events, stock: dict | None) -> dict:
    """Combines a crew run with the trades and monitor events recorded while it ran.

    The decision comes from what was recorded (an order, a block, a failure),
    not from the Trader's own description of what it did."""
    ticker = (run["ticker"] or "").upper()
    signal = parse_signal(run["analysis"]) or parse_signal(run["trade_signal"])
    recorded = bool(run["started_at"])
    run_trades = [t for t in trades if (t["ticker"] or "").upper() == ticker] or list(trades)
    trade = run_trades[-1] if run_trades else None

    blocks = [e for e in events if e["level"] == "block"]
    warnings = [e for e in events if e["level"] == "warning"]
    checked = any(e["category"] == "check" for e in events)

    if trade and trade["status"] == "blocked":
        kind = "blocked"
    elif trade and trade["status"] == "failed":
        kind = "failed"
    elif trade:
        kind = trade["side"]
    elif signal and recorded:
        kind = "hold"
    elif signal:
        kind = signal["action"].lower()  # older runs only have the Advisor's signal
    else:
        kind = "none"

    return {
        "id": run["id"],
        "ticker": ticker,
        "question": run["question"],
        "experience": run["experience"],
        "run_at": run["run_at"],
        "recorded": recorded,
        "signal": signal,
        "threshold": run["threshold"],
        "sentiment": parse_sentiment(run["analysis"]),
        "evidence": parse_evidence(run["analysis"]),
        "price": (stock or {}).get("currentPrice"),
        "closes": (stock or {}).get("closes") or [],
        "trade": trade,
        "kind": kind,
        "block_reason": blocks[-1]["message"] if blocks else None,
        "warnings": [w["message"] for w in warnings],
        "checked": checked,
    }


# --- HTML builders ---

def sparkline_svg(values: list[float], width: int = 84, height: int = 22) -> str:
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    span = (high - low) or 1
    step = width / (len(values) - 1)
    points = " ".join(
        f"{i * step:.1f},{height - 2 - (v - low) / span * (height - 4):.1f}" for i, v in enumerate(values)
    )
    color = BUY_COLOR if values[-1] >= values[0] else SELL_COLOR
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}"><polyline points="{points}" fill="none" stroke="{color}" '
           f'stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/></svg>')
    # st.html strips inline <svg>, so the sparkline is embedded as an image
    encoded = base64.b64encode(svg.encode()).decode()
    return (f'<img src="data:image/svg+xml;base64,{encoded}" width="{width}" height="{height}" '
            f'alt="5-day price trend">')


def topbar_html(snapshots) -> str:
    parts = ['<div class="aima-topbar">',
             '<div class="aima-brand">AIMA<small>Multi-Agent Trading System</small></div>']
    if not snapshots:
        parts.append('<div class="aima-note">No account data yet. Click <b>Sync</b> to load it from Alpaca.</div>')
    else:
        latest = snapshots[0]
        value = float(latest["portfolio_value"])
        change = ""
        if len(snapshots) > 1 and float(snapshots[1]["portfolio_value"]):
            previous = float(snapshots[1]["portfolio_value"])
            diff = value - previous
            css, arrow = ("aima-up", "▲") if diff >= 0 else ("aima-down", "▼")
            change = f' <span class="aima-change {css}">{arrow} {diff:+,.2f} ({diff / previous:+.2%})</span>'
        positions = len(json.loads(latest["positions_json"] or "[]"))
        for label, body in (
            ("Portfolio value", f"{fmt_money(value)}{change}"),
            ("Cash", fmt_money(latest["cash"])),
            ("Buying power", fmt_money(latest["buying_power"])),
            ("Positions", str(positions)),
            ("Synced", esc(fmt_time(latest["snapped_at"]))),
        ):
            parts.append(f'<div class="aima-kpi"><span class="aima-label">{label}</span>'
                         f'<span class="aima-value">{body}</span></div>')
    parts.append('<span class="aima-paper">PAPER TRADING</span></div>')
    return "".join(parts)


_STATE_LABELS = {
    "idle": "Ready", "waiting": "Waiting", "working": "Working…", "done": "Done", "blocked": "Blocked an order",
}


def card_html(name: str, kind: str, role: str, color: str, state: str,
              rows=(), note: str = "") -> str:
    """rows are (label, value_html) pairs; value_html must already be escaped."""
    body = "".join(f'<div class="aima-row"><span class="k">{term(k)}</span><span class="v">{v}</span></div>'
                   for k, v in rows)
    if note:
        body += f'<div class="aima-note">{note}</div>'
    return (f'<div class="aima-card {state}" style="--card-accent:{color}">'
            f'<div class="aima-card-head"><span class="aima-card-name">{name}</span>'
            f'<span class="aima-card-kind">{kind}</span></div>'
            f'<div class="aima-card-role">{role}</div>'
            f'<div class="aima-state {state}"><span class="aima-dot"></span>{_STATE_LABELS[state]}</div>'
            f'{body}</div>')


def pipeline_html(cards: list[str]) -> str:
    arrow = '<div class="aima-arrow" aria-hidden="true">→</div>'
    return f'<div class="aima-pipeline">{arrow.join(cards)}</div>'


_ADVISOR = ("ADVISOR", "LLM agent", "Reads price data and news, then issues a signal")
_TRADER = ("TRADER", "LLM agent", "Checks the portfolio and decides whether to trade")
_MONITOR = ("MONITOR", "Rule-based", "Enforces risk limits on every order")


def idle_pipeline_html() -> str:
    note = "Ask a question above to start a run."
    return pipeline_html([
        card_html(*_ADVISOR, ADVISOR_COLOR, "idle", note=note),
        card_html(*_TRADER, TRADER_COLOR, "idle"),
        card_html(*_MONITOR, MONITOR_COLOR, "idle"),
    ])


def live_pipeline_html(completed_tasks: int, ticker: str) -> str:
    """Pipeline while a run is in progress. completed_tasks counts finished crew tasks."""
    t = esc(ticker)
    if completed_tasks == 0:
        states = ("working", "waiting", "waiting")
        notes = (f"Researching {t}: price, news, and SEC filings…", "Waiting for the Advisor's signal.",
                 "Standing by to check any order.")
    elif completed_tasks == 1:
        states = ("done", "working", "working")
        notes = ("Signal sent to the Trader.", "Reviewing the signal and portfolio…",
                 "Checking any order against the risk limits.")
    else:
        states = ("done", "done", "working")
        notes = ("Signal sent to the Trader.", "Decision made.",
                 "Updating order statuses and checking positions…")
    return pipeline_html([
        card_html(*_ADVISOR, ADVISOR_COLOR, states[0], note=notes[0]),
        card_html(*_TRADER, TRADER_COLOR, states[1], note=notes[1]),
        card_html(*_MONITOR, MONITOR_COLOR, states[2], note=notes[2]),
    ])


# --- step-by-step progress while a run is in progress ---
# (key, label, why it matters, the tool that marks the step)

_STEPS = (
    ("price", "Checking the price", "Where the stock trades today compared with its past year.",
     "get stock price data"),
    ("news", "Reading the news", "What other investors are reacting to right now.", "get stock news"),
    ("filings", "Searching SEC filings", "The company's own reports of its risks and results.",
     "search sec filings"),
    ("weigh", "Weighing the evidence", "Deciding BUY, SELL, or HOLD, and how confident to be.", None),
    ("trader", "Trader decides", "Checks the portfolio and whether the confidence clears the threshold.",
     "check portfolio"),
    ("risk", "Risk check", "Fixed rules check any order, then the account is reviewed.",
     "execute paper trade"),
)
_ADVISOR_TOOLS = ("get stock price data", "get stock news", "search sec filings")


def new_progress() -> dict:
    """Progress of a live run. Updated from CrewAI's events and read by live_steps_html."""
    return {"completed": 0, "done": False, "error": None, "running": {}, "used": set()}


def _tool_key(name: str | None) -> str:
    return (name or "").replace("_", " ").strip().lower()


def record_tool(progress: dict, tool_name: str | None, started: bool) -> None:
    """Counts a tool call starting or ending (finished or failed). Tools can run in parallel."""
    key = _tool_key(tool_name)
    running = progress["running"]
    if started:
        running[key] = running.get(key, 0) + 1
        progress["used"].add(key)
    else:
        running[key] = max(running.get(key, 0) - 1, 0)


def step_states(progress: dict) -> dict:
    """waiting, working, or done for each step."""
    completed, running, used = progress["completed"], progress["running"], progress["used"]

    def tool_state(tool):
        if completed >= 1 or (tool in used and not running.get(tool)):
            return "done"
        return "working" if running.get(tool) else "waiting"

    states = {key: tool_state(tool) for key, _, _, tool in _STEPS[:3]}
    advisor_busy = any(running.get(t) for t in _ADVISOR_TOOLS)
    if completed >= 1:
        states["weigh"] = "done"
    elif any(t in used for t in _ADVISOR_TOOLS) and not advisor_busy:
        states["weigh"] = "working"
    else:
        states["weigh"] = "waiting"
    states["trader"] = "done" if completed >= 2 else "working" if completed == 1 else "waiting"
    if progress["done"]:
        states["risk"] = "done"
    elif completed >= 2 or "execute paper trade" in used:
        states["risk"] = "working"
    else:
        states["risk"] = "waiting"
    return states


_STEP_MARKS = {"done": "✓", "working": '<span class="aima-dot"></span>', "waiting": "○"}


def live_steps_html(progress: dict) -> str:
    states = step_states(progress)
    items = "".join(
        f'<div class="aima-step {states[key]}"><div class="s-head"><span class="s-mark">'
        f'{_STEP_MARKS[states[key]]}</span>{esc(label)}</div><div class="s-why">{esc(why)}</div></div>'
        for key, label, why, _ in _STEPS
    )
    return f'<div class="aima-steps">{items}</div>'


def _colored(text: str, color: str) -> str:
    return f'<span style="color:{color}">{esc(text)}</span>'


_SENTIMENT_COLORS = {"BULLISH": BUY_COLOR, "BEARISH": SELL_COLOR, "NEUTRAL": HOLD_COLOR}
_ACTION_COLORS = {"BUY": BUY_COLOR, "SELL": SELL_COLOR, "HOLD": HOLD_COLOR}


def _confidence_html(signal: dict, threshold: float | None) -> str:
    """Green when the confidence meets the threshold, amber when it falls short."""
    confidence = signal.get("confidence")
    if confidence is None or threshold is None:
        return esc(fmt_confidence(signal or None))
    return _colored(fmt_confidence(signal), BUY_COLOR if confidence >= threshold else HOLD_COLOR)


def run_pipeline_html(view: dict) -> str:
    signal = view["signal"] or {}
    action = signal.get("action")

    advisor_rows = [
        ("Sentiment", _colored(view["sentiment"].title(), _SENTIMENT_COLORS[view["sentiment"]])
         if view["sentiment"] else "—"),
        ("Signal", _colored(f"{action} {view['ticker']}", _ACTION_COLORS[action]) if action else "—"),
        ("Confidence", _confidence_html(signal, view["threshold"])),
        ("Threshold", f"{view['threshold']:.2f}" if view["threshold"] is not None else "—"),
        ("Price", f"{sparkline_svg(view['closes'])}{fmt_money(view['price'])}"),
    ]
    advisor = card_html(*_ADVISOR, ADVISOR_COLOR, "done", advisor_rows)

    trade, kind = view["trade"], view["kind"]
    if not view["recorded"]:
        trader = card_html(*_TRADER, TRADER_COLOR, "done",
                           note="Order details were not recorded for runs before the Risk Monitor was added.")
        monitor = card_html(*_MONITOR, MONITOR_COLOR, "done", note="Not recorded for this run.")
        return pipeline_html([advisor, trader, monitor])

    if trade:
        order = f"{trade['side'].upper()} {trade['qty']} {trade['ticker']}"
        trader_rows = [
            ("Decision", _colored("BLOCKED" if kind == "blocked" else "FAILED" if kind == "failed" else "EXECUTE",
                                  MONITOR_COLOR if kind == "blocked" else SELL_COLOR if kind == "failed" else BUY_COLOR)),
            ("Order", esc(order)),
            ("Status", esc(trade["status"])),
            ("Fill price", fmt_money(trade["filled_avg_price"])),
        ]
    else:
        trader_rows = [("Decision", _colored("HOLD", HOLD_COLOR)), ("Order", "None placed")]
    trader = card_html(*_TRADER, TRADER_COLOR, "done", trader_rows)

    if kind == "blocked":
        monitor = card_html(*_MONITOR, MONITOR_COLOR, "blocked", note=esc(view["block_reason"] or "Order blocked."))
    else:
        pre_trade = "Passed" if trade else "No order"
        warnings = len(view["warnings"])
        monitor_rows = [
            ("Pre-trade check", _colored(pre_trade, BUY_COLOR) if trade else pre_trade),
            ("Post-run checks", "Done" if view["checked"] else "Did not run"),
            ("Warnings", _colored(str(warnings), HOLD_COLOR) if warnings else "0"),
        ]
        note = "<br>".join(esc(w) for w in view["warnings"][:3])
        monitor = card_html(*_MONITOR, MONITOR_COLOR, "done", monitor_rows, note=note)
    return pipeline_html([advisor, trader, monitor])


def _hold_reason(signal: dict, threshold: float | None) -> str:
    action, confidence = esc(signal["action"]), signal["confidence"]
    if signal["action"] == "HOLD":
        return f"The Advisor's signal was HOLD (confidence {esc(fmt_confidence(signal))}), so no order was placed."
    if confidence is None or threshold is None:
        return (f"The Advisor signaled {action} with confidence {esc(fmt_confidence(signal))}, "
                f"and the Trader did not place an order.")
    if confidence < threshold:
        return (f"The Advisor signaled {action} with confidence {confidence:.2f}, below the "
                f"{threshold:.2f} threshold, so no order was placed.")
    return (f"The Advisor signaled {action} with confidence {confidence:.2f}, which meets the "
            f"{threshold:.2f} threshold, but the Trader did not place an order. See the Trader report.")


_DECISION_STYLE = {
    "buy": ("BUY", BUY_COLOR), "sell": ("SELL", SELL_COLOR), "hold": ("HOLD", HOLD_COLOR),
    "blocked": ("BLOCKED", MONITOR_COLOR), "failed": ("FAILED", SELL_COLOR), "none": ("NO SIGNAL", MUTED_COLOR),
}


def decision_html(view: dict) -> str:
    verb, color = _DECISION_STYLE[view["kind"]]
    signal, trade, ticker = view["signal"] or {}, view["trade"], esc(view["ticker"])

    if trade:
        price = trade["filled_avg_price"] or view["price"]
        price_label = "fill" if trade["filled_avg_price"] else "last"
        what = f"{esc(trade['qty'])} × {esc(trade['ticker'])} @ {fmt_money(price)} <small>{price_label}</small>"
    else:
        what = f"{ticker} @ {fmt_money(view['price'])} <small>last</small>"

    meta = []
    if signal:
        threshold = f" · threshold {view['threshold']:.2f}" if view["threshold"] is not None else ""
        meta.append(f"Confidence {esc(fmt_confidence(signal))}{threshold}")
    if trade and view["kind"] in ("buy", "sell"):
        meta.append(f"Order {esc(trade['status'])}")

    if view["kind"] == "blocked":
        why = f"The Risk Monitor stopped this order: {esc(view['block_reason'])}"
    elif view["kind"] == "failed":
        why = "The order could not be submitted to Alpaca. See the Trader report for the error."
    elif view["kind"] == "hold" and signal:
        why = _hold_reason(signal, view["threshold"])
    elif view["kind"] == "none":
        why = "No trade signal was found in the Advisor's analysis."
    elif not view["recorded"]:
        why = "This is the Advisor's signal. Order details were not recorded for this run."
    else:
        why = ""

    return (f'<div class="aima-decision" style="--d-color:{color}">'
            f'<span class="verb">{verb}</span><span class="what">{what}</span>'
            f'<span class="meta">{"<br>".join(meta)}</span>'
            + (f'<span class="why">{why}</span>' if why else "")
            + f'<span class="question">“{esc(view["question"])}” · {esc((view["experience"] or "").title())} · '
              f'{esc(fmt_time(view["run_at"]))}</span></div>')


_FACTOR_LABELS = {"PRICE TREND": "Price trend", "VALUATION": "Valuation", "NEWS": "News", "FILINGS": "SEC filings"}
_LEAN_LABELS = {"BULLISH": "▲ Bullish", "BEARISH": "▼ Bearish", "NEUTRAL": "● Neutral"}
_RUBRIC = ("Its rule of thumb: 0.80 or more when all four kinds of evidence agree, 0.50 to 0.79 when "
           "they're mixed but lean one way, below 0.50 when they're weak or contradict each other.")


def _evidence_summary(evidence: list[dict], action: str | None) -> str:
    up = sum(e["lean"] == "BULLISH" for e in evidence)
    down = sum(e["lean"] == "BEARISH" for e in evidence)
    flat = len(evidence) - up - down
    n = len(evidence)
    if action == "BUY":
        return f"{up} of {n} kinds of evidence point up."
    if action == "SELL":
        return f"{down} of {n} kinds of evidence point down."
    return f"The evidence was mixed: {up} up, {down} down, {flat} neutral."


def _next_step(view: dict) -> str:
    """What happened after the Advisor's signal, and why that rule exists."""
    signal, threshold, kind = view["signal"] or {}, view["threshold"], view["kind"]
    confidence = signal.get("confidence")
    if kind == "blocked":
        return ("<b>What happened next:</b> the signal was strong enough to trade, but the " + term("Risk Monitor") +
                f" blocked the order: {esc(view['block_reason'] or 'it broke a risk limit')}. "
                "Its limits are fixed rules, like a trading firm's risk desk, and no AI can override them.")
    if kind == "failed":
        return "<b>What happened next:</b> the Trader tried to place the order, but Alpaca could not accept it."
    if kind in ("buy", "sell") and view["recorded"]:
        met = f" {confidence:.2f} met the {threshold:.2f} threshold, so" if confidence is not None and threshold is not None else ""
        return (f"<b>What happened next:</b>{met} the Trader placed the order, after the " + term("Risk Monitor") +
                " checked it against its limits.")
    if signal.get("action") == "HOLD":
        return ("<b>What happened next:</b> HOLD means the evidence didn't justify buying or selling, "
                "so no order was placed.")
    if confidence is not None and threshold is not None and confidence < threshold:
        return (f"<b>What happened next:</b> {confidence:.2f} is below the {threshold:.2f} " + term("threshold") +
                ", so the Trader held. The threshold is a safety rule: weak or mixed signals don't become trades.")
    return ""


def explain_html(view: dict) -> str:
    """The "Why the Advisor said ..." card: each kind of evidence in plain English, then
    how it adds up to the confidence score and what the system did with it."""
    evidence = view.get("evidence") or []
    if not evidence:
        return ('<div class="aima-explain"><div class="aima-explain-sub">The plain-English breakdown of '
                'the evidence appears for runs made from December 2026 on. Run the agents to see it.'
                '</div></div>')
    signal = view["signal"] or {}
    action = signal.get("action")
    head = f"Why the Advisor said {esc(action)}" if action else "What the Advisor found"

    rows = "".join(
        f'<div class="aima-ev"><span class="aima-ev-factor">'
        f'{term(_FACTOR_LABELS[e["factor"]], e["factor"].lower())}</span>'
        f'<span class="aima-ev-lean" style="color:{_SENTIMENT_COLORS[e["lean"]]}">{_LEAN_LABELS[e["lean"]]}</span>'
        f'<span class="aima-ev-reason">{esc(e["reason"])}</span></div>'
        for e in evidence
    )

    summary = esc(_evidence_summary(evidence, action))
    if signal.get("confidence") is not None:
        summary += (f" That's why the Advisor rated its " + term("confidence") +
                    f" <b>{signal['confidence']:.2f}</b>. <span class=\"muted\">{esc(_RUBRIC)}</span>")
    next_step = _next_step(view)
    if next_step:
        summary += f"<br>{next_step}"

    return (f'<div class="aima-explain"><div class="aima-explain-head">{head}</div>'
            f'<div class="aima-explain-sub">The Advisor weighs four kinds of evidence. '
            f'Hover over an underlined term to see what it means.</div>'
            f'{rows}<div class="aima-explain-sum">{summary}</div></div>')


def limits_html(limits: dict) -> str:
    items = (
        (f"{limits['max_qty_per_order']}", "Max shares per order"),
        (f"{limits['max_trades_per_day']}", "Max trades per day"),
        (f"{limits['max_order_pct_of_cash']:.0%}", "Max buy, share of cash"),
        (f"{limits['max_position_pct_of_portfolio']:.0%}", "Max position size"),
        (f"{limits['position_loss_alert_pct']:.0%}", "Loss alert threshold"),
    )
    return '<div class="aima-limits">' + "".join(
        f'<div class="aima-limit"><div class="aima-value">{esc(v)}</div><div class="aima-label">{esc(k)}</div></div>'
        for v, k in items) + "</div>"


# --- table cell styles (pandas Styler) ---

def pnl_style(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return f"color: {BUY_COLOR}" if number > 0 else f"color: {SELL_COLOR}" if number < 0 else ""


_STATUS_COLORS = {
    "filled": BUY_COLOR, "blocked": MONITOR_COLOR, "failed": SELL_COLOR, "rejected": SELL_COLOR,
    "canceled": MUTED_COLOR, "expired": MUTED_COLOR, "buy": BUY_COLOR, "sell": SELL_COLOR, "hold": HOLD_COLOR,
    "block": MONITOR_COLOR, "warning": HOLD_COLOR, "info": MUTED_COLOR,
}


def label_style(value) -> str:
    color = _STATUS_COLORS.get(str(value).lower())
    return f"color: {color}; font-weight: 600" if color else ""
