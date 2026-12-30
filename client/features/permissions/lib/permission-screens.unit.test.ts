import { readdirSync, readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"
import {
  catalogItems,
  navigationGroups,
  navigationItemVisible,
  personalItems,
  primaryItems,
} from "@/features/dashboard/lib/navigation"
import { hasPermissions } from "./authorization"
import { dashboardRouteAccess } from "./route-access"

// Written by the server from its permission list; a server test keeps it current.
const permissions = JSON.parse(
  readFileSync(
    join(process.cwd(), "tests/fixtures/permission-operations.json"),
    "utf8"
  )
) as Record<string, string[]>
const root = join(process.cwd(), "app", "dashboard")

function pages(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory()
      ? pages(join(directory, entry.name))
      : entry.name === "page.tsx"
        ? [
            "/dashboard" +
              directory
                .slice(root.length)
                .replaceAll("\\", "/")
                .replace(/\[[^\]]+\]/g, "record-id"),
          ]
        : []
  )
}

const paths = pages(root)
const items = [
  ...navigationGroups.flatMap((group) => group.items),
  ...catalogItems,
  ...primaryItems,
  ...personalItems,
]

function opens(path: string, granted: ReadonlySet<string>) {
  const access = dashboardRouteAccess(path)
  if (!access) return false
  if (access.self) return true
  return (
    (!access.all || hasPermissions(granted, access.all)) &&
    (!access.any || hasPermissions(granted, access.any, "any"))
  )
}

const none: ReadonlySet<string> = new Set()
const forEveryone = new Set(paths.filter((path) => opens(path, none)))

describe("screens opened by each permission", () => {
  it("asks only for permissions the server knows", () => {
    const known = new Set(Object.values(permissions).flat())
    const asked = new Set([
      ...paths.flatMap((path) => {
        const access = dashboardRouteAccess(path)
        return [...(access?.all ?? []), ...(access?.any ?? [])]
      }),
      ...items.flatMap((item) => item.permissions ?? []),
    ])
    // The report menu also accepts its permission's own name, reports.view.
    known.add("reports.view")
    expect([...asked].filter((code) => !known.has(code))).toEqual([])
  })

  it.each(Object.keys(permissions))(
    "never shows a menu item whose page %s cannot open",
    (code) => {
      const granted = new Set(permissions[code])
      expect(
        items
          .filter((item) => navigationItemVisible(item, granted, true))
          .map((item) => item.href)
          .filter((href) => !opens(href, granted))
      ).toEqual([])
    }
  )

  it("lists the permissions that open no page of their own", () => {
    const withoutPage = Object.keys(permissions).filter((code) => {
      const granted = new Set(permissions[code])
      return !paths.some(
        (path) => !forEveryone.has(path) && opens(path, granted)
      )
    })
    expect(withoutPage.sort()).toEqual(
      [
        // Used on pages every signed-in person can open.
        "announcements.view",
        "assistant.actions.use",
        "assistant.coordination.use",
        "assistant.guidance.use",
        "assistant.personal.use",
        "assistant.reporting.use",
        "files.own",
        "resources.delete",
        "resources.view",
        // Only shows file details on review pages.
        "files.admin",
        // Useless without another permission. Remove each one once it is fixed.
        "access.assign",
        "access.manage",
        "accounts.delete",
        "accounts.manage",
        "accounts.status",
        "audit_logs.export",
        "certificates.issue_events",
        "certificates.manage",
        "coordinators.assignments_edit",
        "events.administer",
        "events.attendance",
        "events.coordinators",
        "events.lifecycle",
        "events.release",
        "events.review",
        "organizations.members_admin",
      ].sort()
    )
  })
})
