// The FastAPI backend. The frontend talks to it through same-origin
// rewrites (/api/* and /auth/* -> backend), so the browser sees one
// origin and the session cookie is sent with every request — no
// cross-site cookie problems, no CORS needed for the normal flow.
//
// API_BASE_URL is read at server start (not baked in at build time for
// the rewrites — Next.js loads this config when the server starts):
//   Dev:        API_BASE_URL=http://localhost:8000   (the default below)
//   Production: API_BASE_URL=https://<your-backend-domain>
//               e.g. https://json-extractor-api.onrender.com
//               Set it in the hosting dashboard / docker-compose env.
//               The browser still only talks to the frontend domain;
//               the frontend server proxies the request to the backend.
// Do NOT put a real backend URL here — it must come from the environment.
const API_BASE_URL =
  process.env.API_BASE_URL ||
  process.env.BACKEND_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Standalone output: `next build` produces a self-contained server
  // (.next/standalone) used by frontend-next/Dockerfile. `next start`
  // still works for the Vercel / local path.
  output: "standalone",
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API_BASE_URL}/api/:path*` },
      { source: "/auth/:path*", destination: `${API_BASE_URL}/auth/:path*` },
    ];
  },
};

export default nextConfig;
