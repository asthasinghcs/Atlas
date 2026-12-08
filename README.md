# Atlas

Atlas is a personal capital intelligence workstation. It helps an analyst turn company disclosures and other sources into a reviewable record of how a risk could travel through a business or industry.

**[Open the Atlas v4 demo](https://asthasinghcs.github.io/Atlas/)** · [Southwest–Boeing timeline](https://asthasinghcs.github.io/Atlas/#/?case=edgar-commercial-aircraft-2025) · [Discovery](https://asthasinghcs.github.io/Atlas/#/discovery)

![Atlas v4 exposure map with the TSMC supplier hub, selectable customer nodes, and the exact filing evidence for AMD](docs/screenshots/research-workbench.png)

The public demo includes the 36-company research cohort, supplier exposure maps, dated revisions, and exact source citations. It serves a read-only snapshot. The local FastAPI and database setup below enables imports and authenticated evidence reviews.

## Try the research workflow

Install Python 3.12 and Node.js 22. For a local demo, use SQLite. For day-to-day ingestion, use PostgreSQL 17 and set `ATLAS_DATABASE_URL` or the `POSTGRES_*` values from [backend/.env.example](backend/.env.example).

From the repository root:

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

Set `ATLAS_DATABASE_URL` in the backend shell:

```sh
export ATLAS_DATABASE_URL=sqlite:///./atlas.sqlite3
```

On PowerShell, use `$env:ATLAS_DATABASE_URL = 'sqlite:///./atlas.sqlite3'`.

```sh
python -m alembic upgrade head
python -m research.import_case ../examples/research/euv-01.json
python -m research.import_case ../examples/research/euv-02.json
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the repository root:

```sh
cd frontend
npm ci
npm run dev
```

Open [Atlas on localhost](http://localhost:5173). Select a company on the exposure map to filter the evidence ledger. Use the dated revision rail to switch snapshots and compare hypotheses.

The public demo is deployed through GitHub Pages. To refresh its reviewed snapshot from a clean v4 database, run `python -m research.export_demo ../examples/public-demo.json` from `backend/`. GitHub Actions publishes the demo-mode build and snapshot from `main`.

## How the research records work

- A research revision captures a question, a hypothesis, assumptions, open questions, and typed dependencies. Every dependency cites an exact character span in a stored source, with a publisher, publication date, link, and location.
- An analyst reviews the scope and tags each passage as supporting, qualifying, or contradicting a dependency. Contested dependencies remain visible in the ledger and are excluded from computed paths. The path engine follows links from supplier to consumer and only joins a second hop in the same analyst-assigned product channel.
- The research importer appends revisions in date order and can safely repeat an identical import. Historical revisions keep their original evidence and analyst notes. The source bundle in `examples/research` demonstrates the import format.
- An updated source at an existing URL receives a new stored document. Earlier revisions still reference the original content.
- RSS ingestion and the co-mention screen provide discovery signals. Co-mentions indicate shared documents. The research workflow uses a separate typed relationship model for source-backed claims.

## Import the Atlas v1 research cohort

Atlas v1 uses a fixed FY2025 cohort of 36 issuers across semiconductors, aviation, beverages, and biopharma. It reads original annual reports from [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). The semiconductor cohort covers 30 issuers. The cross-sector cohort covers Southwest Airlines and Boeing, Coca-Cola Consolidated and The Coca-Cola Company, and Kiniksa Pharmaceuticals and Regeneron Pharmaceuticals.

From `backend/`, run the migrations, then set `ATLAS_SEC_USER_AGENT` to the application name followed by an operator contact email, as described in the [SEC developer guidance](https://www.sec.gov/about/webmaster-frequently-asked-questions#developers). Atlas sends this value only as the HTTP User-Agent for its SEC requests. Keep it in your environment or an untracked `.env` file.

```sh
export ATLAS_SEC_USER_AGENT="Atlas research workspace YOUR_CONTACT_EMAIL"
python -m alembic upgrade head
python -m ingestion.edgar --fiscal-year 2025 --cohort v1
```

In PowerShell, use `$env:ATLAS_SEC_USER_AGENT = 'Atlas research workspace YOUR_CONTACT_EMAIL'`. The command prints a workbench URL for each of the five investigations. Use `--cohort cross-sector` to import the six new filings on their own. In the workbench, search the evidence ledger by company, product, or passage. Use the revision selector and comparison panel to see changes in dependencies and citations over time.

## Review sources in Atlas v2

Run `python -m alembic upgrade head`, then import with `python -m ingestion.edgar --fiscal-year 2025 --cohort v2`. The issuer cohort stays fixed. The commercial aircraft investigation now includes the [FAA statement on Boeing airworthiness certificates](https://www.faa.gov/newsroom/faa-statement-boeing-airworthiness-certificates) alongside Southwest's filing. Atlas uses the FAA statement as regulatory context and retains the previous saved revision.

In the evidence ledger, open **Review this passage** to agree, question, or challenge a specific excerpt. Review writes use the workspace's existing `ATLAS_WRITE_TOKEN`. Enter the token in the review form. Atlas saves the review on the server against that evidence item and keeps the published finding and source excerpt intact.

An SEC HTTP 403 stops the import before publication. If the SEC reports an undeclared automated tool with a valid contact already configured, check its access guidance for the network you are using before rerunning.

- The fiscal year is the year the reported period ended. The importer selects original 10-K or 20-F filings from recent submissions and checks the CIK in both the submission record and the primary filing. Amendments are outside this pilot.
- The workspace stores the filing's normalized visible text and SEC accession. Each dependency carries the exact span from that text, zero-based start and exclusive end offsets, and a link to the original SEC filing. The matcher reads across visual line breaks, which remain in the stored span.
- The matcher requires an affirmative disclosure naming a supplier and a supported product in the same passage. The filing still enters the corpus when a supplier is unnamed or no supported phrase is found. The workbench labels these revisions as SEC filing analysis.
- Foundry links preserve the scope of each disclosure. GCT Semiconductor names three suppliers with distinct product and process roles. Credo's exclusive wafer sourcing applies to the fiscal year it specifies. Power Integrations names three contracted foundries for the bulk of its silicon wafers without specifying individual allocations in that passage. Peraso's discontinued process and unnamed contractors in filings such as onsemi's are stored without creating a dependency.
- A dependency can also cite a qualifying passage from the same filing. Navitas reports TSMC as an existing GaN wafer partner and separately reports TSMC's intended exit from that production in July 2027. Valens reports wafers designed for TSMC's process and a future Samsung Foundry plan. Atlas records the design dependency and withholds a current Samsung dependency.
- Repeated runs reuse stored filings and unchanged research revisions. The importer stops a failed batch before publishing partial findings. Requests are sequential, limited to two per second per process, and use fixed SEC hosts.

## Operations

### Follow supplier risk over time in v4

After importing the v2 cohort, run `python -m research.update_aircraft` from `backend/`. The command verifies reviewed passages against the full Boeing and Southwest Q3 2026 SEC filings and publishes a dated follow-up in the existing aviation case. The timeline keeps the annual-filing and FAA revisions accessible. Select a node on the exposure map to filter the evidence ledger, then compare the earlier and later hypotheses.

### Discovery in Atlas v3

Open **Discovery** to find shared supplier exposure supported by multiple publishers in the same product channel, changes between recorded revisions, source disagreements, qualifications, and analyst challenges. Each signal includes the cited text and its saved revision. Revision changes identify changes in the evidence record. Exposure signals leave the probability, timing, and financial impact open.

- **Existing databases.** Back up the database before applying migrations. The initial migration adopts the existing legacy tables and creates missing tables. The next migration adds research tables. Run `python -m alembic upgrade head` once before starting the API.
- **Feed ingestion.** Install the English spaCy model with `python -m spacy download en_core_web_sm`, then run `python -m run_ingestion` from `backend`. The worker reads configured HTTPS feeds with bounded reads and stores their supplied contents. Schedule this command externally for recurring ingestion.
- **Private workspace.** The API is intended for local use. Read endpoints can return stored research and documents. Keep it on loopback or place it behind your authenticated gateway before sharing it. Set explicitly allowed hosts with `ATLAS_ALLOWED_HOSTS` when required by the gateway. The dev frontend proxies `/api` to the backend. Configure the same proxy if serving a built frontend.
- **Writes.** Research revisions are imported locally. HTTP document creation, maintenance snapshots, and cleanup require an explicit bearer token of at least 32 characters via `ATLAS_WRITE_TOKEN`. Keep the token server-side.

## Checks

```sh
# In backend/
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v

# In frontend/
npm ci
npm run lint
npm run build
```

Set `ATLAS_TEST_POSTGRES_URL` to a disposable PostgreSQL instance for the migration and concurrent retry integration test. CI runs that integration test against PostgreSQL 17.

To verify the complete FY2025 SEC filings, set `ATLAS_SEC_USER_AGENT` as above and opt in from `backend/`:

```sh
ATLAS_SEC_LIVE_TEST=1 python -m unittest discover -s tests -p test_edgar_live.py -v
```

Run the live suite with `python -m unittest discover -s tests -p 'test_edgar*.py' -v` to verify all 36 filings and 50 dependency pairs. In PowerShell, set `$env:ATLAS_SEC_LIVE_TEST = '1'` first. The live checks verify issuer identities, original SEC URLs, and exact offsets for supporting and qualifying passages.

[Implementation status](docs/roadmap/current-state.md) · [Roadmap](docs/roadmap/roadmap.md)
