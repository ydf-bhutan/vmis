import type { MetadataRoute } from "next"

import { getIndexableSiteOrigin } from "@/lib/seo/site-origin"

export default function robots(): MetadataRoute.Robots {
  const origin = getIndexableSiteOrigin()

  return {
    rules: { userAgent: "*", allow: "/" },
    sitemap: origin ? `${origin}/sitemap.xml` : undefined,
  }
}
