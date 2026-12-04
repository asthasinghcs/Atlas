# Current implementation

Atlas has two inputs for research. Configured news feeds contribute entity mentions and coverage history. Curated source bundles contribute evidence-backed business dependencies and dated hypotheses.

## Research

The live workflow is versioned supply-chain investigation. The EUV example maps a supplier to direct and second-order exposures. Its sources consist of one issuer filing and one joint announcement. The TSMC link is a future plan. The interface shows the applicable revision, direct and inferred paths, working assumptions, and source passages side by side.

The research store uses PostgreSQL tables managed by Alembic. SQLite supports the local demo. The importer records exact source spans, rejects future-dated sources for a version, and preserves previous revisions. Traversal is capped at two hops. Each inferred path is conditional on the investigation’s assumptions and analyst-assigned product channel.

## Corpus signals

RSS extraction, co-mentions, and day-to-day mention changes provide leads for investigation. The original coverage score is a heuristic over counts in Atlas’s corpus. Its values have no calibration as financial influence, outcome probability, or confidence.

## Remaining gaps

The corpus is still concentrated in technology news. The research example uses curated excerpts. Atlas needs tested adapters for filings, regulatory notices, and transcripts, with stable entity IDs across source systems. It also needs a review workflow for proposing and independently checking relationships, dated signals for a larger corpus, and a repeatable evaluation set with positive, contradictory, and unresolved cases.
