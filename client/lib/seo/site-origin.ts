export function getIndexableSiteOrigin(): string | undefined {
  if (
    process.env.NODE_ENV !== "production" ||
    (process.env.VERCEL_ENV && process.env.VERCEL_ENV !== "production") ||
    (process.env.VERCEL_TARGET_ENV &&
      process.env.VERCEL_TARGET_ENV !== "production")
  ) {
    return undefined
  }

  const configured = process.env.NEXT_PUBLIC_SITE_URL?.trim()
  if (!configured) return undefined

  try {
    const url = new URL(configured)
    if (
      url.protocol === "https:" &&
      url.pathname === "/" &&
      !url.username &&
      !url.password &&
      !url.search &&
      !url.hash &&
      url.hostname !== "localhost"
    ) {
      return url.origin
    }
  } catch {
    return undefined
  }
}
