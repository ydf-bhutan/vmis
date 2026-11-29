import { describe, expect, it } from "vitest"
import {
  attendanceEventUrl,
  attendanceReturnPath,
  decodeAttendanceQrToken,
  encodeAttendanceQrPayload,
  parseAttendanceQr,
} from "./attendance-qr"

const eventId = "11111111-1111-4111-8111-111111111111"
const otherId = "22222222-2222-4222-8222-222222222222"
const sessionId = "33333333-3333-4333-8333-333333333333"
const payload = JSON.stringify({
  type: "VMIS_EVENT_ATTENDANCE",
  version: 1,
  event_id: eventId,
  action: "CHECK_IN",
  session_id: sessionId,
})

describe("attendance QR intent", () => {
  it("decodes a valid token and produces a canonical event URL", () => {
    const intent = decodeAttendanceQrToken(encodeAttendanceQrPayload(payload))
    expect(intent).toMatchObject({ eventId, action: "CHECK_IN", sessionId })
    expect(intent).not.toBeNull()
    const url = attendanceEventUrl(intent!)
    expect(parseAttendanceQr(`https://client.vmis.test${url}`)).toEqual(intent)
    expect(attendanceReturnPath(url)).toBe(url)
  })

  it("rejects malformed or unsupported payloads", () => {
    expect(decodeAttendanceQrToken("not-base64")).toBeNull()
    for (const changes of [
      { type: "OTHER" },
      { version: 2 },
      { event_id: "not-a-uuid" },
      { action: "DELETE" },
      { session_id: "not-a-uuid" },
    ]) {
      expect(
        decodeAttendanceQrToken(
          encodeAttendanceQrPayload(
            JSON.stringify({ ...JSON.parse(payload), ...changes })
          )
        )
      ).toBeNull()
    }
  })

  it("rejects mismatched event URLs and unsafe return paths", () => {
    const token = encodeAttendanceQrPayload(payload)
    expect(
      parseAttendanceQr(
        `https://client.vmis.test/dashboard/volunteer-events/${otherId}?attendance=${token}`
      )
    ).toBeNull()
    expect(
      attendanceReturnPath(
        `/dashboard/volunteer-events/${otherId}?attendance=${token}`
      )
    ).toBeNull()
    expect(
      attendanceReturnPath(
        "https://outside.test/dashboard/volunteer-events/" + eventId
      )
    ).toBeNull()
    expect(
      attendanceReturnPath(
        "/dashboard/volunteer-events/" +
          eventId +
          "?attendance=" +
          "a".repeat(2048)
      )
    ).toBeNull()
  })
})
