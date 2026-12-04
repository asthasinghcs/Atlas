import Panel from "../../ui/Panel/Panel";
import EntityCard from "../../entity/EntityCard/EntityCard";

function TopEntities({ entities }) {

    return (

        <Panel
            title="Top Influential Entities"
            subtitle="Organizations, products and technologies with the highest influence across the intelligence graph."
        >

            {entities.map((entity) => (

                <EntityCard
                    key={entity.entity}
                    entity={entity}
                />

            ))}

        </Panel>

    );

}

export default TopEntities;