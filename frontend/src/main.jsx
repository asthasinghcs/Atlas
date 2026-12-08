import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, HashRouter } from "react-router-dom";

import App from "./App";

import "@fontsource-variable/inter/wght.css";
import "./styles/global.css";

const routing = { Router: import.meta.env.MODE === "demo" ? HashRouter : BrowserRouter };

ReactDOM.createRoot(document.getElementById("root")).render(
    <React.StrictMode>
        <routing.Router>
            <App />
        </routing.Router>
    </React.StrictMode>
);
