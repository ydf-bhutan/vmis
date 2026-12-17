import type { MetadataRoute } from "next"

import { getIndexableSiteOrigin } from "@/lib/seo/site-origin"

const publicPages = [
  "/",
  "/about-us",
  "/events",
  "/resources",
  "/coordinators",
  "/privacy",
  "/terms",
]

export default function sitemap(): MetadataRoute.Sitemap {
  const origin = getIndexableSiteOrigin()
  return origin ? publicPages.map((path) => ({ url: `${origin}${path}` })) : []
}
