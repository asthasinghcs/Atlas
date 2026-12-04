import Panel from "../../ui/Panel/Panel";

import "./InsightList.css";

function InsightList({ insights }) {

    return (

        <Panel
            title="Intelligence Insights"
            subtitle="Key findings generated from the latest intelligence analysis."
        >

            <ul className="insight-list">

                {insights.map((insight, index) => (

                    <li
                        key={index}
                        className="insight-item"
                    >

                        <span className="insight-index">

                            {String(index + 1).padStart(2, "0")}

                        </span>

                        <span className="insight-text">

                            {insight}

                        </span>

                    </li>

                ))}

            </ul>

        </Panel>

    );

}

export default InsightList;