"""Runs the dashboard with Streamlit's test runner and a stand-in crew."""
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from crewai.events import ToolUsageFinishedEvent, ToolUsageStartedEvent, crewai_event_bus
from streamlit.testing.v1 import AppTest

import first_ai_agents.crew as crew_module
import first_ai_agents.database as db
from first_ai_agents import performance, ticker_lookup, ui

APP = str(Path(__file__).parents[1] / "src" / "first_ai_agents" / "app.py")

# Prices for the Performance tab, so the tests never call Yahoo Finance
# Stand-ins for Yahoo's company search and the LLM that reads the question
FAKE_SEARCH = {
    "AMD": [{"symbol": "AMD", "name": "Advanced Micro Devices, Inc.", "kind": "Stock"}],
    "apple": [{"symbol": "AAPL", "name": "Apple Inc.", "kind": "Stock"},
              {"symbol": "APLE", "name": "Apple Hospitality REIT, Inc.", "kind": "Stock"}],
}
FAKE_COMPANIES = {"Should I buy Apple?": "apple"}

SESSIONS = list(pd.bdate_range("2026-11-02", "2026-12-18").date)
FAKE_CLOSES = pd.DataFrame({
    "UP": [100 * 1.01 ** i for i in range(len(SESSIONS))],
    "DOWN": [100 * 0.99 ** i for i in range(len(SESSIONS))],
    "SPY": [500.0] * len(SESSIONS),
}, index=SESSIONS)


def emit_tool(event_type, name, **fields):
    crewai_event_bus.emit(None, event_type(tool_name=name, tool_args={}, **fields))
    crewai_event_bus.flush()  # handlers run on CrewAI's own threads


class FakeCrew:
    """Uses a tool, finishes two tasks, then saves a run, the way the real crew's finish hook does."""
    task_callback = None
    error = None
    agents = [type("FakeAgent", (), {"id": "advisor-1"})()]

    def kickoff(self, inputs):
        started = db.utc_now().isoformat()
        now = datetime.now()
        emit_tool(ToolUsageStartedEvent, "Get Stock News", agent_id="advisor-1")
        # Another run's order in the same process must not light up this run's risk step
        emit_tool(ToolUsageStartedEvent, "Execute Paper Trade", agent_id="another-runs-trader")
        time.sleep(0.4)
        emit_tool(ToolUsageFinishedEvent, "Get Stock News", agent_id="advisor-1", started_at=now, finished_at=now, output="")
        time.sleep(0.4)
        self.task_callback("advisor output")
        time.sleep(0.4)
        self.task_callback("trader output")
        if FakeCrew.error:
            raise FakeCrew.error
        db.log_crew_run(question=inputs["question"], ticker=inputs["ticker"],
                        experience=inputs["experience_level"], threshold=inputs["confidence_threshold"],
                        analysis="SENTIMENT: BEARISH\nTRADE SIGNAL: SELL AMD | Qty: 5 | Confidence: 0.40",
                        trade_signal="Held: confidence too low.", raw_output="", started_at=started)


@pytest.fixture
def app(temp_db, monkeypatch):
    stages = []
    real_steps = ui.live_steps_html
    monkeypatch.setattr(ui, "live_steps_html",
                        lambda progress: stages.append((progress["completed"], ui.step_states(progress)["news"],
                                                      ui.step_states(progress)["risk"]))
                        or real_steps(progress))
    monkeypatch.setattr(crew_module, "FirstAiAgents", type("FakeAgents", (), {"crew": lambda self: FakeCrew()}))
    monkeypatch.setattr(FakeCrew, "error", None)
    monkeypatch.setattr(performance, "load_daily_closes", lambda tickers, start: FAKE_CLOSES)
    monkeypatch.setattr(ticker_lookup, "search", lambda query, limit=5: FAKE_SEARCH.get(query, []))
    monkeypatch.setattr(ticker_lookup, "company_in_question", lambda question, llm=None: FAKE_COMPANIES.get(question))
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    return at, stages


def submit(at, question, ticker):
    at.text_input[0].input(question)
    at.text_input[1].input(ticker)
    next(b for b in at.button if b.label == "Run agents").click()
    return at.run()


def test_empty_database_shows_idle_pipeline(app):
    at, _ = app
    page = " ".join(str(e.proto) for e in at.get("html"))
    assert "Ask a question above to start a run." in page


def test_live_run_is_saved_selected_and_shown(app):
    at, stages = app
    at = submit(at, "Should I sell AMD?", "AMD")  # a ticker in capitals runs straight away

    assert not at.exception
    # Redrawn at the start, as the news search starts and ends, then as each task finishes
    shown = list(dict.fromkeys(stages))
    assert shown == [(0, "waiting", "waiting"), (0, "working", "waiting"), (0, "done", "waiting"),
                     (1, "done", "waiting"), (2, "done", "done")]
    # The run's event handlers are removed when it ends
    remaining = crewai_event_bus._sync_handlers.get(ToolUsageStartedEvent, frozenset())
    assert not any(h.__name__ == "tool_started" for h in remaining)
    run = db.get_crew_runs()[0]
    assert run["ticker"] == "AMD"
    assert at.session_state["selected_run_id"] == run["id"]
    page = " ".join(str(e.proto) for e in at.get("html"))
    assert "HOLD" in page and "confidence 0.40, below the 0.70 threshold" in page
    assert run["threshold"] == 0.7


def test_threshold_slider_reaches_the_run(app):
    at, _ = app
    at.slider[0].set_value(0.35)
    at = submit(at, "Should I sell AMD?", "AMD")

    assert db.get_crew_runs()[0]["threshold"] == 0.35
    page = " ".join(str(e.proto) for e in at.get("html"))
    assert "meets the 0.35 threshold" in page


def test_failed_run_shows_the_error(app, monkeypatch):
    at, _ = app
    monkeypatch.setattr(FakeCrew, "error", RuntimeError("OpenAI rate limit"))
    at = submit(at, "Should I sell AMD?", "AMD")

    assert any("OpenAI rate limit" in e.value for e in at.error)
    assert db.get_crew_runs() == []


def test_empty_form_shows_a_warning(app):
    at, _ = app
    next(b for b in at.button if b.label == "Run agents").click()
    at.run()
    assert any("Enter an investment question" in w.value for w in at.warning)


def test_company_name_is_confirmed_before_the_run(app):
    at, _ = app
    at = submit(at, "Should I sell?", "apple")
    assert not at.exception
    assert db.get_crew_runs() == []  # nothing runs until the stock is confirmed
    assert any("Which stock did you mean?" in m.value for m in at.markdown)
    assert at.radio[0].options == ["AAPL · Apple Inc. (Stock)", "APLE · Apple Hospitality REIT, Inc. (Stock)"]

    at.radio[0].set_value("AAPL")
    next(b for b in at.button if b.label == "Run agents on AAPL").click()
    at = at.run()
    assert not at.exception
    assert db.get_crew_runs()[0]["ticker"] == "AAPL"
    assert "pending_run" not in at.session_state


def test_blank_stock_box_finds_the_company_in_the_question(app):
    at, _ = app
    at = submit(at, "Should I buy Apple?", "")
    assert any("from your question" in m.value for m in at.markdown)
    next(b for b in at.button if b.label == "Run agents on AAPL").click()
    at = at.run()
    assert db.get_crew_runs()[0]["ticker"] == "AAPL"


def test_cancel_clears_the_choice(app):
    at, _ = app
    at = submit(at, "Should I sell?", "apple")
    next(b for b in at.button if b.label == "Cancel").click()
    at = at.run()
    assert not at.radio and db.get_crew_runs() == []


@pytest.mark.parametrize("question, stock, message", [
    ("Should I sell?", "zzqqxx", "No US-listed stock or ETF matched"),
    ("Is now a good time to invest?", "", "doesn't name a company"),
])
def test_no_match_explains_what_to_do(app, question, stock, message):
    at, _ = app
    at = submit(at, question, stock)
    assert any(message in w.value for w in at.warning)
    assert db.get_crew_runs() == []


def test_performance_tab_scores_past_signals(temp_db, monkeypatch):
    monkeypatch.setattr(performance, "load_daily_closes", lambda tickers, start: FAKE_CLOSES)
    st.cache_data.clear()
    with db.get_conn() as conn:
        for ticker, signal in (("UP", "BUY UP | Confidence: 0.85"), ("DOWN", "SELL DOWN | Confidence: 0.80"),
                               ("DOWN", "BUY DOWN | Confidence: 0.55")):
            conn.execute(
                "INSERT INTO crew_runs (run_at, started_at, question, ticker, experience, threshold, analysis, "
                "trade_signal, raw_output) VALUES (?,?,?,?,?,?,?,?,?)",
                ("2026-11-02T15:00:00", "2026-11-02T14:59:00", "q", ticker, "beginner", 0.7,
                 f"TRADE SIGNAL: {signal}", "", ""),
            )

    at = AppTest.from_file(APP, default_timeout=60).run()

    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Signals scored"] == "3"
    assert metrics["Hit rate"] == "67%"
    # The 0.85 BUY and 0.80 SELL cleared the 0.7 threshold and hit; the 0.55 BUY was filtered and missed
    assert metrics["Cleared threshold"] == "100%" and metrics["Filtered out"] == "0%"
    assert any("mostly noise" in w.value for w in at.warning)


def test_performance_tab_survives_a_price_outage(temp_db, monkeypatch):
    def yahoo_down(tickers, start):
        raise ConnectionError("Yahoo is down")
    monkeypatch.setattr(performance, "load_daily_closes", yahoo_down)
    st.cache_data.clear()
    db.log_crew_run(question="q", ticker="UP", experience="beginner", threshold=0.7,
                    analysis="TRADE SIGNAL: BUY UP | Confidence: 0.9", trade_signal="", raw_output="")

    at = AppTest.from_file(APP, default_timeout=60).run()

    assert not at.exception
    assert any("Yahoo is down" in e.value for e in at.error)


def test_read_only_mode_hides_everything_that_uses_api_keys(temp_db, monkeypatch):
    monkeypatch.setenv("AIMA_READ_ONLY", "1")
    monkeypatch.setattr(performance, "load_daily_closes", lambda tickers, start: FAKE_CLOSES)
    db.log_crew_run(question="Is AMD a buy?", ticker="AMD", experience="beginner", threshold=0.7,
                    analysis="TRADE SIGNAL: HOLD AMD | Qty: 5 | Confidence: 0.6", trade_signal="Held.",
                    raw_output="", started_at=db.utc_now().isoformat())
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=60).run()

    assert not at.exception
    labels = [b.label for b in at.button]
    assert not {"Run agents", "Sync", "Run checks now"} & set(labels)
    assert not at.text_input  # no question form
    assert "read-only demo" in at.info[0].value
    page = " ".join(str(e.proto) for e in at.get("html"))
    assert "AMD" in page  # recorded runs are still shown
