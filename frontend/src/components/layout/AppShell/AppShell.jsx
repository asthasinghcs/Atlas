import { Outlet } from "react-router-dom";
import PageContainer from "../../ui/PageContainer/PageContainer";
import Sidebar from "../Sidebar/Sidebar";
import "./AppShell.css";

export default function AppShell() {
    return (
        <div className="app-shell">
            <a className="skip-link" href="#workspace">Skip to workspace</a>
            <Sidebar />
            <main className="page-content" id="workspace">
                <PageContainer><Outlet /></PageContainer>
            </main>
        </div>
    );
}
