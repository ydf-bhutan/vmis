export type AttendanceQrIntent = {
  eventId: string
  action: "CHECK_IN" | "CHECK_OUT"
  sessionId: string | null
  payload: string
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

export function encodeAttendanceQrPayload(payload: string) {
  const bytes = new TextEncoder().encode(payload)
  let binary = ""
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "")
}

export function decodeAttendanceQrToken(
  token: string
): AttendanceQrIntent | null {
  try {
    const normalized = token.replaceAll("-", "+").replaceAll("_", "/")
    const binary = atob(
      normalized + "=".repeat((4 - (normalized.length % 4)) % 4)
    )
    const bytes = Uint8Array.from(binary, (character) =>
      character.charCodeAt(0)
    )
    const parsed: unknown = JSON.parse(new TextDecoder().decode(bytes))
    if (!parsed || typeof parsed !== "object") return null
    const value = parsed as Record<string, unknown>
    if (
      value.type !== "VMIS_EVENT_ATTENDANCE" ||
      value.version !== 1 ||
      typeof value.event_id !== "string" ||
      !UUID_PATTERN.test(value.event_id) ||
      (value.action !== "CHECK_IN" && value.action !== "CHECK_OUT") ||
      (value.session_id !== undefined &&
        (typeof value.session_id !== "string" ||
          !UUID_PATTERN.test(value.session_id)))
    ) {
      return null
    }
    const normalizedPayload = {
      type: "VMIS_EVENT_ATTENDANCE",
      version: 1,
      event_id: value.event_id,
      action: value.action,
      ...(typeof value.session_id === "string"
        ? { session_id: value.session_id }
        : {}),
    }
    return {
      eventId: value.event_id,
      action: value.action,
      sessionId: typeof value.session_id === "string" ? value.session_id : null,
      payload: JSON.stringify(normalizedPayload),
    }
  } catch {
    return null
  }
}

export function parseAttendanceQr(value: string): AttendanceQrIntent | null {
  const source = value.trim()
  if (!source) return null
  try {
    const url = new URL(source)
    const eventPath = url.pathname.match(
      /^\/dashboard\/volunteer-events\/([0-9a-f-]{36})\/?$/i
    )
    const token = url.searchParams.get("attendance")
    const intent = token ? decodeAttendanceQrToken(token) : null
    if (
      !eventPath ||
      !intent ||
      eventPath[1].toLowerCase() !== intent.eventId.toLowerCase()
    ) {
      return null
    }
    return intent
  } catch {
    return decodeAttendanceQrToken(encodeAttendanceQrPayload(source))
  }
}

export function attendanceEventUrl(intent: AttendanceQrIntent) {
  const search = new URLSearchParams({
    attendance: encodeAttendanceQrPayload(intent.payload),
  })
  return `/dashboard/volunteer-events/${encodeURIComponent(intent.eventId)}?${search}`
}

export function attendanceReturnPath(path: string | null): string | null {
  if (!path?.startsWith("/dashboard/volunteer-events/") || path.length > 2048)
    return null
  const intent = parseAttendanceQr(new URL(path, "https://vmis.invalid").href)
  return intent ? attendanceEventUrl(intent) : null
}
