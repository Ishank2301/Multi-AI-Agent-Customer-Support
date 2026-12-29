const test = require("node:test");
const assert = require("node:assert/strict");
function config(base) {
  const key = require.resolve("./next.config.js");
  delete require.cache[key];
  if (base === undefined) delete process.env.NEXT_PUBLIC_API_URL;
  else process.env.NEXT_PUBLIC_API_URL = base;
  return require(key);
}

test("local API stays direct", async () => {
  const cfg = config();
  assert.equal(cfg.env.TECHMART_BROWSER_API, "http://localhost:8000/api");
  assert.deepEqual(await cfg.rewrites(), []);
});
test("origin and explicit API base share one fixed route", async () => {
  for (const suffix of ["", "/", "/api", "/api/"]) {
    const cfg = config("https://example.org" + suffix);
    assert.equal(cfg.env.TECHMART_BROWSER_API, "/api");
    assert.deepEqual(await cfg.rewrites(), [
      { source: "/api/:path*", destination: "https://example.org/api/:path*" }
    ]);
  }
});
test("relative paths do not loop", async () => {
  const cfg = config("/api/");
  assert.equal(cfg.env.TECHMART_BROWSER_API, "/api");
  assert.deepEqual(await cfg.rewrites(), []);
});
test("reject ambiguous upstream destinations", () => {
  for (const url of ["ftp://example.org", "https://example.org/?key=1", "//example.org"])
    assert.throws(() => config(url));
});
