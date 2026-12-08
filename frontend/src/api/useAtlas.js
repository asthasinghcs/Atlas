import { useEffect, useState } from "react";

const API_BASE = import.meta.env.VITE_ATLAS_API_URL || "/api";
const demo = import.meta.env.MODE === "demo";
let snapshot;

function demoData() {
    snapshot ??= fetch(`${import.meta.env.BASE_URL}atlas-demo.json`)
        .then((response) => {
            if (!response.ok) throw new Error("The demo snapshot could not be loaded.");
            return response.json();
        })
        .catch((error) => {
            snapshot = undefined;
            throw error;
        });
    return snapshot;
}

export async function submitEvidenceReview(id, review, token) {
    const response = await fetch(`${API_BASE}/research/evidence/${id}/reviews`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify(review),
        signal: AbortSignal.timeout(10_000),
    });
    if (response.status === 401) throw new Error("Check your workspace write token.");
    if (response.status === 403) throw new Error("Review writes are disabled in this workspace.");
    if (!response.ok) throw new Error("The review could not be saved.");
    return response.json();
}

export function useAtlas(path) {
    const [result, setResult] = useState(null);

    useEffect(() => {
        if (!path) return;
        const controller = new AbortController();

        async function load() {
            try {
                if (demo) {
                    const data = (await demoData())[path];
                    if (!controller.signal.aborted) {
                        setResult(data === undefined ? { path, error: "This record is unavailable in the demo." } : { path, data });
                    }
                    return;
                }
                const response = await fetch(API_BASE + path, {
                    signal: AbortSignal.any([controller.signal, AbortSignal.timeout(10_000)]),
                    headers: { Accept: "application/json" },
                });
                const result = response.ok
                    ? { path, data: await response.json() }
                    : { path, error: response.status === 404
                        ? "This record could not be found."
                        : "Atlas could not load this data. Check the API connection and try again." };
                if (!controller.signal.aborted) setResult(result);
            } catch {
                if (!controller.signal.aborted) {
                    setResult({ path, error: demo ? "The demo snapshot could not be loaded." : "Atlas could not reach the API. Try again." });
                }
            }
        }
        load();
        return () => controller.abort();
    }, [path]);

    return result?.path === path ? result : { loading: Boolean(path) };
}
