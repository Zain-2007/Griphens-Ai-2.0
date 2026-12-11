const upstream = new URL("https://prankster-encounter-docile.ngrok-free.dev");
const routePattern = /^[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_-]+)*$/;
const maxBytes = 2 * 1024 * 1024;

function apiRoute(request) {
  const url = new URL(request.url, "https://localhost");
  const original = url.pathname.slice("/api/".length);
  return url.pathname.startsWith("/api/") && original !== "backend"
    ? original
    : url.searchParams.get("route") ?? request.query?.route ?? "";
}

function error(response, status, detail) {
  response.setHeader("Cache-Control", "no-store");
  return response.status(status).json({ detail });
}

export default async function handler(request, response) {
  const method = request.method;
  if (!["GET", "POST", "PATCH", "DELETE"].includes(method)) {
    return error(response, 405, "Method not allowed.");
  }

  const route = apiRoute(request);
  if (typeof route !== "string" || !routePattern.test(route)) {
    return error(response, 404, "API route not found.");
  }

  const writes = method !== "GET";
  const host = request.headers.host;
  if (writes && (typeof host !== "string" || !/^[a-z0-9-]+\.vercel\.app$/i.test(host)
      || request.headers.origin !== "https://" + host)) {
    return error(response, 403, "Request origin was rejected.");
  }

  if (Number(request.headers["content-length"]) > maxBytes) {
    return error(response, 413, "Request is too large.");
  }

  const headers = new Headers({ "ngrok-skip-browser-warning": "1" });
  for (const key of ["content-type", "x-griphens-csrf", "x-dataset-version"]) {
    if (typeof request.headers[key] === "string") headers.set(key, request.headers[key]);
  }
  const sessionCookie = request.headers.cookie?.split(";").map((value) => value.trim())
    .find((value) => value.startsWith("griphens_session="));
  if (sessionCookie) headers.set("cookie", sessionCookie);
  // Translate a verified same-origin browser request. FastAPI still validates the session and CSRF token.
  if (writes) headers.set("origin", upstream.origin);

  try {
    const chunks = [];
    let size = 0;
    if (writes) {
      for await (const chunk of request) {
        size += chunk.length;
        if (size > maxBytes) return error(response, 413, "Request is too large.");
        chunks.push(chunk);
      }
    }
    const result = await fetch(new URL("/api/" + route, upstream), {
      method, headers, body: size ? Buffer.concat(chunks) : undefined,
      redirect: "manual", signal: AbortSignal.timeout(55_000),
    });
    if (result.status >= 300 && result.status < 400) {
      return error(response, 502, "The local API redirected unexpectedly.");
    }
    response.setHeader("Cache-Control", "no-store");
    for (const key of ["content-type", "retry-after", "allow"]) {
      const value = result.headers.get(key);
      if (value) response.setHeader(key, value);
    }
    const cookies = result.headers.getSetCookie();
    if (cookies.length) response.setHeader("Set-Cookie", cookies);
    response.status(result.status);
    if (result.status === 204) return response.end();
    return response.end(Buffer.from(await result.arrayBuffer()));
  } catch {
    return error(response, 502, "The local API is temporarily unavailable.");
  }
}
