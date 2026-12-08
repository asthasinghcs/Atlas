import { Link, NavLink } from "react-router-dom";
import "./Sidebar.css";

const sections = [
    { path: "/", label: "Research" },
    { path: "/discovery", label: "Discovery" },
    { path: "/signals", label: "Signals" },
    { path: "/graph", label: "Co-mentions" },
];
const navigation = import.meta.env.MODE === "demo" ? sections.slice(0, 2) : sections;

export default function Sidebar() {
    return (
        <aside className="sidebar">
            <Link className="sidebar-brand" to="/">
                <span className="brand-mark" aria-hidden="true">A</span>
                <span>
                    <strong>Atlas</strong>
                </span>
            </Link>
            <nav className="sidebar-nav" aria-label="Workspace">
                {navigation.map(({ path, label }) => (
                    <NavLink key={path} to={path} end={path === "/"}>{label}</NavLink>
                ))}
            </nav>
            {import.meta.env.MODE === "demo" && <span className="demo-label">Read-only demo</span>}
        </aside>
    );
}
