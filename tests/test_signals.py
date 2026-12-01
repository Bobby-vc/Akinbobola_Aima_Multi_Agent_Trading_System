import pytest

from first_ai_agents.signals import parse_evidence, parse_sentiment, parse_signal


@pytest.mark.parametrize("text, action, ticker, qty, confidence", [
    ("TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.78", "BUY", "NVDA", 5, 0.78),
    ("**TRADE SIGNAL:** [SELL] tsla | Qty: 5 | Confidence: [0.6]", "SELL", "TSLA", 5, 0.6),
    ("TRADE SIGNAL: HOLD AAPL | Qty: 5 | Confidence: 78%", "HOLD", "AAPL", 5, 0.78),
    ("TRADE SIGNAL: BUY MSFT | Confidence: 85", "BUY", "MSFT", None, 0.85),
    ("TRADE SIGNAL: BUY X | Confidence: 1.4", "BUY", "X", None, 0.014),
    ("TRADE SIGNAL: BUY | Qty: 5 | Confidence: .9", "BUY", None, 5, 0.9),
    ("TRADE SIGNAL: [BUY/HOLD/SELL] X\nlater\nTRADE SIGNAL: SELL AMD | Qty: 3 | Confidence: 0.55",
     "SELL", "AMD", 3, 0.55),
])
def test_numeric_signals(text, action, ticker, qty, confidence):
    signal = parse_signal(text)
    assert (signal["action"], signal["ticker"], signal["qty"]) == (action, ticker, qty)
    assert signal["confidence"] == pytest.approx(confidence)


def test_label_only_signals_from_older_runs():
    signal = parse_signal("TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: MEDIUM")
    assert signal["confidence"] is None
    assert signal["label"] == "MEDIUM"


def test_confidence_with_both_number_and_label():
    signal = parse_signal("TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.82 (HIGH)")
    assert signal["confidence"] == pytest.approx(0.82)
    assert signal["label"] == "HIGH"


def test_no_signal():
    assert parse_signal("no signal here") is None
    assert parse_signal(None) is None


@pytest.mark.parametrize("text, expected", [
    ("SENTIMENT: [NEUTRAL]", "NEUTRAL"),
    ("**Sentiment Summary:** Bullish overall", "BULLISH"),
    ("the market is not bullish", None),
])
def test_parse_sentiment(text, expected):
    assert parse_sentiment(text) == expected


ANALYSIS_WITH_EVIDENCE = """Some analysis first.
EVIDENCE: VALUATION | bearish | At a P/E of 45, investors pay $45 for every $1 of yearly profit.
**EVIDENCE:** PRICE TREND | BULLISH | Up 8% this month, near its 52-week high.
EVIDENCE: NEWS | NEUTRAL | Headlines were mixed.
EVIDENCE: FILINGS | BULLISH | The 10-Q filed 2026-08-26 shows revenue up 20%.
SENTIMENT: BULLISH
TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.72"""


def test_parse_evidence_returns_factors_in_display_order():
    evidence = parse_evidence(ANALYSIS_WITH_EVIDENCE)
    assert [e["factor"] for e in evidence] == ["PRICE TREND", "VALUATION", "NEWS", "FILINGS"]
    assert evidence[1] == {"factor": "VALUATION", "lean": "BEARISH",
                           "reason": "At a P/E of 45, investors pay $45 for every $1 of yearly profit."}


def test_parse_evidence_ignores_the_template_and_keeps_the_last_line():
    text = ("EVIDENCE: NEWS | [BULLISH/BEARISH/NEUTRAL] | [one sentence]\n"
            "EVIDENCE: NEWS | BEARISH | First take.\nEVIDENCE: NEWS | BULLISH | Final take.")
    assert parse_evidence(text) == [{"factor": "NEWS", "lean": "BULLISH", "reason": "Final take."}]


@pytest.mark.parametrize("text", [None, "", "TRADE SIGNAL: BUY NVDA | Confidence: 0.7"])
def test_older_runs_have_no_evidence(text):
    assert parse_evidence(text) == []


def test_mixed_is_read_as_neutral():
    text = "EVIDENCE: NEWS | MIXED | Good and bad headlines.\nSENTIMENT: MIXED"
    assert parse_evidence(text)[0]["lean"] == "NEUTRAL"
    assert parse_sentiment(text) == "NEUTRAL"
