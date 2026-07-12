import "./Panel.css";

function Panel({
    title,
    subtitle,
    children,
    className = ""
}) {

    return (

        <section className={`atlas-panel ${className}`}>

            {(title || subtitle) && (

                <header className="atlas-panel-header">

                    {title && (
                        <h2>{title}</h2>
                    )}

                    {subtitle && (
                        <p>{subtitle}</p>
                    )}

                </header>

            )}

            <div className="atlas-panel-body">

                {children}

            </div>

        </section>

    );

}

export default Panel;