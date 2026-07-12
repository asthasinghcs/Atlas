import Panel from "../../ui/Panel/Panel";

import "./ExecutiveBrief.css";

function ExecutiveBrief({ brief }) {

    return (

        <Panel
            title="Executive Intelligence Brief"
            subtitle="AI-generated summary of the current intelligence landscape."
        >

            <div className="brief-container">

                <div className="brief-status">

                    <span className="status-dot"></span>

                    <span>Live Intelligence</span>

                </div>

                <p className="brief-text">

                    {brief}

                </p>

            </div>

        </Panel>

    );

}

export default ExecutiveBrief;