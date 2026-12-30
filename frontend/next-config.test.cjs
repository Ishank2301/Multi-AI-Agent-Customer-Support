const test = require("node:test");
const assert = require("node:assert/strict");
function config(base, environment = "development", owner = "Ishank2301") {
  process.env.VERCEL_ENV = environment;
  process.env.VERCEL_GIT_REPO_OWNER = owner;
  process.env.VERCEL_GIT_REPO_SLUG = "Multi-AI-Agent-Customer-Support";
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

test("only owner production builds use the deployed default", async () => {
  const production = config(undefined, "production");
  assert.deepEqual(await production.rewrites(), [{
    source: "/api/:path*",
    destination: "https://multi-ai-agent-customer-support.onrender.com/api/:path*"
  }]);
  for (const cfg of [config(undefined, "preview"), config(undefined, "production", "fork")]) {
    assert.deepEqual(await cfg.rewrites(), []);
  }
});
test("an explicit HTTPS base takes precedence in production", async () => {
  const cfg = config("https://example.org/api", "production");
  assert.equal((await cfg.rewrites())[0].destination, "https://example.org/api/:path*");
});
