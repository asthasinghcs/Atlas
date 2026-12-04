import Card from "../../ui/Card/Card";

import "./StatsBar.css";

function StatsBar({ dashboard }) {

    if (!dashboard || !dashboard.stats) {
        return null;
    }

    const stats = dashboard.stats;

    const cards = [
        {
            label: "Tracked Entities",
            value: stats.entities
        },
        {
            label: "Document–entity links",
            value: stats.relationships
        },
        {
            label: "Documents",
            value: stats.documents
        },
        {
            label: "Average coverage score",
            value: stats.average_influence
        }
    ];

    return (

        <div className="stats-grid">

            {cards.map((card) => (

                <Card
                    key={card.label}
                    className="stat-card"
                >

                    <p className="stat-label">

                        {card.label}

                    </p>

                    <h2 className="stat-value">

                        {card.value}

                    </h2>

                </Card>

            ))}

        </div>

    );

}

export default StatsBar;
