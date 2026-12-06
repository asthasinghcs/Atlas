import { useState } from "react";
import { Link } from "react-router-dom";
import { useAtlas } from "../../api/useAtlas";
import "./Research.css";

const labels = {
    conflict: "Conflicting evidence",
    challenge: "Analyst challenge",
    shared_supplier: "Shared supplier exposure",
    change: "Revision change",
    qualification: "Qualified finding",
};

export default function Discovery() {
    const [kind, setKind] = useState("");
    const result = useAtlas("/research/discovery/");
    const date = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "UTC" });
    const signals = (result.data?.signals ?? []).filter((signal) => !kind || signal.kind === kind);
    return (
        <div className="research">
            <header className="research-top"><h1>Discovery</h1></header>
            {result.loading && <p role="status">Finding evidence-backed signals…</p>}
            {result.error && <p role="alert">{result.error}</p>}
            {result.data && (
                <>
                    <label className="revision-picker discovery-filter">Signal type
                        <select value={kind} onChange={(event) => setKind(event.target.value)}>
                            <option value="">All signals</option>
                            {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                        </select>
                    </label>
                    {signals.length === 0 && <p role="status">No signals match this view.</p>}
                    {result.data.truncated && <p role="status">Showing a limited set of signals.</p>}
                    {signals.map((signal, index) => (
                        <article className="discovery-signal" key={`${signal.kind}:${signal.title}:${index}`}>
                            <p className="eyebrow">{labels[signal.kind]}</p>
                            <h2>{signal.title}</h2>
                            <p className="section-note">{signal.uncertainty}</p>
                            <details>
                                <summary>Inspect {signal.findings.length} {signal.findings.length === 1 ? "finding" : "findings"}</summary>
                                {signal.findings.map(({ case_slug, revision, as_of, dependency }) => (
                                    <section className="evidence-claim" key={dependency.id}>
                                        <h3>{dependency.consumer} → {dependency.supplier}</h3>
                                        <p className="claim-scope">{dependency.scope}</p>
                                        <Link to={`/?case=${encodeURIComponent(case_slug)}&revision=${revision}`}>
                                            Open research revision {revision} · {date.format(new Date(as_of))}
                                        </Link>
                                        {dependency.evidence.map((item) => (
                                            <figure className="citation" key={item.id}>
                                                <figcaption>
                                                    <span>{item.publisher} · {item.stance}</span>
                                                    <a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a>
                                                    <span>{item.locator} · {item.excerpt_start}–{item.excerpt_end}</span>
                                                </figcaption>
                                                <blockquote>“{item.excerpt}”</blockquote>
                                            </figure>
                                        ))}
                                    </section>
                                ))}
                            </details>
                        </article>
                    ))}
                </>
            )}
        </div>
    );
}
