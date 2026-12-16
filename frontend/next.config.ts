import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The frontend is client-driven and can be served from a static CDN.
  output: "export",
  trailingSlash: true,

  // Next.js 16 cache components and partial prefetching are not supported
  // by static export, so they are intentionally omitted.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
