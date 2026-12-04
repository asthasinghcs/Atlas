import { Link, Route, Routes } from "react-router-dom";
import AppShell from "../components/layout/AppShell/AppShell";
import Dashboard from "../pages/Dashboard/Dashboard";
import KnowledgeGraph from "../pages/KnowledgeGraph/KnowledgeGraph";
import Research from "../pages/Research/Research";

export default function AppRoutes() {
    return (
        <Routes>
            <Route element={<AppShell />}>
                <Route index element={<Research />} />
                <Route path="/signals" element={<Dashboard />} />
                <Route path="/graph" element={<KnowledgeGraph />} />
                <Route path="*" element={<><h1>Page unavailable</h1><Link to="/">Open Research</Link></>} />
            </Route>
        </Routes>
    );
}
