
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
  return url.protocol === "https:"
    ? { browser: "/api", destination }
    : { browser: destination };
}

const api = apiSettings(process.env.NEXT_PUBLIC_API_URL);

const nextConfig = {
  reactStrictMode: true,

  turbopack: {
    root: path.join(__dirname),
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
