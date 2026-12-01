"""Finds the stock a user means, so they don't need to know its ticker.

The Ticker box accepts a ticker ("AAPL") or a company name ("Apple"). If it is
left blank, a small LLM call picks the company out of the question ("Should I
buy Apple?"). Either way the dashboard shows the stock it chose, and the user
confirms it, before any agent runs.
"""
import re

import yfinance as yf

# US exchanges as Yahoo names them: Nasdaq, NYSE, NYSE American, NYSE Arca, Cboe BZX.
# Alpaca trades US-listed stocks and ETFs, so foreign listings, futures, and options are left out.
US_EXCHANGES = {"NMS", "NGM", "NCM", "NAS", "NYQ", "NYS", "ASE", "PCX", "BTS"}
_SYMBOL_RE = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$")  # AAPL, F, BRK-B; not notes like F-PB
_LOOKS_LIKE_TICKER = re.compile(r"^[A-Z]{1,5}([.\-][A-Z])?$")

EXTRACT_MODEL = "openai/gpt-4o-mini"
_EXTRACT_PROMPT = (
    "A user asked an investment question. Reply with only the name or ticker of the one "
    "publicly traded company or fund the question is about, exactly as a search term "
    "(for example: Apple, NVDA, Berkshire Hathaway). If it names no single company or "
    "fund, reply NONE.\n\nQuestion: {question}"
)


def search(query: str, limit: int = 5) -> list[dict]:
    """US-listed stocks and ETFs matching a name or ticker, best match first."""
    query = (query or "").strip()
    if not query:
        return []
    found = yf.Search(query, max_results=15, news_count=0, lists_count=0).quotes
    matches, seen = [], set()
    for quote in found:
        symbol = (quote.get("symbol") or "").upper()
        if (quote.get("quoteType") not in ("EQUITY", "ETF") or quote.get("exchange") not in US_EXCHANGES
                or not _SYMBOL_RE.match(symbol) or symbol in seen):
            continue
        seen.add(symbol)
        matches.append({"symbol": symbol, "name": quote.get("longname") or quote.get("shortname") or symbol,
                        "kind": "ETF" if quote["quoteType"] == "ETF" else "Stock"})
    return matches[:limit]


def company_in_question(question: str, llm=None) -> str | None:
    """The company or fund a question is about, as a search term, or None."""
    if not (question or "").strip():
        return None
    if llm is None:
        from crewai import LLM
        llm = LLM(model=EXTRACT_MODEL, temperature=0)
    answer = str(llm.call(_EXTRACT_PROMPT.format(question=question.strip()))).strip().strip(".\"'")
    return None if not answer or answer.upper() == "NONE" else answer


def is_exact_ticker(text: str, matches: list[dict]) -> bool:
    """True when the user typed a ticker in capitals and it is the top match, so the run
    can start without asking. "Ford" or "ai" still ask, because they could be names."""
    text = (text or "").strip()
    return bool(_LOOKS_LIKE_TICKER.match(text) and matches and matches[0]["symbol"] == text.replace(".", "-"))


def find_stock(ticker_box: str, question: str, llm=None) -> dict:
    """Works out which stock to run on.

    Returns {"query": the search term used, "source": "ticker box" or "question",
    "matches": candidates, best first, "exact": run without asking}."""
    typed = (ticker_box or "").strip()
    if typed:
        matches = search(typed)
        return {"query": typed, "source": "ticker box", "matches": matches,
                "exact": is_exact_ticker(typed, matches)}
    query = company_in_question(question, llm=llm)
    return {"query": query, "source": "question", "matches": search(query) if query else [], "exact": False}
