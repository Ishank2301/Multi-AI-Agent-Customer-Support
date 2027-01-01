
const path = require("path");

// Accept an origin or an explicit API base. The proxy has one build-time
// destination and never reads the upstream hostname from a browser request.
function apiSettings(value) {
  const raw = value?.trim() || "http://localhost:8000/api";
  if (raw.startsWith("/") && !raw.startsWith("//")) {
    return { browser: raw.replace(/\/+$/, "") || "/api" };
  }
  const url = new URL(raw);
  if (!["https:", "http:"].includes(url.protocol) ||
      url.username || url.password || url.search || url.hash) {
    throw new Error("NEXT_PUBLIC_API_URL must be an HTTP(S) base without credentials, query or fragment.");
  }
  const segment = url.pathname.replace(/\/+$/, "") || "/api";
  const destination = url.origin + segment;
  return url.protocol === "https:" || url.origin === "http://api:8000" || url.origin === "http://127.0.0.1:8000"
    ? { browser: "/api", destination }
    : { browser: destination };
}

// On this repository's production deploys, keep clients off localhost if
// a linked Vercel project has no explicit API base. Forks and previews never
// inherit a production database connection from this default.
const productionOwner =
  process.env.VERCEL_ENV === "production" &&
  process.env.VERCEL_GIT_REPO_OWNER?.toLowerCase() === "ishank2301" &&
  process.env.VERCEL_GIT_REPO_SLUG?.toLowerCase() === "multi-ai-agent-customer-support";
const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
const api = apiSettings(
  configured || (productionOwner ? "https://multi-ai-agent-customer-support.onrender.com/api" : undefined)
);

const nextConfig = {
  reactStrictMode: true,

  turbopack: {
    // npm workspaces hoist Next to the repository root. A standalone
    // frontend install resolves to this directory instead.
    root: path.resolve(path.dirname(require.resolve("next/package.json")), "../.."),
  },

  // Bound static-generation workers on small CI and local build hosts.
  experimental: { cpus: 1 },

  env: {
    TECHMART_BROWSER_API: api.browser,
  },
  async rewrites() {
    if (!api.destination) return [];
    return [{ source: "/api/:path*", destination: api.destination + "/:path*" }];
  },
};

module.exports = nextConfig;
