import { strict as assert } from "node:assert";
import { test } from "node:test";
import { adoptSession, api, safeSource } from "../src/api.js";

test("citations accept web links and reject unsafe schemes and credentials", () => {
  assert.equal(safeSource("https://dlims.punjab.gov.pk/"), "https://dlims.punjab.gov.pk/");
  assert.equal(safeSource("javascript:placeholder"), null);
  assert.equal(safeSource("https://name@dlims.punjab.gov.pk/"), null);
});

test("mutation sends CSRF and keeps Urdu JSON text", async () => {
  const original = globalThis.fetch;
  const urdu = "لرنر پرمٹ کیسے حاصل کروں؟";
  try {
    adoptSession({ csrf: "test-csrf" });
    globalThis.fetch = async (path, init) => {
      assert.equal(path, "/api/chat");
      assert.equal(init.credentials, "same-origin");
      assert.equal(init.headers.get("x-griphens-csrf"), "test-csrf");
      assert.equal(JSON.parse(init.body).prompt, urdu);
      return new Response(JSON.stringify({ prompt: urdu }));
    };
    assert.equal((await api("/chat", { method: "POST", body: { prompt: urdu } })).prompt, urdu);
  } finally {
    globalThis.fetch = original;
  }
});
