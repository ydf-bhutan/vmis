import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  ...(process.env.NODE_ENV === "development" &&
  process.env.VMIS_E2E_NEXT === "1"
    ? { distDir: ".next/e2e" }
    : {}),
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
}

export default nextConfig
