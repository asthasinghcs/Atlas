import { useEffect, useState } from "react";

const API_BASE = import.meta.env.VITE_ATLAS_API_URL || "/api";

export function useAtlas(path) {
    const [result, setResult] = useState(null);

    useEffect(() => {
        if (!path) return;
        const controller = new AbortController();

        async function load() {
            try {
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
                    setResult({ path, error: "Atlas could not reach the API. Try again." });
                }
            }
        }
        load();
        return () => controller.abort();
    }, [path]);

    return result?.path === path ? result : { loading: Boolean(path) };
}
