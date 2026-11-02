const videoIdPattern = /^[A-Za-z0-9_-]{11}$/

export function extractYouTubeVideoId(value: string): string | null {
  try {
    const url = new URL(value.trim())
    if (
      url.protocol !== "https:" ||
      url.username ||
      url.password ||
      (url.port && url.port !== "443")
    ) {
      return null
    }

    const parts = url.pathname.split("/").filter(Boolean)
    const host = url.hostname.toLowerCase().replace(/\.$/, "")
    let videoId: string | null = null
    if (host === "youtu.be" && parts.length === 1) {
      videoId = parts[0]
    } else if (
      ["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)
    ) {
      if (url.pathname === "/watch") {
        const values = url.searchParams.getAll("v")
        videoId = values.length === 1 ? values[0] : null
      } else if (
        parts.length === 2 &&
        ["embed", "shorts", "live"].includes(parts[0])
      ) {
        videoId = parts[1]
      }
    } else if (
      host === "www.youtube-nocookie.com" &&
      parts.length === 2 &&
      parts[0] === "embed"
    ) {
      videoId = parts[1]
    }
    return videoId && videoIdPattern.test(videoId) ? videoId : null
  } catch {
    return null
  }
}
