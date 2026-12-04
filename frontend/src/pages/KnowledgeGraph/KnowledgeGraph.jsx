import { useState } from "react";
import { useAtlas } from "../../api/useAtlas";
import "./KnowledgeGraph.css";

export default function KnowledgeGraph() {
    const { data, error, loading } = useAtlas("/knowledge-graph/");
    const [query, setQuery] = useState("");
    const byId = new Map(data?.nodes.map((node) => [node.id, node.label]) ?? []);
    const filter = query.trim().toLocaleLowerCase();
    const matches = (id) => byId.get(id)?.toLocaleLowerCase().includes(filter);
    const visible = data?.edges.filter((edge) => matches(edge.source) || matches(edge.target)) ?? [];

    return (
        <section className="co-mentions">
            <h1>Co-mentions</h1>
            <p>Entities appearing in the same document. Open Research for evidence-backed dependencies.</p>
            {loading && <p role="status">Loading co-mentions…</p>}
            {error && <p role="alert">{error}</p>}
            {data && (
                <>
                    <label>Filter by entity
                        <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
                    </label>
                    {visible.length > 0 ? (
                        <div className="table-wrap">
                            <table>
                                <thead><tr><th>Entity</th><th>Co-mentioned with</th><th>Shared documents</th></tr></thead>
                                <tbody>
                                    {visible.map(({ source, target, weight }) => (
                                        <tr key={`${source}-${target}`}>
                                            <td>{byId.get(source)}</td><td>{byId.get(target)}</td><td>{weight}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    ) : <p>{filter ? "No matching pairs." : "Ingest documents with shared entities to see pairs."}</p>}
                </>
            )}
        </section>
    );
}
