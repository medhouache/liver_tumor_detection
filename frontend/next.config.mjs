/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Slice PNGs come from FastAPI; bypass Next's image optimizer for dynamic content.
  images: {
    unoptimized: true,
  },
  async rewrites() {
    const api = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    // Forward /api/* through Next to the FastAPI backend in dev. Avoids CORS for slice PNGs.
    return [
      { source: "/api/:path*", destination: `${api}/api/:path*` },
    ];
  },
};

export default nextConfig;
