# Current implementation

Atlas has two inputs for research. Configured news feeds contribute entity mentions and coverage history. Curated source bundles contribute evidence-backed business dependencies and dated hypotheses.

## Research

The live workflow is versioned supply-chain investigation. The EUV example maps a supplier to direct and second-order exposures. Its sources consist of one issuer filing and one joint announcement. The TSMC link is a future plan. The interface shows the applicable revision, direct and inferred paths, working assumptions, and source passages side by side.

The research store uses PostgreSQL tables managed by Alembic. SQLite supports the local demo. The importer records exact source spans, rejects future-dated sources for a version, and preserves previous revisions. Traversal is capped at two hops. Each inferred path is conditional on the investigation’s assumptions and analyst-assigned product channel.

The semiconductor pilot imports 30 original annual SEC filings, checks identities against EDGAR CIKs, and stores normalized text by accession. Separate investigations track EUV equipment and wafer foundries. The FY2025 acceptance test checks 47 scoped dependency pairs and exact source ranges against the full filings. The latest expansion covers Allegro MicroSystems, QuickLogic, and Impinj. The Navitas case records TSMC's announced GaN production exit as separate qualifying evidence.

## Corpus signals

The fixed v1 SEC cohort adds six issuers across aviation, beverages, and biopharma. The five filing investigations together cover 36 original filings and 50 dependencies. The workbench supports evidence search and comparison with the previous saved revision.

Atlas v2 keeps the same issuer cohort and adds a dated FAA publication to the commercial aircraft investigation. The workbench stores authenticated review notes against individual passages, including questions and challenges, while retaining the published evidence and its prior revisions.

Atlas v3 adds evidence-backed discovery over the same cohort. Shared supplier exposure requires different consumers and supporting publishers within a product channel. Source conflicts, analyst challenges, qualifications, and changes to saved revisions are surfaced with their citations and limits. Changes in the research record do not establish a change in market activity.

RSS extraction, co-mentions, and day-to-day mention changes provide leads for investigation. The original coverage score is a heuristic over counts in Atlas’s corpus. Its values have no calibration as financial influence, outcome probability, or confidence.

## Remaining gaps

The corpus is still concentrated in technology news. The filing adapter's dependency rules target explicit equipment and foundry supplier disclosures from the pilot issuers. Atlas needs a broader filing evaluation set and adapters for regulatory notices and transcripts. It also needs a workflow for independently reviewing proposed relationships and linking identities across source systems.
