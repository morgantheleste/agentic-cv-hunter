# 🤖 Agentic CV Hunter

**An autonomous multi-agent pipeline that finds internship offers, scores them against a candidate profile, tailors a one-page CV and a cover letter, and fills the application form — with a human always in control of the final click.**

Built with **LangGraph**, the **Anthropic Claude API**, **Pydantic structured outputs**, **Typst** and **browser-use**.

> The goal of this project is less the job-hunting itself than the *engineering of a reliable agent network*: typed shared state, conditional routing, schema-enforced outputs, anti-hallucination guardrails, deterministic post-processing and human-in-the-loop checkpoints.

---

## Architecture

```mermaid
flowchart LR
    H["🔎 Hunter<br/>scraper.py<br/>(Indeed + LinkedIn)"] -->|new offers only| A
    DB[("SQLite<br/>jobs_history.db")] <-->|dedup + status| H

    subgraph G["LangGraph — typed shared state"]
        A["🧠 Analyst<br/>JobAnalysis"] --> R{"score ≥ 60 ?"}
        R -- yes --> W["✍️ Writer<br/>TailoredApplication"]
        R -- no --> X(["END · ignored"])
        W --> E(["END"])
    end

    KB[("master_profile.json<br/>knowledge base")] --> A
    KB --> W
    W --> P["📄 Typst compiler<br/>pdf_generator.py<br/>auto-fit to 1 page"]
    P --> HITL{"👤 Human<br/>confirmation"}
    HITL -- yes --> B["🌐 Browser agent<br/>applicator.py<br/>(browser-use)"]
    B --> S{"👤 Human clicks<br/>Submit"}
```

| Agent | File | Role |
|---|---|---|
| **Hunter** | `scraper.py` | Scrapes recent offers (Indeed, LinkedIn) with `python-jobspy`, skips those already processed (SQLite). |
| **Analyst** | `main.py` | Extracts the top-10 hard-skill keywords, scores the match /100, chooses a summary variant and the 2 best projects. Returns a validated `JobAnalysis`. |
| **Router** | `main.py` | Conditional edge: offers under 60/100 are dropped before any costly generation. |
| **Writer** | `main.py` | Produces a `TailoredApplication`: headline, summary, reordered skills, KMUTT bullets, projects, cover letter (in the offer's language). |
| **Compiler** | `pdf_generator.py` | Renders CV + cover letter to PDF with Typst; an auto-fit loop guarantees **exactly one page**. |
| **Navigator** | `applicator.py` | A browser agent fills the form and uploads the PDFs. Stops before *Submit* by default. |

---

## Design principles

**1. Typed shared state.** The graph state is a `TypedDict` (`offre_brute`, `profil_candidat`, `analyse`, `candidature`). Each agent reads what it needs and returns a partial update — no hidden coupling between nodes.

**2. Schema-enforced outputs.** Both LLM nodes use `with_structured_output(..., method="json_schema")` with Pydantic models (`JobAnalysis`, `TailoredApplication`). Downstream code never parses free text: it receives validated objects.

**3. Grounded generation, not free generation.** Agents work from a structured knowledge base (`master_profile.json`) containing a *bullet bank*, a *projects bank* with inclusion conditions, and explicit `tailoring_rules`. The prompts forbid inventing skills; the Writer only *selects, orders and rewords* existing material.

**4. Conditional routing to save cost and noise.** A cheap decision (`score_pertinence >= 60`) gates the more expensive writing step. Rejected offers are still logged with their score.

**5. Rule-based branching inside the LLM step.** Project selection is constrained (e.g. the agentic project is only allowed when the offer mentions LLMs / agents / NLP), which keeps the output explainable and auditable via `raison_go_nogo`.

**6. Deterministic post-processing.** Everything after the LLM is plain code: a Typst escaping layer (LLM text can't break the template), a font/margin/spacing ladder that recompiles until the CV fits one page, and a page counter on the produced PDF.

**7. Human-in-the-loop by design.** Two checkpoints: a `[o/n]` confirmation before launching the browser agent, and `auto_submit=False` by default so the human validates the form and clicks *Submit*.

**8. Idempotent persistence.** Every offer ends in SQLite with a status (`IGNORED`, `SAVED_PDF_ONLY`, `APPLIED`), so re-running never reprocesses the same URL.

---

## Project structure

```
.
├── main.py                       # LangGraph workflow (Analyst → Router → Writer) + CLI
├── scraper.py                    # Hunter agent + SQLite history
├── pdf_generator.py              # Typst CV / cover letter compiler (1-page auto-fit)
├── applicator.py                 # Browser agent (browser-use)
├── master_profile.example.json   # Knowledge-base template (copy to master_profile.json)
├── offre.example.txt             # Example job posting
├── requirements.txt
└── .env.example
```

---

## Getting started

**Prerequisites:** Python 3.11+, an [Anthropic API key](https://console.anthropic.com/), and Google Chrome (only for the browser agent).

```bash
git clone https://github.com/<your-username>/agentic-cv-hunter.git
cd agentic-cv-hunter

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then put your ANTHROPIC_API_KEY inside
cp master_profile.example.json master_profile.json   # then edit with your own data
```

### Mode 1 — Single offer (recommended to start)

```bash
cp offre.example.txt offre.txt     # paste a real job posting inside
python main.py
```

Output: `candidatures/<Company>_<Role>/` with a one-page CV and a cover letter in PDF, plus the Typst sources.

### Mode 2 — Full campaign

```bash
python main.py --campaign
```

Scrapes recent offers → analyses → generates PDFs → asks for confirmation → opens the browser agent to fill the form. It stops before *Submit* unless you set `auto_submit=True` in `main.py`.

---

## Configuration

| Item | Where | Notes |
|---|---|---|
| API key | `.env` → `ANTHROPIC_API_KEY` | Never committed (`.gitignore`). |
| Candidate data | `master_profile.json` | Contact info, summary variants, skills, bullet bank, projects bank, tailoring rules. |
| Match threshold | `verifier_pertinence()` in `main.py` | Default `60`. |
| Search query / location / volume | `lancer_campagne_candidatures()` | Default: 3 offers for testing. |
| Chrome path | `CHROME_PATH` env var | Defaults to the macOS path. |

---

## Known limitations

- The browser agent's instructions contain candidate-specific fields (name, school, start date) that should be moved into `master_profile.json` to make the project fully profile-agnostic.
- The CV template uses the *Helvetica Neue* font (macOS); on Linux/Windows Typst falls back to another font, which can change the auto-fit result.
- Scraping job boards can break or be rate-limited; check each platform's terms of use.
- Dependencies are not pinned yet.
- No automated tests yet — the Typst escaping and page-counting logic are the first candidates.

## Roadmap

- [ ] Add a *Critic* agent (LLM-as-judge) that checks the generated CV against the knowledge base to detect hallucinated claims before compilation
- [ ] Unit tests for `escape_typst` and the auto-fit loop
- [ ] Dockerfile and CI
- [ ] Observability (LangSmith / structured logs) for each node

## License

MIT — see [LICENSE](LICENSE).

---

*Author: Morgan Theleste — final-year engineering student (SeaTech, Data Science & Information Systems).*
