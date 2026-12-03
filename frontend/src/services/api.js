const API_BASE = (import.meta.env.VITE_API_URL?.trim() || "/api").replace(/\/+$/, "");

export async function api(path, { token, method = "GET", body, signal } = {}) {
  const timeout = AbortSignal.timeout(35_000);
  let response;
  let data;
  try {
    response = await fetch(API_BASE + path, {
      method,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      cache: "no-store",
      headers: {
        ...(token ? { Authorization: "Bearer " + token } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (response.status === 204) return null;
    if (response.headers.get("content-type")?.includes("application/json")) data = await response.json();
  } catch (failure) {
    if (signal?.aborted) throw failure;
    if (timeout.aborted) throw new Error("The request timed out. Check the current record before retrying a save.");
    throw new Error("The API could not be reached or returned an unreadable response.");
  }
  if (!response.ok) {
    const detail = data?.detail;
    const retry = response.headers.get("Retry-After");
    let message = typeof detail === "string" ? detail : Array.isArray(detail)
      ? detail.map((item) => item.msg).join(" ") : "The request failed. Try again.";
    if (response.status === 429 && retry && /^\d+$/.test(retry)) message += ` Try again in ${retry} seconds.`;
    if (response.status >= 500 && response.headers.has("X-Request-ID")) {
      message += " Request " + response.headers.get("X-Request-ID") + ".";
    }
    if (token && response.status === 401 && path !== "/auth/logout") {
      window.dispatchEvent(new CustomEvent("flame:expired", { detail: token }));
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  if (data === undefined) throw new Error("The API returned an unexpected response. Check the frontend API URL.");
  return data;
}
