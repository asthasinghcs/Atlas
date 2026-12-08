import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { submitEvidenceReview, useAtlas } from "../../api/useAtlas";
import "./Research.css";

const statusLabels = {
    source_reported: "Source-reported",
    qualified: "Qualified",
    contested: "Contested",
    insufficient: "Insufficient evidence",
};

const stanceLabels = { supports: "Supports", qualifies: "Qualifies", contradicts: "Contradicts" };
const verdictLabels = { agree: "Agree", question: "Question", challenge: "Challenge" };

function formatDate(date) {
    return new Intl.DateTimeFormat("en", {
        dateStyle: "medium", timeZone: "UTC",
    }).format(new Date(date));
}

function SourceReview({ evidenceId }) {
    const [open, setOpen] = useState(false);
    const [saved, setSaved] = useState([]);
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);
    const reviews = useAtlas(open ? `/research/evidence/${evidenceId}/reviews` : null);
    const entries = [...new Map([...saved, ...(reviews.data ?? [])].map((review) => [review.id, review])).values()]
        .sort((left, right) => right.id - left.id);

    async function submit(event) {
        event.preventDefault();
        if (saving) return;
        const form = event.currentTarget;
        const fields = new FormData(form);
        const note = fields.get("note").trim();
        if (!note) {
            setError("Enter a reason for your review.");
            return;
        }
        setError("");
        setSaving(true);
        try {
            const review = await submitEvidenceReview(evidenceId, { verdict: fields.get("verdict"), note }, fields.get("token"));
            setSaved((previous) => [review, ...previous]);
            form.reset();
        } catch (failure) {
            setError(failure.message);
        } finally {
            setSaving(false);
        }
    }

    return (
        <details className="source-review" onToggle={(event) => setOpen(event.currentTarget.open)}>
            <summary>Review this passage</summary>
            {reviews.loading && <p role="status">Loading reviews…</p>}
            {reviews.error && <p role="alert">{reviews.error}</p>}
            {entries.length > 0 && (
                <ul aria-label="Saved reviews">
                    {entries.map((review) => (
                        <li key={review.id}>
                            <strong>{verdictLabels[review.verdict]}</strong> · {formatDate(review.created_at)}
                            <p>{review.note}</p>
                        </li>
                    ))}
                </ul>
            )}
            <form onSubmit={submit}>
                <p>Reviews stay with this passage and revision. They leave the published finding intact.</p>
                <label>Verdict<select name="verdict" defaultValue="question">
                    {Object.entries(verdictLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select></label>
                <label>Reason<textarea name="note" required maxLength={2000} rows={3} /></label>
                <label>Workspace write token<input name="token" type="password" required autoComplete="off" /></label>
                {error && <p role="alert">{error}</p>}
                <button type="submit" disabled={saving}>{saving ? "Saving…" : "Save review"}</button>
            </form>
        </details>
    );
}

function EvidenceLedger({ dependencies }) {
    const [search, setSearch] = useState("");
    const terms = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const matches = dependencies.filter((dependency) => {
        const fields = [
            dependency.consumer, dependency.supplier, dependency.scope,
            ...dependency.evidence.flatMap((item) => [item.publisher, item.title, item.excerpt]),
        ].join(" ").toLowerCase();
        return terms.every((term) => fields.includes(term));
    });
    return (
        <aside className="evidence-ledger" aria-labelledby="evidence-heading">
            <h2 id="evidence-heading">Evidence ledger</h2>
            <label className="evidence-search">
                <span>Find evidence</span>
                <input type="search" value={search} onChange={(event) => setSearch(event.target.value)}
                    placeholder="Company, product, or passage" />
            </label>
            {terms.length > 0 && (
                <p className="section-note" role="status">
                    {matches.length === 0 ? "No matching dependencies." : `${matches.length} of ${dependencies.length} dependencies`}
                </p>
            )}
            {matches.map((dependency) => (
                <section key={dependency.id} className="evidence-claim">
                    <div className="claim-meta">
                        <span data-evidence-status={dependency.status}>{statusLabels[dependency.status]}</span>
                        <span>{dependency.state === "planned" ? "Planned dependency" : "Reported dependency"}</span>
                    </div>
                    <h3>{dependency.consumer} → {dependency.supplier}</h3>
                    <p className="claim-scope">{dependency.scope}</p>
                    {[...dependency.evidence].sort((left, right) => left.published_at.localeCompare(right.published_at)).map((item) => (
                        <figure className="citation" key={item.id}>
                            <figcaption>
                                <span>{item.publisher} · {item.source_type}</span>
                                <a href={item.url} target="_blank" rel="noopener noreferrer">
                                    {item.title}<span aria-hidden="true"> ↗</span>
                                </a>
                                <span>{item.locator} · <time dateTime={item.published_at}>{formatDate(item.published_at)}</time></span>
                            </figcaption>
                            <blockquote>“{item.excerpt}”</blockquote>
                            <p><strong>{stanceLabels[item.stance]}.</strong> {item.note}</p>
                            {import.meta.env.MODE !== "demo" && <SourceReview evidenceId={item.id} />}
                        </figure>
                    ))}
                </section>
            ))}
        </aside>
    );
}

function dependencyKey(dependency) {
    return JSON.stringify([dependency.consumer, dependency.supplier, dependency.channel, dependency.scope]);
}

function evidenceSignature(dependency) {
    return JSON.stringify([
        dependency.state, dependency.status,
        dependency.evidence.map((item) => JSON.stringify([
            item.url, item.published_at, item.stance, item.excerpt, item.excerpt_start, item.excerpt_end,
        ])).sort(),
    ]);
}

function RevisionChanges({ record }) {
    const [expanded, setExpanded] = useState(false);
    const previous = record.revisions.find((revision) => revision.version === record.version - 1);
    const history = useAtlas(expanded && previous
        ? `/research/${encodeURIComponent(record.slug)}?version=${previous.version}`
        : null);
    if (!previous) return null;

    const before = new Map(history.data?.dependencies.map((dependency) => [dependencyKey(dependency), dependency]));
    const after = new Map(record.dependencies.map((dependency) => [dependencyKey(dependency), dependency]));
    const groups = [
        ["Added", record.dependencies.filter((dependency) => !before.has(dependencyKey(dependency)))],
        ["Removed", (history.data?.dependencies ?? []).filter((dependency) => !after.has(dependencyKey(dependency)))],
        ["Evidence or status changed", record.dependencies.filter((dependency) => {
            const earlier = before.get(dependencyKey(dependency));
            return earlier && evidenceSignature(earlier) !== evidenceSignature(dependency);
        })],
    ];

    return (
        <details className="revision-changes" onToggle={(event) => setExpanded(event.currentTarget.open)}>
            <summary>Compare with {formatDate(previous.as_of)} · v{previous.version}</summary>
            {history.loading && <p role="status">Loading previous revision…</p>}
            {history.error && <p role="alert">{history.error}</p>}
            {history.data && history.data.hypothesis !== record.hypothesis && (
                <section className="hypothesis-diff">
                    <h3>Earlier hypothesis</h3><p>{history.data.hypothesis}</p>
                    <h3>Selected hypothesis</h3><p>{record.hypothesis}</p>
                </section>
            )}
            {history.data && (groups.every(([, items]) => items.length === 0)
                ? <p>Dependency evidence and status match the previous revision.</p>
                : groups.filter(([, items]) => items.length > 0).map(([label, items]) => (
                    <section key={label}>
                        <h3>{label} ({items.length})</h3>
                        <ul>
                            {items.map((item) => (
                                <li key={dependencyKey(item)}><strong>{item.consumer} → {item.supplier}</strong> · {item.scope}</li>
                            ))}
                        </ul>
                    </section>
                )))}
        </details>
    );
}

function Investigation({ record, onRevisionChange }) {
    const [selectedPath, setSelectedPath] = useState(null);
    const byId = new Map(record.dependencies.map((item) => [item.id, item]));
    const selected = selectedPath === null ? null : record.paths[selectedPath];
    const evidence = selected
        ? selected.dependency_ids.map((id) => byId.get(id))
        : record.dependencies;

    return (
        <article className="investigation">
            <header className="investigation-header">
                <div>
                    <p className="eyebrow">
                        {record.origin === "edgar" ? "SEC filing analysis" : "Supply-chain investigation"}
                    </p>
                    <h2>{record.title}</h2>
                    <p className="investigation-question">{record.question}</p>
                </div>
                <span className="investigation-date">As of {formatDate(record.as_of)}</span>
            </header>
            <nav className="revision-rail" aria-label="Research timeline">
                {[...record.revisions].reverse().map((revision) => (
                    <button key={revision.version} type="button" aria-current={revision.version === record.version ? "step" : undefined}
                        onClick={() => onRevisionChange(revision.version)}>
                        <span>v{revision.version}</span>
                        <time dateTime={revision.as_of}>{formatDate(revision.as_of)}</time>
                    </button>
                ))}
            </nav>

            <div className="investigation-layout">
                <div className="findings">
                    <section className="path-section">
                        <div className="network-heading">
                            <h2>Exposure map</h2>
                            <button className="evidence-jump" type="button"
                                onClick={() => document.getElementById("evidence-heading")?.scrollIntoView()}>
                                Inspect evidence ↓
                            </button>
                        </div>
                        <div className="network-canvas">
                            <button type="button" className="network-node network-root"
                                aria-pressed={selectedPath === null} onClick={() => setSelectedPath(null)}>
                                <span>Supplier</span><strong>{record.anchor}</strong>
                            </button>
                            <div className="network-spokes">
                                {record.paths.length === 0 && <p>No supported downstream paths.</p>}
                                {record.paths.map((path, index) => {
                                    const edges = path.dependency_ids.map((id) => byId.get(id));
                                    const target = edges.at(-1);
                                    return (
                                        <button className="network-node network-leaf" key={path.dependency_ids.join("-")} type="button"
                                            aria-pressed={selectedPath === index}
                                            onClick={() => setSelectedPath(selectedPath === index ? null : index)}>
                                            <span>{edges.length === 1 ? "Direct dependency" : `Via ${edges[0].consumer} · inference`}</span>
                                            <strong>{target.consumer}</strong>
                                            <small>{statusLabels[target.status]}</small>
                                        </button>
                                    );
                                })}
                            </div>
                        </div>
                        {(selected || record.paths_truncated) && (
                            <div className="path-controls">
                                {selected && <button type="button" onClick={() => setSelectedPath(null)}>Show all evidence</button>}
                                {record.paths_truncated && <span>First 50 paths shown.</span>}
                            </div>
                        )}
                    </section>
                    <section className="hypothesis">
                        <h2 className="eyebrow">Working hypothesis</h2>
                        <p>{record.hypothesis}</p>
                    </section>
                    <RevisionChanges record={record} />
                    <section className="research-notes">
                        <div>
                            <h2>Assumptions</h2>
                            <ul>{record.assumptions.map((item) => <li key={item}>{item}</li>)}</ul>
                        </div>
                        <div>
                            <h2>Open questions</h2>
                            <ul>{record.unknowns.map((item) => <li key={item}>{item}</li>)}</ul>
                        </div>
                    </section>
                </div>
                <EvidenceLedger dependencies={evidence} />
            </div>
        </article>
    );
}

export default function Research() {
    const [params, setParams] = useSearchParams();
    const library = useAtlas("/research/");
    const cases = library.data ?? [];
    const slug = params.get("case") ?? cases[0]?.slug;
    const version = params.get("revision");
    const query = version ? `?version=${encodeURIComponent(version)}` : "";
    const detail = useAtlas(slug ? `/research/${encodeURIComponent(slug)}${query}` : null);

    return (
        <div className="research">
            <div className="research-top">
                <h1>Research workspace</h1>
            </div>
            {library.loading && <p role="status">Loading investigations…</p>}
            {library.error && <p role="alert">{library.error}</p>}
            {library.data && cases.length === 0 && (
                <p className="empty-research">No investigations yet. Import a reviewed case to begin.</p>
            )}
            {cases.length > 0 && (
                <>
                    <label className="case-picker">Investigation
                        <select value={slug} onChange={(event) => setParams({ case: event.target.value })}>
                            {cases.map((item) => <option key={item.slug} value={item.slug}>{item.title}</option>)}
                        </select>
                    </label>
                    <nav className="case-index" aria-label="Investigations">
                        {cases.map((item) => (
                            <Link key={item.slug} to={`?case=${item.slug}`}
                                aria-current={item.slug === slug ? "page" : undefined}>
                                {item.title}
                            </Link>
                        ))}
                    </nav>
                </>
            )}
            {detail.loading && <p role="status">Loading investigation…</p>}
            {detail.error && <p role="alert">{detail.error}</p>}
            {detail.data && (
                <Investigation record={detail.data} key={`${detail.data.slug}:${detail.data.version}`}
                    onRevisionChange={(value) => setParams({ case: detail.data.slug, revision: value })} />
            )}
        </div>
    );
}
