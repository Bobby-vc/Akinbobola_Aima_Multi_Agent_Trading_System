# Development Log

A record of how the AI Investment Multi-Agent System (AIMA) has changed since the original course submission: what was built, why, and where it lives. For setup and usage, see the [README](../README.md).

## Summary

| Date | Change | Commit |
|------|--------|--------|
| May 2026 | Original two-agent system submitted for ITAI 2376 | `531561b` to `5b8b528` |
| Jun 13, 2026 | SQLite database and Streamlit dashboard | `7b70dbe` |
| Oct 26, 2026 | README restored after a merge mistake | `13298c0` |
| Oct 26, 2026 | Dashboard and database documented; `.gitignore` repaired | `b4d7e7b` |
| Oct 26, 2026 | Agents write to the database | `92fe723` |
| Nov 4, 2026 | GitHub repository renamed | (no commit) |
| Nov 4, 2026 | Rule-based Risk Monitor added as a third agent | `1642959` |
| Nov 4, 2026 | Dashboard redesigned as an agent control room | `50b9740` |
| Nov 4, 2026 | Risk Monitor added to Deep Learning Connections | `80595b3` |
| Nov 4, 2026 | Development log added | `8bb96c9` |
| Nov 4, 2026 | Test suite added; leftover files removed | `db9559a` |
| Nov 4, 2026 | Deprecated `datetime.utcnow()` replaced | `24acc9b` |
| Nov 4, 2026 | Confidence threshold enforced | `a747b46` |
| Nov 5, 2026 | Signal Performance tab | `a2e7190` |
| Nov 7, 2026 | Daily watchlist runs | `e96e21c` |
| Nov 7, 2026 | Project tailored to ITAI 3378 Finance in AI | `fcb3985` |
| Nov 7, 2026 | First real runs: model and news fixes; new diagram | `8518fc2` |
| Nov 7, 2026 | Daily schedule set up | `008cfc9` |
| Nov 8, 2026 | SEC filings search with ChromaDB | `52a484b` |
| Nov 8, 2026 | Filings search fix found in real runs; product work moved out | (this change) |

---

## Starting point (May 2026)

The original submission was a two-agent CrewAI system:

- **Advisor** (GPT-4o): fetches live prices and news headlines with yfinance and produces a recommendation and a `TRADE SIGNAL` line.
- **Trader** (GPT-4o): checks the Alpaca paper portfolio and places a paper order when the signal's confidence is high enough.

It ran from the terminal and wrote its result to `trade_report.md`. The repository also had the README, an architecture diagram, a demo video link, and `REFLECTION.md`. The reflection named two things for future work: a UI, and ChromaDB for retrieval-augmented generation. The UI has since been built (below); ChromaDB has not.

---

## 1. Database and first dashboard (June 13, 2026)

**Why:** Each run's analysis and trades were lost once the terminal closed, and there was no way to view results outside the terminal.

**What changed:**
- `src/first_ai_agents/database.py`: a SQLite database (`trading.db`) with four tables: `crew_runs`, `trade_history`, `portfolio_snapshots`, and `stock_cache`.
- `src/first_ai_agents/app.py`: a Streamlit dashboard with a run form, a live Alpaca portfolio sidebar, the trade report, and Trade History and Portfolio Snapshots tabs.
- `streamlit` added to `pyproject.toml`; a pinned `requirements.txt` was proposed.

**Note:** An earlier version of this dashboard also existed as a root-level `app.py`. It was removed in step 9.

---

## 2. README restored after a merge mistake (October 26, 2026)

**What happened:** Pushing the June commit required rebasing onto changes already on GitHub. Two files conflicted, and the conflict in `README.md` was resolved toward the wrong side. During a rebase, Git's "ours" and "theirs" labels are reversed, so the project README (author, course, demo link, architecture) was replaced with CrewAI's template README.

**Fix:** The README was restored exactly from the commit before the mistake (`ef3aa2d`). By the same reversal, `requirements.txt` kept the shorter five-package list already on GitHub rather than the pinned one.

---

## 3. Documentation and `.gitignore` cleanup (October 26, 2026)

- **README:** added Streamlit and SQLite to the tech stack, a Web Dashboard section, a Database section describing each table, and the new files in the project structure.
- **`.gitignore`:** removed conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) left over from an earlier merge, kept the rules from both sides, and added `trading.db` so the local database is never committed.

---

## 4. Agents write to the database (October 26, 2026)

**Why:** The tables existed, but no code wrote to them, so the dashboard's Trade History and Portfolio Snapshots tabs were always empty.

**What changed:**
- `crew.py`: captures each run's inputs and saves the finished run to `crew_runs`.
- `tools/custom_tool.py`: saves every paper trade and every portfolio check, and caches yfinance price data for 15 minutes.
- `app.py`: the sidebar's refresh button also saves a portfolio snapshot.

---

## 5. Repository renamed (November 4, 2026)

The GitHub repository was renamed from `Akinbobola_Akinpelu_Solo_ITAI2376` to `Akinbobola_Aima_Multi_Agent_Trading_System`. The local `origin` remote was updated to the new URL, and the README's clone instructions were updated in the next commit (they previously said `YOUR_USERNAME/YOUR_REPO_NAME`).

---

## 6. Risk Monitor, a third agent (November 4, 2026)

**Why:** Two gaps in the trading path.
1. The Trader LLM chose order sizes and `execute_paper_trade` submitted them with no hard limits.
2. An order's status was saved when it was submitted (usually `accepted`) and never updated, so the database never showed whether it filled.

**Design decision:** The monitor uses no LLM. CrewAI agents always run on a language model, so the monitor is plain Python called from the trading tool and from the crew's finish hook. Fixed rules give the same answer every time, cost nothing to run, and cannot be talked around by the model they are checking.

**What changed:**
- `monitor.py`:
  - **Before an order:** blocks it if it exceeds the per-order share limit or the daily trade limit, sells more shares than are held, uses too much of available cash, or would grow one position past its share of the portfolio.
  - **After a run:** looks up every unsettled order with Alpaca and records its status and fill price, saves a portfolio snapshot, and flags positions that are down past the alert threshold or oversized.
- `config/risk_limits.yaml`: the limits in one editable file. Defaults are 100 shares per order, 5 trades per day, 25% of cash per buy, 10% of the portfolio per position, and a 10% loss alert.
- `broker.py`: one shared Alpaca client and portfolio-snapshot function, replacing three copies of the same code.
- `database.py`: a `monitor_events` table; `filled_avg_price` and `updated_at` columns on `trade_history`. Existing databases get the new columns automatically on startup.
- `tools/custom_tool.py` and `config/tasks.yaml`: every order is checked first. A blocked order is recorded with status `blocked`, and the Trader is told to report it as BLOCKED instead of retrying.
- `app.py`: a Risk Monitor tab, plus a blocked count and fill prices in Trade History.

---

## 7. Dashboard redesign (November 4, 2026)

**Why:** The dashboard used Streamlit's default look, used emojis as icons, and showed the result as one block of text. Nothing on screen showed three agents working together. Results also vanished on the next click, because they were only drawn while the run was in progress.

**Direction chosen:** an "agent control room": a dark theme with the three-agent pipeline as the centerpiece. This was chosen over a dense trading-terminal style and a light consumer-finance style because it shows off the multi-agent design.

**What changed:**
- `.streamlit/config.toml`: dark theme with the Inter and JetBrains Mono fonts. Each agent has its own color: blue for the Advisor, teal for the Trader, purple for the Monitor.
- `ui.py` (new): the custom components. It also turns stored runs into the values shown on the cards, and escapes all agent and user text before it is placed in HTML.
- `app.py` (rewritten):
  - **Account bar:** portfolio value with its change since the previous snapshot, cash, buying power, positions, and a **Sync** button.
  - **Pipeline cards:** update live as each agent finishes (using CrewAI's `task_callback`), then show each agent's result.
  - **Decision banner:** BUY, SELL, HOLD, BLOCKED, or FAILED. It is built from recorded orders and monitor events, not from the Trader's own description of what it did.
  - **Tabs:** Positions, Trades, Portfolio (chart), Risk Monitor, and Run History. Any past run can be shown in the pipeline.
- Supporting changes:
  - `crew_runs.started_at` links each run to the trades and monitor events recorded during it.
  - The crew's two finish hooks were merged into one, so the monitor always finishes before the run is saved.
  - Orders that fail to submit are recorded with status `failed`.
  - The Advisor now ends with a `SENTIMENT:` line for its card.
  - `AIMA_DB_PATH` lets the dashboard run against a different database, such as a demo copy.

---

## 8. Deep Learning Connections (November 4, 2026)

Added a "Rule-Based Guardrails Around a Probabilistic Model" subsection to the README. It explains the Risk Monitor as a simple reflex agent, and why hard limits are enforced in code around an LLM whose output is sampled and not guaranteed to follow its prompt. The Transformers subsection now says that GPT-4o powers the two LLM agents, not all three.

---

## 9. Test suite and cleanup (November 4, 2026)

**Why:** The checks run during development lived only in temporary scripts, so later changes could not be checked the same way.

**What changed:**
- `tests/`: a pytest suite (47 tests) covering the database, the Risk Monitor, the crew's hooks, the dashboard components, and the dashboard itself through Streamlit's test runner. `tests/conftest.py` points the app at a temporary database before anything is imported and replaces Alpaca with a fake account, so the suite never places orders or touches `trading.db`.
- `pyproject.toml`: pytest added as a development dependency. Run the suite with `uv run pytest`.
- Removed the root-level `app.py` (the old dashboard) and `src/first_ai_agents/.env.example`, an exact copy of the `.env.example` in the project root.

---

## 10. Deprecated `datetime.utcnow()` replaced (November 4, 2026)

**Why:** `datetime.utcnow()` is deprecated in recent Python versions, and the test suite printed about 50 warnings about it.

**What changed:** `database.py` has a `utc_now()` helper that `crew.py`, `app.py`, and the tests now use instead. It does not simply switch to `datetime.now(timezone.utc)`, because that adds a `+00:00` suffix that existing rows in `trading.db` do not have. Mixing the two formats would break the text comparisons that match trades to runs, and cache-age arithmetic would fail when subtracting an old timestamp from a new one. `utc_now()` takes the current UTC time and drops the timezone, so new timestamps match the stored format. A new test checks this.

---

## 11. Confidence threshold enforced (November 4, 2026)

**Why:** Every run passed `confidence_threshold: 0.7`, but nothing used it. The Advisor rated confidence as HIGH, MEDIUM, or LOW, and the Trader's prompt said to trade on HIGH or MEDIUM, so there was no number to compare with the threshold. Even a correct prompt would only be a request to the model.

**What changed:**
- `config/tasks.yaml`: the Advisor ends with `Confidence: 0.00` to `1.00`, scored with a rubric (0.80 or higher when price, valuation, and news agree; 0.50 to 0.79 when mixed; below 0.50 when weak). It is not told the threshold, so it cannot aim just above it. The Trader is told to trade only at or above the threshold.
- `signals.py` (new): reads the Advisor's `TRADE SIGNAL` and `SENTIMENT` lines, including numeric confidence (`0.78` or `78%`) and the older HIGH/MEDIUM/LOW labels. Moved out of `ui.py` because the Risk Monitor now uses it too.
- `crew.py`: starts each run with its threshold (0.7 if none is given; values outside 0 to 1 stop the run), records the Advisor's parsed signal from its task callback as soon as the Advisor finishes, and clears it when the run ends.
- `monitor.py`: `check_order` now also blocks an order when there is no signal, the signal was HOLD, the side or ticker does not match the signal, the confidence is missing, or the confidence is below the threshold. These checks apply only during a crew run.
- Dashboard: a threshold slider in the question form; the Advisor card shows the confidence (green if it meets the threshold, amber if not) and the threshold; the decision banner explains a HOLD by comparing the two; Run History shows both.
- `main.py`: the terminal version asks for a threshold (Enter for 0.7).
- Tests: 30 new tests for parsing, the new monitor checks, the crew's run tracking, and the slider (78 in total).

---

## 12. Signal Performance tab (November 5, 2026)

**Why:** The project is now for ITAI 3378 Finance in AI, where the first question about any trading model is whether its signals work. Nothing measured that.

**What changed:**
- `performance.py` (new): scores each past signal against daily prices. Entry is the first market close after the signal (so no earlier price is used), and returns are measured 1, 5, and 20 trading days later from adjusted closes, against SPY. It reports hit rate with a 95% Wilson confidence interval, average return in the signal's direction, average excess over the market, calibration by confidence bucket, and hit rates for signals that cleared the threshold versus those it filtered out.
- `app.py`: a Performance tab (first in the row) with a holding-period selector, those figures, a calibration chart, and a table of every signal. Prices are cached for an hour. A warning appears when fewer than 20 signals have been scored.
- Tables on the Trades and Risk Monitor tabs now show a dash instead of "None" for empty cells; Streamlit ignores formatting for empty cells, so they are converted to text first.
- Tests: 18 new tests (96 in total), including scoring on price series with known answers, the entry-time rules, the Wilson interval against a published value, and the tab itself with offline prices.

**Note:** The tab needs real runs to say anything. At the time it was added, `trading.db` had no runs, so building a sample of 20 or more signals is the next step.

---

## 13. Daily watchlist runs (November 7, 2026)

**Why:** The Performance tab needs 20 or more real signals to mean anything, and running the agents by hand every day is easy to forget.

**What changed:**
- `watchlist.py` (new) and the `run_watchlist` command: runs the agents over the tickers in `config/watchlist.yaml` (NVDA, AAPL, MSFT, TSLA, and AMD to start), one at a time. It skips days the market is closed, using Alpaca's calendar, and tickers that already ran that day, so running it twice does not double-count. One failing ticker does not stop the rest. The console gets one line per ticker (for example `BUY 0.86 -> buy 5 accepted`); the agents' full output goes to `logs/watchlist-<date>.log`, which is not committed.
- Tests: 9 new tests (105 in total) with a fake crew and market calendar.

**Finding:** The first real run through the command failed because OpenAI rejected the API key in `.env` (error 401). That explains why `trading.db` had no runs: every run since the key stopped working failed at the Advisor's first model call, before anything could be saved. The key has to be replaced before any runs can be collected.

---

## 14. Tailored to ITAI 3378 Finance in AI (November 7, 2026)

**Why:** The project is now for a finance course rather than the deep learning course it started in.

**What changed:**
- `README.md`: the Deep Learning Connections section was replaced with Finance Concepts (separating research, execution, and risk; pre-trade risk controls; valuation, momentum, and sentiment signals; confidence thresholds and calibration; measuring performance without look-ahead bias and against a benchmark; order reconciliation; and known limitations). The course line now reads ITAI 3378 — Finance in AI.
- `config/agents.yaml`: the Advisor is now an equity research analyst and the Trader an execution trader. Their old descriptions claimed transformer-based reasoning and "a trained LSTM model", which do not exist in this project; telling the Trader it had a forecasting model risked it inventing predictions. The Trader is now told it does not forecast and that a risk desk checks every order.
- Removed `REFLECTION.md` (written for the deep learning course) and `knowledge/user_preference.txt` (CrewAI's sample file, never used).

Earlier entries in this log are kept as they happened.

---

## 15. First real runs: model and news fixes; new diagram (November 7, 2026)

**Why:** With the OpenAI key replaced, the first run still failed, and the first successful one showed the news tool was broken.

**What changed:**
- **Model:** `.env` set `OPENAI_MODEL_NAME=gpt-4`, which OpenAI has retired (error 404). Both agents now set `llm: openai/gpt-4o` in `agents.yaml`, so the model is part of the project rather than each person's `.env`; the `.env` line was updated to match.
- **News:** the yfinance news endpoint fails in the installed yfinance (0.2.58). Newer yfinance versions fix it but require `websockets` 13 or later, which conflicts with `alpaca-trade-api` (it needs a version below 11). The news tool now uses Alpaca's news feed instead: headlines tagged to the specific stock, with dates and sources, from a licensed provider. yfinance is still used for prices.
- **Diagram:** `architecture_diagram.png` was redrawn. The old one showed two agents under their original names and no Risk Monitor. The new one shows both ways a run starts, the three desks, where the Risk Monitor sits, and the data flows; it is generated by `docs/draw_architecture.py` and now appears in the README.
- Tests: 2 new tests for the news tool (107 in total).

**Result:** the first real run was saved end to end: NVDA, HOLD at 0.55 confidence, so no order was placed, and the Risk Monitor's post-run checks flagged four positions down more than 10%.

---

## 16. Daily schedule (November 7, 2026)

- `scripts/run_watchlist.bat` (new): runs `uv run run_watchlist` from the project folder, finds `uv` even when Task Scheduler's PATH lacks it, and appends the one-line results to `logs/scheduler.log`.
- On Akinbobola's computer, a Windows Task Scheduler task, "AIMA daily watchlist", runs it Monday to Friday at 9:45 a.m. Central (10:45 a.m. Eastern, during market hours, so paper orders fill right away). Missed runs start when the computer is next on. The first scheduled run is Monday, November 9, 2026. The README shows how to register the same task on another computer.
- Tested by starting the task by hand on a Saturday: it ran the whole chain and correctly stopped because the market was closed.

At five tickers a day, the watchlist passes 20 runs on the fourth trading day; their 5-day scores follow a week later.

---

## 17. SEC filings search with ChromaDB (November 8, 2026)

**Why:** The Advisor judged companies from a price snapshot and headlines only. Their SEC filings hold the substance: the risk factors they must disclose and management's discussion of results.

**What changed:**
- `filings.py` (new): finds a ticker's latest 10-K and 10-Q on SEC EDGAR, strips the HTML and hidden XBRL data, tags passages by section, splits them into overlapping 1,500-character chunks, and stores them in a local ChromaDB with OpenAI `text-embedding-3-small` embeddings. Filings already stored are skipped, and a newer filing replaces the older one of the same type. `uv run index_filings` indexes ahead of time.
- `tools/custom_tool.py`: a "Search SEC Filings" tool. If filings are unavailable, it says so and the Advisor continues without them.
- `crew.py`, `config/tasks.yaml`, `config/agents.yaml`: the Advisor searches the filings at least twice per run (risk factors, then results and outlook) and cites the form and date of anything it uses.
- `SEC_USER_AGENT` in `.env`: SEC refuses automated requests (error 403) unless they include a contact email.
- Tests: 10 new tests (117 in total), using a fake EDGAR and a word-matching stand-in for OpenAI embeddings.

---

## 18. Filings search fix; product work moved to its own repository (November 8, 2026)

**Fix found in real runs:** CrewAI runs an agent's tool calls in parallel threads, and two threads opening ChromaDB at once failed ("Could not connect to tenant"), so some filings searches returned nothing. The index is now opened once, behind a lock (`get_index` in `filings.py`, with a test that opens it from eight threads at once). The Advisor's output now requires a "From the SEC filings" section that cites each filing's type and date, and its confidence rubric counts the filings as evidence.

**Product work moved out:** work on turning AIMA into a paid learning product (a product plan, per-run costs, simulated practice portfolios, and Google sign-in) started after step 17. It now lives in a separate private repository, so this repository stays the ITAI 3378 class project. Those changes were removed from here; the commits remain in this repository's history.

---

## 19. Plain-English explanations of each decision (December 1, 2026)

**Why:** Feedback after the class presentation: users should understand the finance terms and the *why* behind each decision, not just see "BUY, confidence 0.72".

**What changed:**
- `config/tasks.yaml`: the Advisor now ends with four EVIDENCE lines (price trend, valuation, news, SEC filings), each with its lean (bullish, bearish, or neutral) and one sentence that uses a real number and explains any finance term at the user's experience level.
- `signals.py`: `parse_evidence` reads those lines. "MIXED", which GPT-4o sometimes writes despite the instructions, is read as NEUTRAL, for sentiment too.
- `ui.py`, `app.py`: a "Why the Advisor said ..." card under the decision lists the evidence, shows how it adds up to the confidence score, and explains what happened next and why the rule exists (the threshold, or a Risk Monitor block). Finance terms on the cards are underlined and show a definition on hover, and a "Key terms explained" panel lists them all. The definitions are written in the code, not by the LLM, so they are always the same.
- Tests: 16 new tests (133 in total).

**Found in real runs:** two AMD runs a few minutes apart described the same price differently, one as "nearing its 52-week high" and one as "midway in its 52-week range". The Advisor's reading of the same data is not always consistent, which is a reason to test consistency in future work.

---

## 20. Live steps while the agents work (December 1, 2026)

**Why:** A run takes one to two minutes, and the user only saw "Working…". Showing each step as it happens also teaches the order an analyst works in.

**What changed:**
- `app.py`: while a run is in progress, the dashboard listens to CrewAI's tool events (`ToolUsageStartedEvent`, `ToolUsageFinishedEvent`, `ToolUsageErrorEvent`) and redraws as each tool starts and ends. The handlers are removed when the run ends.
- `ui.py`: six steps under the agent cards (checking the price, reading the news, searching SEC filings, weighing the evidence, Trader decides, risk check), each waiting, working, or done, with one line on why it matters. The Advisor's tools can run in parallel, so each is tracked separately.
- Tests: 3 new tests (136 in total), including one that sends CrewAI events through the dashboard.

**Fix found in testing:** CrewAI's events are shared by every run in the process, so two runs at the same time lit up each other's steps. The dashboard now counts only events from its own crew's agents. A real run confirmed that CrewAI's tool events name the agent that sent them.

**Testing note:** a test run in the browser, meant to use a threshold of 1.00, ran at the default 0.70 and bought 5 MSFT on the paper account. The order was reversed the same day (a $5.25 paper loss) and neither order is in `trading.db`.

---

## 21. Docker (December 1, 2026)

**Why:** Feedback after the class presentation: containerize AIMA so it can move to the cloud. In the cloud the daily watchlist would also run every trading day, not only when the laptop is on.

**What changed:**
- `Dockerfile`: one image (Python 3.12, dependencies installed with uv from `uv.lock`) that runs the dashboard by default and the watchlist on request. It runs as a regular user, and has a health check on Streamlit's `/_stcore/health`.
- `compose.yaml`: a `dashboard` service on port 8501 and a `watchlist` service that runs only when called. API keys come from `.env` at run time; the database and filings index are kept in `data/`, and logs in `logs/`.
- `.dockerignore`: keeps `.env`, the local database, logs, tests, and docs out of the image.
- `README.md`: a "Running with Docker" section.

**Tested:** the container started healthy; a full NVDA run inside it (threshold 1.00, so no order) fetched prices, news, and SEC filings, built the filings index on Linux, and wrote all four evidence lines; the dashboard served from the container showed the run. A first build was 3.4 GB because a recursive `chown` copied the virtual environment into a second layer; setting ownership only on the folders the app writes to brought it to 1.85 GB.

**Possible next step:** nothing in the project imports `crewai_tools`, but the `crewai[tools]` extra installs large libraries (LanceDB, PyArrow, PyMuPDF). Depending on plain `crewai` plus `beautifulsoup4` would make the image smaller.

**Found in the container run:** the Advisor rated a signal 0.80 when 3 of 4 kinds of evidence agreed, though its rubric reserves 0.80 and above for all four agreeing. The new explanation card makes that kind of overconfidence visible.

---

## 22. Google Cloud: Kubernetes and Cloud Run (December 1, 2026)

**Why:** Feedback after the class presentation: move AIMA to the cloud, using Cloud Run and Kubernetes.

**Design:** the database and the filings index are files that need a lasting disk. Kubernetes can attach a persistent disk; Cloud Run containers have none, and SQLite is not safe on a Cloud Storage mount when two processes write. So the real app runs on GKE Autopilot, and Cloud Run hosts a read-only demo.

**What changed:**
- `app.py`: `AIMA_READ_ONLY=1` hides running the agents, Sync, and Run checks, and shows a "read-only demo" notice, so the demo needs no API keys. One new test (137 in total).
- `k8s/`: the dashboard Deployment and a private Service, a 10 GB persistent disk, and the watchlist as a CronJob (weekdays at 9:45 a.m. Central, on the dashboard's node so they share the disk, no automatic retries, paused until the laptop schedule is turned off). `k8s/README.md` covers deploying, opening, updating, and shutting down.
- `demo.Dockerfile`: the AIMA image plus a snapshot of `trading.db`, for Cloud Run.
- `Dockerfile`: no BuildKit cache mounts (Cloud Build's builder does not support them); Streamlit's developer toolbar hidden.
- `.gcloudignore`: only source code and configuration are uploaded to Cloud Build; `.env` and the database stay local.

**Deployed:** project `aima-itai3378`, region `us-central1`. The API keys are a Kubernetes Secret created from `.env` on the laptop. The demo uses IAP with a custom OAuth client, because Google's built-in client works only for projects inside an organization; the OAuth app stays in Testing mode, so only listed test users can sign in.

**Tested:** the copied database matched the laptop's (27 runs, 9 trades, 57 snapshots, 164 monitor events) and survived a pod restart. A full MSFT run inside the cluster, against a throwaway database with a threshold of 1.00, fetched prices, news, and SEC filings and wrote all four evidence lines, with no order placed. An anonymous visit to the demo is redirected to Google sign-in.

---

## 23. Ask without knowing the ticker (December 1, 2026)

**Why:** a beginner may not know that Apple is AAPL. Users can now name the company, or just ask the question.

**What changed:**
- `ticker_lookup.py` (new): searches Yahoo Finance for a name or ticker and keeps only US-listed stocks and ETFs (Alpaca's market), dropping futures, options, foreign listings, and preferred notes. If the Stock box is blank, `gpt-4o-mini` picks the company out of the question ("Is Warren Buffett's company a good investment?" becomes Berkshire Hathaway), or replies that there is none.
- `app.py`: the Ticker box is now an optional Stock box. A ticker typed in capitals that is the top match runs straight away; anything else shows the matching stocks, and the agents run only after the user picks one. A question that names no company, or a name with no match, explains what to type instead.
- `broker.py`, `monitor.py`, `tools/custom_tool.py`: Yahoo writes class shares with a dash (BRK-B) and Alpaca with a dot (BRK.B), so tickers are converted where AIMA calls Alpaca.
- Tests: 20 new tests (157 in total).

**Tested:** real searches for Apple, Ford, Berkshire Hathaway, NVDA, and nonsense text, and real `gpt-4o-mini` reads of five questions, including "Is the iPhone maker a buy?" (AAPL) and "Is now a good time to invest?" (no company). In the browser, a blank Stock box led to a Berkshire Hathaway choice, and Cancel cleared it, without any agent running.

---

## 24. The daily watchlist moves to the cloud (December 1, 2026)

**Why:** the laptop's scheduled task only ran while the laptop was on, so the track record missed trading days (2 of 10 in November's first weeks).

**What changed:** the laptop's "AIMA daily watchlist" task is disabled and the Kubernetes CronJob is active (`suspend: false`), weekdays at 9:45 a.m. Central. The cloud database is now the record. `docs/K8S_DEMO_SCRIPT.md` is a step-by-step script for presenting the system with `kubectl`.

**Tested before switching:** a one-off copy of the CronJob, with its command replaced by a check that places no orders, ran on the dashboard's node, read the shared database, found the API keys, and wrote to the logs folder.

---

## How the changes were tested

The checks below are now part of the test suite in `tests/` (see step 9).

- **Database logging:** a run, a trade, a portfolio snapshot, and the price cache were saved and read back from a temporary database.
- **Risk Monitor:** 16 checks against a fake Alpaca account. These covered every blocking rule, an allowed order, a blocked order never reaching `submit_order`, status and fill-price updates, a failed order lookup, position alerts, the crew's finish hook, and upgrading a database created with the old schema.
- **Dashboard:** a live run with a stand-in crew, using Streamlit's test runner. It confirmed the cards advance stage by stage, the new run is saved and selected, a crash shows an error, and an empty form shows a warning. Signal and sentiment parsing was tested against several output formats.
- **Visual review:** every card state (filled buy, blocked order, hold) and every tab was checked in a browser against a demo database, at desktop and phone widths.
- **Real run:** the redesigned dashboard was run against the real Alpaca paper account: an account sync and an NVDA analysis completed successfully.

---

## Known limitations and possible next steps

- **Older runs show less detail.** Runs saved before November 4, 2026 have no start time, so their trades and monitor events cannot be matched to them, and their Trader and Monitor cards say "not recorded".
- **Agent logs are not saved.** The dashboard keeps them only for runs made since the page was opened.
- **Order size is fixed** at 5 shares in `tasks.yaml`; it does not scale with confidence.
- **One run at a time.** The Advisor's signal for the run in progress is held in memory in `monitor.py`, so two runs started at the same moment (for example from two browser tabs) would share it.
- **Position warnings repeat.** A position that stays over a limit is flagged again after every run.
- **The daily trade limit uses UTC days,** not the market's trading day.
- **The OneDrive copy** at `Documents\CrewAI 101\first_ai_agents` is a separate local folder that is not linked to this repository and has diverged from it.
