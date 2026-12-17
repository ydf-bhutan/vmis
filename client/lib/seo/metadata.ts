import type { Metadata } from "next"

import { getIndexableSiteOrigin } from "./site-origin"

export const siteName = "Young Volunteers In Action"
export const homeTitle = "Volunteer in Bhutan with Y-VIA | VMIS"
export const homeDescription =
  "Find volunteer opportunities across Bhutan with Young Volunteers In Action (Y-VIA), track verified service hours, and build your volunteer portfolio in VMIS."

const siteOrigin = getIndexableSiteOrigin()
const shareImage = {
  url: "/images/brand/yvia-social.jpg",
  width: 1200,
  height: 630,
  alt: "Young Volunteers In Action volunteers gathered in Bhutan",
}

export function publicMetadata(
  path: string,
  title: string,
  description: string,
  image = shareImage
): Metadata {
  return {
    title,
    description,
    alternates: siteOrigin ? { canonical: path } : undefined,
    openGraph: {
      type: "website",
      siteName,
      locale: "en_BT",
      title,
      description,
      ...(siteOrigin ? { url: path, images: [image] } : {}),
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: siteOrigin ? [image] : undefined,
    },
  }
}

export function detailDescription(value: string | null, fallback: string) {
  const text = value?.replace(/\s+/g, " ").trim()
  if (!text) return fallback
  if (text.length <= 160) return text

  const excerpt = text.slice(0, 159)
  const lastSpace = excerpt.lastIndexOf(" ")
  return `${lastSpace > 0 ? excerpt.slice(0, lastSpace) : excerpt}…`
}
