import type { NextConfig } from "next";
const config: NextConfig = {
  output: "standalone",
  distDir: process.env.MODELAXIS_TEST_BUILD ? ".next-e2e" : ".next",
  agentRules: false,
  experimental: { agentUpgrade: false },
  async rewrites() {
    return [
      {
        source: "/backend/:path*",
        destination: `${process.env.API_INTERNAL_URL || "http://127.0.0.1:8000"}/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "same-origin" },
        ],
      },
    ];
  },
};
export default config;
