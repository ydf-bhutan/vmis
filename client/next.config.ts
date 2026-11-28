import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1"],
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          {
            key: "Permissions-Policy",
            value: "camera=(self), microphone=(), geolocation=()",
          },
        ],
      },
    ]
  },
  async redirects() {
    return [
      { source: "/join", destination: "/register", permanent: false },
      {
        source: "/apply/cluster-coordinator",
        destination: "/register/cluster-coordinator",
        permanent: true,
      },
      {
        source: "/apply/dzongkhag-coordinator",
        destination: "/register/dzongkhag-coordinator",
        permanent: true,
      },
    ]
  },
}

export default nextConfig
