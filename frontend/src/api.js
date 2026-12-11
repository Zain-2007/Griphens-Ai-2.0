let csrf = "";

export function adoptSession(session) {
  csrf = session.csrf;
  return session;
}

export async function api(path, { method = "GET", body, headers = {} } = {}) {
  const init = { method, credentials: "same-origin", headers: new Headers(headers) };
  if (method !== "GET") init.headers.set("X-Griphens-CSRF", csrf);
  if (body instanceof Blob) {
    init.body = body;
    init.headers.set("Content-Type", "text/csv");
  } else if (body !== undefined) {
    init.headers.set("Content-Type", "application/json");
    init.body = JSON.stringify(body);
  }
  const response = await fetch(`/api${path}`, init);
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    const error = new Error(data?.detail || "The request could not complete.");
    error.status = response.status;
    throw error;
  }
  return data;
}

export function safeSource(url) {
  try {
    const parsed = new URL(url);
    return ["https:", "http:"].includes(parsed.protocol) && !parsed.username && !parsed.password ? parsed.href : null;
  } catch {
    return null;
  }
}
