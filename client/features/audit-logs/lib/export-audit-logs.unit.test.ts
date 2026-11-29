import { describe, expect, it } from "vitest"
import type { AuditLog } from "../types/audit-log"
import { auditLogsToCsv } from "./export-audit-logs"

const log: AuditLog = {
  id: "log-1",
  timestamp: "2026-11-29T10:00:00Z",
  action: "UPDATE",
  module: "Users",
  status: "SUCCESS",
  actor: {
    name: "Tester",
    email: "tester@example.com",
    role: "ADMIN",
    school: "",
  },
  target: { id: "user-1", name: "Volunteer", type: "USER" },
  description: "Updated profile",
}

describe("audit CSV export", () => {
  it("includes headers and an empty optional target email", () => {
    const rows = auditLogsToCsv([log]).split("\r\n")
    expect(rows).toHaveLength(2)
    expect(rows[0]).toContain('"Affected email"')
    expect(rows[1]).toContain('"Volunteer","","SUCCESS"')
  })

  it("escapes quotes and prevents formula execution in exported cells", () => {
    const row = auditLogsToCsv([
      {
        ...log,
        actor: { ...log.actor, name: '=HYPERLINK("https://example.com")' },
        description: 'Said "hello"',
      },
    ]).split("\r\n")[1]
    expect(row).toContain('"\t=HYPERLINK(""https://example.com"")"')
    expect(row).toContain('"Said ""hello"""')
  })
})
