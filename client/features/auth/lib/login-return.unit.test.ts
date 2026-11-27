import { expect, it } from "vitest"
import {
  attendanceEventUrl,
  encodeAttendanceQrPayload,
} from "@/features/events/lib/attendance-qr"
import { loginReturnPath } from "./login-return"

const id = "6fbc75a5-55a6-4c8f-89a4-3d788c01ac08"
const path = `/dashboard/volunteer-events/${id}`

it("accepts the chosen volunteer event and preserves valid attendance links", () => {
  const payload = JSON.stringify({
    type: "VMIS_EVENT_ATTENDANCE",
    version: 1,
    event_id: id,
    action: "CHECK_IN",
  })
  const attendance = `${path}?attendance=${encodeAttendanceQrPayload(payload)}`
  expect(loginReturnPath(path)).toBe(path)
  expect(loginReturnPath(attendance)).toBe(
    attendanceEventUrl({
      eventId: id,
      payload,
      action: "CHECK_IN",
      sessionId: null,
    })
  )
})

it.each([
  `https://example.com${path}`,
  `//example.com${path}`,
  `${path}?next=https://example.com`,
  `${path}#external`,
  `${path}/../`,
  "/dashboard/events",
])("rejects unsupported return destinations (%s)", (candidate) => {
  expect(loginReturnPath(candidate)).toBeNull()
})
