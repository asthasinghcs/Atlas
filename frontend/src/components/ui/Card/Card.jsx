import "./Card.css";

function Card({
    title,
    subtitle,
    children,
    actions,
    className = ""
}) {

    return (

        <section className={`atlas-card ${className}`}>

            {(title || subtitle || actions) && (

                <header className="atlas-card-header">

                    <div>

                        {title && (
                            <h3 className="atlas-card-title">
                                {title}
                            </h3>
                        )}

                        {subtitle && (
                            <p className="atlas-card-subtitle">
                                {subtitle}
                            </p>
                        )}

                    </div>

                    {actions && (
                        <div className="atlas-card-actions">
                            {actions}
                        </div>
                    )}

                </header>

            )}

            <div className="atlas-card-body">

                {children}

            </div>

        </section>

    );

}

export default Card;