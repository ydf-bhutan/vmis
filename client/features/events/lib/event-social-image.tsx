import { readFile } from "node:fs/promises"
import { join } from "node:path"
import { ImageResponse } from "next/og"

import {
  eventBannerUrl,
  type PublicEventDetail,
} from "@/features/events/api/public-events-api"
import { bannerThemeSrc, resolveBannerTheme } from "./default-banners"
import {
  eventSocialDetails,
  eventSocialImageSize,
} from "./event-social-metadata"

const maxBannerBytes = 5 * 1024 * 1024
const imageCacheControl = { "Cache-Control": "no-store" }

async function readUploadedBanner(event: PublicEventDetail) {
  // The anonymous API signs the exact attached image after checking visibility.
  // Only use that API's URL and avoid following object storage redirects.
  const url = eventBannerUrl(event.banner_url)
  if (!url) return undefined

  try {
    const response = await fetch(url, {
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(2_500),
    })
    if (!response.ok || !response.body) return undefined
    if (Number(response.headers.get("content-length")) > maxBannerBytes) {
      await response.body.cancel()
      return undefined
    }

    const reader = response.body.getReader()
    const chunks: Uint8Array[] = []
    let bytes = 0
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      bytes += value.byteLength
      if (bytes > maxBannerBytes) {
        await reader.cancel()
        return undefined
      }
      chunks.push(value)
    }

    const content = Buffer.concat(chunks, bytes)
    const png = content
      .subarray(0, 8)
      .equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))
    const jpeg = content[0] === 255 && content[1] === 216 && content[2] === 255
    if (!png && !jpeg) return undefined
    return `data:image/${png ? "png" : "jpeg"};base64,${content.toString("base64")}`
  } catch {
    return undefined
  }
}

function renderCard(
  event: PublicEventDetail,
  banner: string,
  position = "center"
) {
  return new ImageResponse(
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        backgroundColor: "#fffaf4",
        color: "#28201a",
      }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- ImageResponse needs a raw image element. */}
      <img
        src={banner}
        alt=""
        width={1200}
        height={352}
        style={{ objectFit: "cover", objectPosition: position }}
      />
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          flex: 1,
          justifyContent: "center",
          padding: "24px 54px",
          gap: 10,
        }}
      >
        <div style={{ color: "#963609", fontSize: 25, fontWeight: 700 }}>
          Y-VIA Volunteer Events
        </div>
        <div
          style={{
            fontSize: 49,
            fontWeight: 700,
            lineHeight: 1.12,
            lineClamp: 2,
            overflow: "hidden",
            wordBreak: "break-word",
          }}
        >
          {event.title}
        </div>
        <div
          style={{
            fontSize: 27,
            color: "#605149",
            lineClamp: 1,
            overflow: "hidden",
          }}
        >
          {eventSocialDetails(event)}
        </div>
      </div>
    </div>,
    { ...eventSocialImageSize, headers: imageCacheControl }
  )
}

export async function renderEventSocialImage(event: PublicEventDetail) {
  const uploaded = await readUploadedBanner(event)
  if (uploaded) {
    try {
      const image = renderCard(event, uploaded)
      const bytes = await image.arrayBuffer()
      return new Response(bytes, { headers: image.headers })
    } catch {
      // Fall back to the saved theme if the uploaded image cannot be rendered.
    }
  }

  const theme = resolveBannerTheme(event.banner_theme, event.title)
  const file = await readFile(
    join(process.cwd(), "public", bannerThemeSrc(theme.name))
  )
  const source = `data:image/svg+xml;base64,${file.toString("base64")}`
  return renderCard(event, source, theme.scene ? "center bottom" : "center")
}
