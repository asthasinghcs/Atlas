# Current implementation

Atlas has two inputs for research. Configured news feeds contribute entity mentions and coverage history. Curated source bundles contribute evidence-backed business dependencies and dated hypotheses.

## Research

The live workflow is versioned supply-chain investigation. The EUV example maps a supplier to direct and second-order exposures. Its sources consist of one issuer filing and one joint announcement. The TSMC link is a future plan. The interface shows the applicable revision, direct and inferred paths, working assumptions, and source passages side by side.

The research store uses PostgreSQL tables managed by Alembic. SQLite supports the local demo. The importer records exact source spans, rejects future-dated sources for a version, and preserves previous revisions. Traversal is capped at two hops. Each inferred path is conditional on the investigation’s assumptions and analyst-assigned product channel.

The semiconductor pilot also imports original annual SEC filings for ASML, Intel, and Lam Research. It checks filing identities against EDGAR CIKs, stores normalized text by accession, and proposes named EUV dependencies with exact source ranges. A live FY2025 acceptance run downloaded all three complete filings directly from EDGAR and verified both named links and their stored excerpts. The Lam Research filing was stored without creating a dependency.

## Corpus signals

RSS extraction, co-mentions, and day-to-day mention changes provide leads for investigation. The original coverage score is a heuristic over counts in Atlas’s corpus. Its values have no calibration as financial influence, outcome probability, or confidence.

## Remaining gaps

The corpus is still concentrated in technology news. The filing adapter covers one industry and three issuers, and its dependency rules target explicit EUV supplier disclosures. Atlas needs a broader filing evaluation set and adapters for regulatory notices and transcripts. It also needs a workflow for independently reviewing proposed relationships and linking identities across source systems.
