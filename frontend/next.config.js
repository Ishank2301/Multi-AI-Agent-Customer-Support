
const path = require("path");

const nextConfig = {
  reactStrictMode: true,

  turbopack: {
    root: path.join(__dirname),
  },

  // Bound static-generation workers on small CI and local build hosts.
  experimental: { cpus: 1 },

  env: {
    NEXT_PUBLIC_API_URL:
      process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api",
  },
};

module.exports = nextConfig;
