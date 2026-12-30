import test from "node:test";
import assert from "node:assert/strict";
import { loadCatalogue } from "./app/catalogRetry.mjs";

const path = "web/browse?city=Bengaluru";
const failure = (status) => Object.assign(Error("Gateway error"), { status });
for (const code of [0, 502, 503, 504, 401, 422, 429]) {
  test("catalogue response " + code, async (t) => {
    const signal = new AbortController().signal;
    let calls = 0;
    const request = async (url, method, body, passed) => {
      assert.equal(url, path);
      assert.equal(method, "GET");
      assert.equal(passed, signal);
      if (++calls === 1) throw failure(code);
      return { restaurants: [] };
    };
    t.mock.method(globalThis, "setTimeout", (fn) => queueMicrotask(fn));
    const pending = loadCatalogue(path, request, signal, () => {});
    if ([0, 502, 503, 504].includes(code)) {
      assert.deepEqual(await pending, { restaurants: [] });
      assert.equal(calls, 2);
    } else {
      await assert.rejects(pending, { status: code });
      assert.equal(calls, 1);
    }
  });
}
test("bounded outage and no mutation replay", async (t) => {
  const delays = [];
  t.mock.method(globalThis, "setTimeout", (fn, ms) => {
    delays.push(ms);
    queueMicrotask(fn);
  });
  let calls = 0;
  const run = (url) => loadCatalogue(url, async () => {
    calls++;
    throw failure(502);
  }, new AbortController().signal, () => {});
  await assert.rejects(run(path), { status: 502 });
  await assert.rejects(run("orders/place"), /Expected a catalogue/);
  assert.deepEqual(delays, [2000, 5000, 10000, 15000]);
  assert.equal(calls, 5);
});
test("a changed search cancels a pending retry", async () => {
  const c = new AbortController();
  const pending = loadCatalogue(path, async () => {
    throw failure(502);
  }, c.signal, () => queueMicrotask(() => c.abort()));
  await assert.rejects(pending, { name: "AbortError" });
});
