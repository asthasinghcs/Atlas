import { useAtlas } from "../../api/useAtlas";
import TopEntities from "../../components/dashboard/TopEntities/TopEntities";
import ExecutiveBrief from "../../components/dashboard/ExecutiveBrief/ExecutiveBrief";
import InsightList from "../../components/dashboard/InsightList/InsightList";
import StatsBar from "../../components/dashboard/StatsBar/StatsBar";
import "./Dashboard.css";

export default function Dashboard() {
    const { data, loading, error } = useAtlas("/dashboard/");
    return (
        <section className="dashboard">
            <header className="signals-heading">
                <h1>Signals</h1>
                <p>Coverage and mention changes in Atlas’s document corpus.</p>
            </header>
            {loading && <p role="status">Loading corpus signals…</p>}
            {error && <p role="alert">{error}</p>}
            {data && (
                <>
                    <StatsBar dashboard={data} />
                    <ExecutiveBrief brief={data.executive_brief} />
                    <div className="intelligence-grid">
                        <TopEntities entities={data.top_entities} />
                        <InsightList insights={data.insights} />
                    </div>
                </>
            )}
        </section>
    );
}
