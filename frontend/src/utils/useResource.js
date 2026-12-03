import { useEffect, useState } from "react";

import { api } from "../services/api.js";

export function useResource(path, token, revision = 0) {
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api(path, { token, signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) setResult({ path, revision, data, error: "" });
    }).catch((failure) => {
      if (!controller.signal.aborted) setResult({ path, revision, data: null, error: failure.message });
    });
    return () => controller.abort();
  }, [path, token, revision]);
  return (path && result?.path === path && result.revision === revision) ? result : { data: null, error: "" };
}
