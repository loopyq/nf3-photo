import type { NextConfig } from "next";

// В проде nginx сам направляет /api/ на Django (см. docs/DEPLOY_SKELETON.md), и до
// Next.js эти запросы не доходят. Rewrite ниже — только для локальной разработки
// (`npm run dev` без nginx перед ним), чтобы фронтенд тоже работал сам по себе.
const BACKEND_ORIGIN = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8010";

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${BACKEND_ORIGIN}/api/:path*` },
    ];
  },
};

export default nextConfig;
