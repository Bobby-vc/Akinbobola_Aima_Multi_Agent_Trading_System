"""The stock lookup, against stand-ins for Yahoo's search and the LLM."""
import pytest

from first_ai_agents import ticker_lookup

YAHOO = {
    "apple": [
        {"symbol": "AAPL", "longname": "Apple Inc.", "quoteType": "EQUITY", "exchange": "NMS"},
        {"symbol": "SAAPL=F", "shortname": "Apple Stock Futures", "quoteType": "FUTURE", "exchange": "CME"},
        {"symbol": "APC.DE", "shortname": "APPLE INC", "quoteType": "EQUITY", "exchange": "GER"},
        {"symbol": "APLE", "shortname": "Apple Hospitality", "quoteType": "EQUITY", "exchange": "NYQ"},
    ],
    "ford": [
        {"symbol": "F", "longname": "Ford Motor Company", "quoteType": "EQUITY", "exchange": "NYQ"},
        {"symbol": "F-PB", "shortname": "Ford 6.20% Notes", "quoteType": "EQUITY", "exchange": "NYQ"},
    ],
    "NVDA": [
        {"symbol": "NVDA", "longname": "NVIDIA Corporation", "quoteType": "EQUITY", "exchange": "NMS"},
        {"symbol": "NVDL", "shortname": "GraniteShares 2x Long NVDA", "quoteType": "ETF", "exchange": "NGM"},
    ],
    "BRK.B": [{"symbol": "BRK-B", "longname": "Berkshire Hathaway Inc.", "quoteType": "EQUITY", "exchange": "NYQ"}],
}


class FakeSearch:
    def __init__(self, query, **kwargs):
        self.quotes = YAHOO.get(query, [])


class FakeLLM:
    def __init__(self, answer):
        self.answer, self.prompts = answer, []

    def call(self, prompt):
        self.prompts.append(prompt)
        return self.answer


@pytest.fixture(autouse=True)
def fake_yahoo(monkeypatch):
    monkeypatch.setattr(ticker_lookup.yf, "Search", FakeSearch)


def test_search_keeps_only_us_stocks_and_etfs():
    assert [m["symbol"] for m in ticker_lookup.search("apple")] == ["AAPL", "APLE"]
    assert [m["symbol"] for m in ticker_lookup.search("ford")] == ["F"]  # preferred notes left out
    assert ticker_lookup.search("NVDA")[1] == {"symbol": "NVDL", "name": "GraniteShares 2x Long NVDA", "kind": "ETF"}
    assert ticker_lookup.search("") == []


@pytest.mark.parametrize("typed, search_term, exact", [
    ("NVDA", "NVDA", True),
    ("BRK.B", "BRK.B", True),     # Alpaca's spelling of Yahoo's BRK-B
    ("nvda", "NVDA", False),      # lower case could be a name, so it is confirmed
    ("NVDL", "NVDA", False),      # a real ticker, but not the top match
    ("apple", "apple", False),
    ("ZZZZ", "ZZZZ", False),      # no matches at all
])
def test_only_the_top_match_typed_in_capitals_skips_the_confirmation(typed, search_term, exact):
    assert ticker_lookup.is_exact_ticker(typed, ticker_lookup.search(search_term)) == exact


def test_the_stock_box_wins_over_the_question():
    llm = FakeLLM("Apple")
    found = ticker_lookup.find_stock("ford", "Should I buy Apple?", llm=llm)
    assert found["source"] == "ticker box" and found["matches"][0]["symbol"] == "F"
    assert llm.prompts == []  # no LLM call when the box is filled in


def test_blank_box_reads_the_company_from_the_question():
    llm = FakeLLM("apple")
    found = ticker_lookup.find_stock("", "Should I buy Apple right now?", llm=llm)
    assert found == {"query": "apple", "source": "question", "exact": False,
                     "matches": ticker_lookup.search("apple")}
    assert "Should I buy Apple right now?" in llm.prompts[0]


@pytest.mark.parametrize("answer", ["NONE", "none.", ""])
def test_a_question_without_a_company_finds_nothing(answer):
    found = ticker_lookup.find_stock("", "Is now a good time to invest?", llm=FakeLLM(answer))
    assert found["query"] is None and found["matches"] == []


@pytest.mark.parametrize("ticker, alpaca", [("BRK-B", "BRK.B"), ("brk-b", "BRK.B"), ("AAPL", "AAPL")])
def test_class_shares_use_alpacas_spelling_for_orders(ticker, alpaca):
    from first_ai_agents.broker import alpaca_symbol
    assert alpaca_symbol(ticker) == alpaca
