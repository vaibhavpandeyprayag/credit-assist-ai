import { useCallback, useEffect, useState } from "react";
import { listApplications } from "../api";
import type { ApplicationList } from "../types";

export type ApplicationsLoad = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: ApplicationList };

/** Counts and the latest applications the signed-in user may see (an RM: their own). */
export function useApplications() {
  const [load, setLoad] = useState<ApplicationsLoad>({ state: "loading" });

  const refresh = useCallback((signal?: AbortSignal) => {
    setLoad((l) => (l.state === "ready" ? l : { state: "loading" })); // keep the list on screen while refreshing
    listApplications(signal)
      .then((data) => setLoad({ state: "ready", data }))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setLoad({ state: "error", message: err instanceof Error ? err.message : "Could not load the applications." });
      });
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    refresh(ctrl.signal);
    return () => ctrl.abort();
  }, [refresh]);

  return { load, data: load.state === "ready" ? load.data : null, refresh };
}
