import type { EventInput } from "@/features/events/api/events-api"

export type MeetingLinkDetails = {
  url: string
  platform: NonNullable<EventInput["meeting_platform"]>
  platformName: string | null
  domain: string
}

export function getMeetingLinkDetails(text: string): MeetingLinkDetails | null {
  const normalizedText = text
    .replace(/\\/g, "")
    .replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "")
  const links = [...normalizedText.matchAll(/https:\/\/[^\s<>"']+/gi)]
    .map((match) => match[0].replace(/[.,;)]+$/, ""))
    .filter((link) => {
      try {
        const parsed = new URL(link)
        return parsed.protocol === "https:" && Boolean(parsed.hostname)
      } catch {
        return false
      }
    })

  const url = links[0]
  if (!url) return null
  const domain = new URL(url).hostname
  if (domain === "meet.google.com")
    return { url, domain, platform: "GOOGLE_MEET", platformName: null }
  if (domain === "zoom.us" || domain.endsWith(".zoom.us"))
    return { url, domain, platform: "ZOOM", platformName: null }
  if (domain === "teams.microsoft.com" || domain === "teams.live.com")
    return {
      url,
      domain,
      platform: "OTHER",
      platformName: "Microsoft Teams",
    }
  if (domain === "webex.com" || domain.endsWith(".webex.com"))
    return { url, domain, platform: "OTHER", platformName: "Webex" }
  if (domain === "meet.jit.si")
    return { url, domain, platform: "OTHER", platformName: "Jitsi Meet" }
  if (domain === "whereby.com" || domain.endsWith(".whereby.com"))
    return { url, domain, platform: "OTHER", platformName: "Whereby" }
  return {
    url,
    domain,
    platform: "OTHER",
    platformName: domain.replace(/^www\./, ""),
  }
}
