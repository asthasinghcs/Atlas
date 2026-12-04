import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAtlas } from "../../api/useAtlas";
import "./Research.css";

const statusLabels = {
    source_reported: "Source-reported",
    qualified: "Qualified",
    contested: "Contested",
    insufficient: "Insufficient evidence",
};

const stanceLabels = { supports: "Supports", qualifies: "Qualifies", contradicts: "Contradicts" };

function formatDate(date) {
    return new Intl.DateTimeFormat("en", {
        dateStyle: "medium", timeZone: "UTC",
    }).format(new Date(date));
}

function EvidenceLedger({ dependencies }) {
    return (
        <aside className="evidence-ledger" aria-labelledby="evidence-heading">
            <h2 id="evidence-heading">Evidence ledger</h2>
            {dependencies.map((dependency) => (
                <section key={dependency.id} className="evidence-claim">
                    <div className="claim-meta">
                        <span data-evidence-status={dependency.status}>{statusLabels[dependency.status]}</span>
                        <span>{dependency.state === "planned" ? "Planned dependency" : "Reported dependency"}</span>
                    </div>
                    <h3>{dependency.consumer} → {dependency.supplier}</h3>
                    <p className="claim-scope">{dependency.scope}</p>
                    {dependency.evidence.map((item, index) => (
                        <figure className="citation" key={`${item.document_id}-${index}`}>
                            <figcaption>
                                <span>{item.publisher} · {item.source_type}</span>
                                <a href={item.url} target="_blank" rel="noopener noreferrer">
                                    {item.title}<span aria-hidden="true"> ↗</span>
                                </a>
                                <span>{item.locator} · {formatDate(item.published_at)}</span>
                            </figcaption>
                            <blockquote>“{item.excerpt}”</blockquote>
                            <p><strong>{stanceLabels[item.stance]}.</strong> {item.note}</p>
                        </figure>
                    ))}
                </section>
            ))}
        </aside>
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
                <label className="revision-picker">
                    <span className="eyebrow">Revision</span>
                    <select value={record.version} onChange={(event) => onRevisionChange(event.target.value)}>
                        {record.revisions.map((revision) => (
                            <option key={revision.version} value={revision.version}>
                                {formatDate(revision.as_of)} · v{revision.version}
                            </option>
                        ))}
                    </select>
                </label>
            </header>

            <div className="investigation-layout">
                <div className="findings">
                    <section className="hypothesis">
                        <h2 className="eyebrow">Working hypothesis</h2>
                        <p>{record.hypothesis}</p>
                    </section>
                    <section className="path-section">
                        <h2>Exposure paths</h2>
                        <p className="section-note">Potential downstream effects from {record.anchor}. Select a path to inspect its sources.</p>
                        <div className="path-list">
                            {record.paths.length === 0 && <p>No supported path from this supplier in this revision.</p>}
                            {record.paths.map((path, index) => {
                                const chain = path.dependency_ids.map((id) => byId.get(id).consumer);
                                return (
                                    <button className="exposure-path" key={path.dependency_ids.join("-")} type="button"
                                        aria-pressed={selectedPath === index}
                                        onClick={() => setSelectedPath(selectedPath === index ? null : index)}>
                                        <span className="path-level">
                                            {chain.length === 1 ? "Direct dependency" : "Second order · inference"}
                                        </span>
                                        <span className="path-chain">{[record.anchor, ...chain].join(" → ")}</span>
                                    </button>
                                );
                            })}
                        </div>
                        {(selected || record.paths_truncated) && (
                            <div className="path-controls">
                                {selected && <button type="button" onClick={() => setSelectedPath(null)}>Show all evidence</button>}
                                {record.paths_truncated && <span>First 50 paths shown.</span>}
                            </div>
                        )}
                    </section>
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
                <h1>Research</h1>
                <p>Investigations, supporting sources, and revisions.</p>
            </div>
            {library.loading && <p role="status">Loading investigations…</p>}
            {library.error && <p role="alert">{library.error}</p>}
            {library.data && cases.length === 0 && (
                <p className="empty-research">No investigations yet. Import a reviewed case to begin.</p>
            )}
            {cases.length > 0 && (
                <nav className="case-index" aria-label="Investigations">
                    {cases.map((item) => (
                        <Link key={item.slug} to={`?case=${item.slug}`}
                            aria-current={item.slug === slug ? "page" : undefined}>
                            {item.title}
                        </Link>
                    ))}
                </nav>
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
