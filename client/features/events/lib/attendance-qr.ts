export type AttendanceQrIntent = {
  eventId: string
  action: "CHECK_IN" | "CHECK_OUT"
  sessionId: string | null
  payload: string
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

function uuidBytes(value: string) {
  if (!UUID_PATTERN.test(value)) throw new Error("Invalid attendance UUID")
  return Uint8Array.from(value.replaceAll("-", "").match(/../g)!, (pair) =>
    Number.parseInt(pair, 16)
  )
}

function uuidFromBytes(bytes: Uint8Array) {
  const hex = Array.from(bytes, (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("")
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

function encodeCompactAttendanceToken(intent: AttendanceQrIntent) {
  const bytes = new Uint8Array(intent.sessionId ? 33 : 17)
  bytes[0] =
    2 | (intent.action === "CHECK_OUT" ? 1 : 0) | (intent.sessionId ? 4 : 0)
  bytes.set(uuidBytes(intent.eventId), 1)
  if (intent.sessionId) bytes.set(uuidBytes(intent.sessionId), 17)
  let binary = ""
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "")
}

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
    if (
      (bytes.length === 17 || bytes.length === 33) &&
      [2, 3, 6, 7].includes(bytes[0]) &&
      bytes.length === (bytes[0] & 4 ? 33 : 17)
    ) {
      const eventId = uuidFromBytes(bytes.slice(1, 17))
      const sessionId =
        bytes.length === 33 ? uuidFromBytes(bytes.slice(17)) : null
      if (
        !UUID_PATTERN.test(eventId) ||
        (sessionId && !UUID_PATTERN.test(sessionId))
      )
        return null
      const action = bytes[0] & 1 ? "CHECK_OUT" : "CHECK_IN"
      return {
        eventId,
        action,
        sessionId,
        payload: JSON.stringify({
          type: "VMIS_EVENT_ATTENDANCE",
          version: 1,
          event_id: eventId,
          action,
          ...(sessionId ? { session_id: sessionId } : {}),
        }),
      }
    }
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
    const token =
      url.searchParams.get("a") ?? url.searchParams.get("attendance")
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
    return (
      decodeAttendanceQrToken(source) ??
      decodeAttendanceQrToken(encodeAttendanceQrPayload(source))
    )
  }
}

export function attendanceEventUrl(intent: AttendanceQrIntent) {
  const search = new URLSearchParams({
    a: encodeCompactAttendanceToken(intent),
  })
  return `/dashboard/volunteer-events/${encodeURIComponent(intent.eventId)}?${search}`
}

export function attendanceReturnPath(path: string | null): string | null {
  if (!path?.startsWith("/dashboard/volunteer-events/") || path.length > 2048)
    return null
  const intent = parseAttendanceQr(new URL(path, "https://vmis.invalid").href)
  return intent ? attendanceEventUrl(intent) : null
}
