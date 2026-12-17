import type { NextConfig } from "next"

import { getIndexableSiteOrigin } from "./lib/seo/site-origin"

const noIndex = [{ key: "X-Robots-Tag", value: "noindex, nofollow" }]
const privatePaths = [
  "/dashboard/:path*",
  "/login",
  "/signup",
  "/forgot-password",
  "/set-password",
  "/verify/:path*",
]

const nextConfig: NextConfig = {
  ...(process.env.NODE_ENV === "development" &&
  process.env.VMIS_E2E_NEXT === "1"
    ? { distDir: ".next/e2e" }
    : {}),
  allowedDevOrigins: ["127.0.0.1"],
  outputFileTracingIncludes: {
    "/events/*/share-image": [
      "./public/images/backgrounds/event-banners/*.svg",
    ],
  },
  images: {
    // AVIF first: noticeably smaller than WebP for photos; WebP is the fallback.
    formats: ["image/avif", "image/webp"],
    deviceSizes: [480, 640, 750, 828, 1080, 1200, 1280, 1600, 1920, 2048, 3840],
  },
  async headers() {
    return [
      ...(getIndexableSiteOrigin()
        ? privatePaths.map((source) => ({ source, headers: noIndex }))
        : [{ source: "/:path*", headers: noIndex }]),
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
