import { Routes, Route } from "react-router-dom";

import AppShell from "../components/layout/AppShell/AppShell";

import Dashboard from "../pages/Dashboard/Dashboard";
import Entities from "../pages/Entities/Entities";
import KnowledgeGraph from "../pages/KnowledgeGraph/KnowledgeGraph";
import Timeline from "../pages/Timeline/Timeline";
import Reports from "../pages/Reports/Reports";
import Search from "../pages/Search/Search";

function AppRoutes() {

    return (

        <Routes>

            <Route element={<AppShell />}>

                <Route
                    path="/"
                    element={<Dashboard />}
                />

                <Route
                    path="/entities"
                    element={<Entities />}
                />

                <Route
                    path="/graph"
                    element={<KnowledgeGraph />}
                />

                <Route
                    path="/timeline"
                    element={<Timeline />}
                />

                <Route
                    path="/reports"
                    element={<Reports />}
                />

                <Route
                    path="/search"
                    element={<Search />}
                />

            </Route>

        </Routes>

    );

}

export default AppRoutes;