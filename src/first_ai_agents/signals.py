"""Reads the structured lines the Advisor ends its analysis with:

    EVIDENCE: PRICE TREND | BULLISH | NVDA is up 8% this month and near its 52-week high.
    (one EVIDENCE line each for PRICE TREND, VALUATION, NEWS, and FILINGS)
    SENTIMENT: BULLISH
    TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.78

Used by the Risk Monitor to check orders against what the Advisor actually
said, and by the dashboard to fill in the agent cards.
"""
import re

_SIGNAL_RE = re.compile(r"TRADE SIGNAL:\s*(BUY|HOLD|SELL)\b(.*)", re.IGNORECASE)
# GPT-4o sometimes writes MIXED for neutral, so it is read as NEUTRAL
_SENTIMENT_RE = re.compile(r"SENTIMENT[^\n:]*:\s*(BULLISH|BEARISH|NEUTRAL|MIXED)", re.IGNORECASE)
_TICKER_RE = re.compile(r"\s*([A-Z][A-Z.\-]{0,9})\b", re.IGNORECASE)
_QTY_RE = re.compile(r"Qty:\s*(\d+)", re.IGNORECASE)
_CONFIDENCE_RE = re.compile(r"Confidence:\s*(\d*\.?\d+)\s*(%?)", re.IGNORECASE)
_LABEL_RE = re.compile(r"Confidence:[^|\n]*?\b(HIGH|MEDIUM|LOW)\b", re.IGNORECASE)


def _strip_markdown(text: str | None) -> str:
    return re.sub(r"[*\[\]]", "", text or "")


def parse_signal(text: str | None) -> dict | None:
    """Reads the last TRADE SIGNAL line.

    Returns action, ticker, qty, confidence (a number from 0 to 1, or None if
    the Advisor gave no number), and label (HIGH/MEDIUM/LOW, used by runs saved
    before confidence became numeric)."""
    matches = list(_SIGNAL_RE.finditer(_strip_markdown(text)))
    if not matches:
        return None
    match = matches[-1]
    rest = match.group(2)

    ticker = _TICKER_RE.match(rest)
    qty = _QTY_RE.search(rest)
    confidence = None
    number = _CONFIDENCE_RE.search(rest)
    if number:
        value = float(number.group(1))
        if number.group(2) or value > 1:  # "78%" or "78" both mean 0.78
            value /= 100
        confidence = min(max(value, 0.0), 1.0)
    label = _LABEL_RE.search(rest)

    return {
        "action": match.group(1).upper(),
        "ticker": ticker.group(1).upper() if ticker and ticker.group(1).upper() != "QTY" else None,
        "qty": int(qty.group(1)) if qty else None,
        "confidence": confidence,
        "label": label.group(1).upper() if label else None,
    }


def parse_sentiment(text: str | None) -> str | None:
    matches = _SENTIMENT_RE.findall(_strip_markdown(text))
    return _lean(matches[-1]) if matches else None


def _lean(word: str) -> str:
    word = word.upper()
    return "NEUTRAL" if word == "MIXED" else word


# The four kinds of evidence the Advisor weighs, in the order the dashboard shows them
EVIDENCE_FACTORS = ("PRICE TREND", "VALUATION", "NEWS", "FILINGS")
_EVIDENCE_RE = re.compile(
    r"EVIDENCE:\s*(PRICE TREND|VALUATION|NEWS|FILINGS)\s*\|\s*(BULLISH|BEARISH|NEUTRAL|MIXED)\s*\|\s*(.+)",
    re.IGNORECASE,
)


def parse_evidence(text: str | None) -> list[dict]:
    """Reads the Advisor's evidence lines, for example

        EVIDENCE: VALUATION | BEARISH | At a P/E of 45, investors pay $45 for each $1 of profit...

    Returns one dict per factor (factor, lean, reason) in EVIDENCE_FACTORS order.
    If a factor appears more than once, the last line wins. Runs saved before the
    Advisor wrote these lines return an empty list."""
    found = {}
    for factor, lean, reason in _EVIDENCE_RE.findall(_strip_markdown(text)):
        found[factor.upper()] = {"factor": factor.upper(), "lean": _lean(lean), "reason": reason.strip()}
    return [found[f] for f in EVIDENCE_FACTORS if f in found]
