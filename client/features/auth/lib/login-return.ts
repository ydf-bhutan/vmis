import { attendanceReturnPath } from "@/features/events/lib/attendance-qr"

const volunteerEventPath =
  /^\/dashboard\/volunteer-events\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

export function loginReturnPath(path: string | null) {
  if (path && path === path.trim() && volunteerEventPath.test(path)) return path
  return attendanceReturnPath(path)
}

export function postLoginPath() {
  return (
    loginReturnPath(new URLSearchParams(window.location.search).get("next")) ??
    "/dashboard"
  )
}
