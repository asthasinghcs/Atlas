import { Link, NavLink } from "react-router-dom";
import "./Sidebar.css";

const sections = [
    { path: "/", label: "Research" },
    { path: "/discovery", label: "Discovery" },
    { path: "/signals", label: "Signals" },
    { path: "/graph", label: "Co-mentions" },
];

export default function Sidebar() {
    return (
        <aside className="sidebar">
            <Link className="sidebar-brand" to="/">
                <span className="brand-mark" aria-hidden="true">A</span>
                <span>
                    <strong>Atlas</strong>
                    <small>Capital intelligence</small>
                </span>
            </Link>
            <nav className="sidebar-nav" aria-label="Workspace">
                {sections.map(({ path, label }) => (
                    <NavLink key={path} to={path} end={path === "/"}>{label}</NavLink>
                ))}
            </nav>
        </aside>
    );
}
