import Card from "../../ui/Card/Card";

import "./EntityCard.css";

function EntityCard({ entity }) {

    return (

        <Card className="entity-card">

            <div className="entity-card-header">

                <div>

                    <h3 className="entity-name">
                        {entity.entity}
                    </h3>

                    <p className="entity-type">
                        {entity.entity_type || "Tracked Entity"}
                    </p>

                </div>

                <div className="entity-rank">

                    #{entity.rank ?? "-"}

                </div>

            </div>

            <div className="entity-metrics">

                <div className="metric">

                    <span>Influence</span>

                    <strong>{entity.influence_score}</strong>

                </div>

                <div className="metric">

                    <span>Mentions</span>

                    <strong>{entity.mentions}</strong>

                </div>

                <div className="metric">

                    <span>Connections</span>

                    <strong>{entity.unique_connections}</strong>

                </div>

            </div>

        </Card>

    );

}

export default EntityCard;