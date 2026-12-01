import pytest

from first_ai_agents import ui
from first_ai_agents.signals import parse_signal


def make_run(**overrides):
    run = {
        "id": 1, "ticker": "NVDA", "question": "Is NVDA a buy?", "experience": "beginner",
        "run_at": "2026-11-04T12:01:00", "started_at": "2026-11-04T12:00:00", "threshold": 0.7,
        "analysis": "SENTIMENT: BULLISH\nTRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.78",
        "trade_signal": "Report",
    }
    run.update(overrides)
    return run


def make_trade(status, side="buy", ticker="NVDA"):
    return {"ticker": ticker, "side": side, "qty": 5, "status": status, "filled_avg_price": None}


def view_for(run=None, trades=(), events=()):
    return ui.build_run_view(run or make_run(), list(trades), list(events), stock=None)


@pytest.mark.parametrize("run, trades, events, kind", [
    (make_run(), [make_trade("filled")], [], "buy"),
    (make_run(), [make_trade("accepted", side="sell")], [], "sell"),
    (make_run(), [make_trade("blocked")], [{"level": "block", "category": "order", "message": "Too big"}], "blocked"),
    (make_run(), [make_trade("failed")], [], "failed"),
    (make_run(), [], [], "hold"),
    (make_run(analysis="No signal"), [], [], "none"),
    (make_run(started_at=None), [], [], "buy"),  # older runs fall back to the Advisor's signal
])
def test_decision_kind(run, trades, events, kind):
    assert view_for(run, trades, events)["kind"] == kind


@pytest.mark.parametrize("analysis, expected", [
    ("TRADE SIGNAL: BUY NVDA | Confidence: 0.62", "confidence 0.62, below the 0.70 threshold"),
    ("TRADE SIGNAL: BUY NVDA | Confidence: 0.82", "meets the 0.70 threshold, but the Trader did not place an order"),
    ("TRADE SIGNAL: HOLD NVDA | Confidence: 0.55", "The Advisor's signal was HOLD (confidence 0.55)"),
    ("TRADE SIGNAL: BUY NVDA | Confidence: LOW", "with confidence LOW, and the Trader did not place an order"),
])
def test_hold_explains_the_threshold(analysis, expected):
    assert expected in ui.decision_html(view_for(make_run(analysis=analysis)))


def test_banner_shows_confidence_and_threshold():
    html = ui.decision_html(view_for(trades=[make_trade("filled")]))
    assert "Confidence 0.78 · threshold 0.70" in html


def test_confidence_color_reflects_the_threshold():
    above = ui.run_pipeline_html(view_for(make_run(threshold=0.7)))
    below = ui.run_pipeline_html(view_for(make_run(threshold=0.9)))
    assert f'color:{ui.BUY_COLOR}">0.78' in above
    assert f'color:{ui.HOLD_COLOR}">0.78' in below


@pytest.mark.parametrize("text, expected", [
    ("TRADE SIGNAL: BUY X | Confidence: 0.6", "0.60"),
    ("TRADE SIGNAL: BUY X | Confidence: MEDIUM", "MEDIUM"),
    ("TRADE SIGNAL: BUY X", "—"),
])
def test_fmt_confidence(text, expected):
    assert ui.fmt_confidence(parse_signal(text)) == expected
    assert ui.fmt_confidence(None) == "—"


def test_blocked_reason_reaches_the_banner():
    events = [{"level": "block", "category": "order", "message": "Daily trade limit reached"}]
    assert "Daily trade limit reached" in ui.decision_html(view_for(trades=[make_trade("blocked")], events=events))


def test_agent_and_user_text_is_escaped():
    run = make_run(question="<script>alert(1)</script>", ticker="<b>X</b>")
    events = [{"level": "block", "category": "order", "message": "<img src=x onerror=alert(1)>"}]
    view = view_for(run, [make_trade("blocked", ticker="<b>X</b>")], events)
    page = ui.run_pipeline_html(view) + ui.decision_html(view)
    for unsafe in ("<script>", "<img src=x", "<b>X</b>"):
        assert unsafe not in page


def test_markdown_safe_escapes_dollar_signs():
    assert ui.markdown_safe("from $95 to $100") == "from \\$95 to \\$100"


def test_sparkline_needs_two_points():
    assert ui.sparkline_svg([1.0]) == ""
    assert ui.sparkline_svg([1.0, 2.0]).startswith('<img src="data:image/svg+xml;base64,')


EVIDENCE = """EVIDENCE: PRICE TREND | BULLISH | Up 8% this month.
EVIDENCE: VALUATION | BEARISH | At a P/E of 45, it's expensive.
EVIDENCE: NEWS | BULLISH | Strong earnings headlines.
EVIDENCE: FILINGS | BULLISH | Revenue grew 20% in the latest 10-Q.
SENTIMENT: BULLISH
"""


def test_explain_card_walks_through_the_evidence():
    run = make_run(analysis=EVIDENCE + "TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.72")
    html = ui.explain_html(view_for(run, trades=[make_trade("filled")]))
    assert "Why the Advisor said BUY" in html
    assert "3 of 4 kinds of evidence point up." in html
    assert "<b>0.72</b>" in html
    assert "0.72 met the 0.70 threshold" in html
    assert html.index("Price trend") < html.index("Valuation") < html.index("News") < html.index("SEC filings")


def test_explain_card_says_why_the_threshold_held_the_trade():
    run = make_run(analysis=EVIDENCE + "TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.62")
    html = ui.explain_html(view_for(run))
    assert "0.62 is below the 0.70" in html
    assert "weak or mixed signals don't become trades" in html


def test_explain_card_explains_a_block():
    run = make_run(analysis=EVIDENCE + "TRADE SIGNAL: BUY NVDA | Qty: 5 | Confidence: 0.8")
    events = [{"level": "block", "category": "order", "message": "Daily trade limit reached"}]
    html = ui.explain_html(view_for(run, [make_trade("blocked")], events))
    assert "Daily trade limit reached" in html and "no AI can override them" in html


def test_explain_card_for_older_runs():
    assert "appears for runs made from December 2026 on" in ui.explain_html(view_for())


def test_explain_card_escapes_agent_text():
    run = make_run(analysis="EVIDENCE: NEWS | BULLISH | <script>alert(1)</script>\n"
                            "TRADE SIGNAL: BUY NVDA | Confidence: 0.8")
    assert "<script>" not in ui.explain_html(view_for(run))


def test_terms_get_a_plain_english_definition():
    assert 'title="Price-to-earnings ratio' in ui.term("P/E ratio")
    assert 'class="aima-term"' in ui.term("Threshold")
    assert ui.term("Order") == "Order"  # no definition, so no tooltip
    assert 'class="aima-term"' in ui.run_pipeline_html(view_for())  # card labels get tooltips


def test_glossary_escapes_dollar_signs_for_markdown():
    text = ui.glossary_markdown()
    assert "**P/E ratio:**" in text and "\$20" in text and " $20" not in text


def test_steps_follow_the_tools_and_tasks():
    progress = ui.new_progress()
    assert set(ui.step_states(progress).values()) == {"waiting"}

    # Price and news are fetched in parallel; the price finishes first
    ui.record_tool(progress, "Get Stock Price Data", started=True)
    ui.record_tool(progress, "get_stock_news", started=True)
    ui.record_tool(progress, "Get Stock Price Data", started=False)
    states = ui.step_states(progress)
    assert (states["price"], states["news"], states["filings"], states["weigh"]) == \
        ("done", "working", "waiting", "waiting")

    # All research tools are finished, so the Advisor is weighing the evidence
    ui.record_tool(progress, "Get Stock News", started=False)
    assert ui.step_states(progress)["weigh"] == "working"

    progress["completed"] = 1
    states = ui.step_states(progress)
    assert states["filings"] == "done"  # the Advisor finished, even without searching filings
    assert (states["weigh"], states["trader"], states["risk"]) == ("done", "working", "waiting")

    ui.record_tool(progress, "Execute Paper Trade", started=True)
    assert ui.step_states(progress)["risk"] == "working"
    progress["completed"], progress["done"] = 2, True
    assert set(ui.step_states(progress).values()) == {"done"}


def test_a_failed_tool_call_does_not_stay_running():
    progress = ui.new_progress()
    ui.record_tool(progress, "Search SEC Filings", started=True)
    ui.record_tool(progress, "Search SEC Filings", started=False)
    ui.record_tool(progress, "Search SEC Filings", started=False)  # an extra end never goes negative
    assert progress["running"]["search sec filings"] == 0
    assert ui.step_states(progress)["filings"] == "done"


def test_steps_html_explains_each_step():
    html = ui.live_steps_html(ui.new_progress())
    assert html.count('class="aima-step waiting"') == 6
    assert "Searching SEC filings" in html and "own reports of its risks" in html
