import {
  catalogPermissions,
  vimoPermissions,
} from "@/features/dashboard/lib/navigation"

export type RouteAccess = {
  all?: readonly string[]
  any?: readonly string[]
  self?: true
}
const catalogRoutes: Record<string, string> = {
  skills: "skills",
  occupations: "occupations",
  "event-types": "event_types",
  sdgs: "sdgs",
  "gnh-pillars": "gnh_pillars",
  "focus-areas": "focus_areas",
  qualifications: "qualifications",
  "resource-categories": "resource_categories",
  "badge-rules": "badge_rules",
}

// File-system page shapes are reviewed separately from dynamic record IDs.
// A new named page must be explicitly classified, even under an existing section.
export const dashboardPageShapes: Record<string, readonly string[]> = {
  ...Object.fromEntries(
    Object.keys(catalogRoutes).map((section) => [
      section,
      ["", "new", ":id/edit"],
    ])
  ),
  catalogs: [""],
  users: ["", "new", ":id"],
  "roles-permissions": ["", "new", ":id/edit"],
  "organization-types": ["", "new", ":id/edit"],
  locations: [""],
  organizations: ["", "new", ":id", ":id/edit"],
  coordinators: [
    "",
    "new",
    ":id",
    "public-profiles",
    "public-profiles/:id",
    "shortlists/new",
    "shortlists/:id",
    "shortlists/:id/edit",
  ],
  "public-coordinators": ["", ":id"],
  "my-public-coordinator-profile": [""],
  "organization-requests": ["", ":id"],
  "coordinator-applications": ["", ":id"],
  volunteers: [
    "",
    ":id",
    "shortlists/new",
    "shortlists/:id",
    "shortlists/:id/edit",
  ],
  "volunteer-shortlisting": ["", "new", ":id", ":id/edit"],
  "volunteer-consents": ["", ":id"],
  "volunteer-applications": ["", ":id"],
  "organization-memberships": ["", ":id"],
  "onboarding-settings": [""],
  "report-routing": [""],
  "assistant-settings": [""],
  "email-settings": [""],
  "audit-log-settings": [""],
  "portfolio-review-settings": [""],
  "event-settings": [""],
  feedback: ["", "respond", ":id"],
  reports: [
    "",
    "dzongkhags",
    "clusters",
    "events",
    "volunteers",
    "schools",
    "skills",
    "mine",
    "submissions",
    "consolidated",
    "system",
    "documents",
    "documents/new",
    "routing",
  ],
  "feedback-settings": [""],
  events: [
    "",
    "new",
    "reports",
    ":id",
    ":id/edit",
    ":id/participants",
    ":id/participants/:id",
  ],
  "event-calendar": [""],
  "volunteer-events": ["", ":id", ":id/feedback"],
  "my-participation": [""],
  "volunteer-progress": [""],
  announcements: ["", "new", ":id", ":id/edit"],
  resources: ["", "new", ":id", ":id/edit"],
  "knowledge-base": [
    "",
    "new",
    "try",
    "guides",
    "guides/:id",
    ":id",
    ":id/edit",
    ":id/text",
  ],
  testimonials: ["", "new", ":id", "mine", "mine/:id"],
  "audit-logs": ["", ":id"],
  "certificate-templates": [""],
  certificates: [""],
  "certificate-requests": ["", ":id"],
  notifications: [""],
  assistant: [""],
  profile: [
    "",
    "complete",
    "organization",
    "edit",
    "bio",
    "programme",
    "identity",
    "photo",
    "participation",
  ],
  portfolio: ["", "edit", "participation"],
  settings: ["", "edit", "security", "avatar", "volunteer", "appearance"],
  "participation-setup": [""],
  "my-coordinator-applications": ["", "cluster", "dzongkhag", ":id"],
  "my-organizations": [
    "",
    "organization",
    "requests/:id",
    "memberships/:id",
    "manage/:id",
    "manage/:id/edit",
  ],
  "my-skills-achievements": ["", "new", ":id", ":id/edit"],
  "skills-achievements-review": ["", ":id"],
  "achievement-categories": ["", "new", ":id/edit"],
}

// Presentation only: APIs still enforce current grants, ownership and scope.
export function dashboardRouteAccess(pathname: string): RouteAccess | null {
  const path = pathname.replace(/\/+$/, "")
  if (path === "/dashboard") return { self: true }
  if (!path.startsWith("/dashboard/")) return null
  const [section, ...parts] = path.slice("/dashboard/".length).split("/")
  const shapes = dashboardPageShapes[section] ?? []
  if (
    !shapes.some((shape) => {
      const expected = shape ? shape.split("/") : []
      return (
        expected.length === parts.length &&
        expected.every((part, index) => part === ":id" || part === parts[index])
      )
    })
  )
    return null
  const create = parts.length === 1 && parts[0] === "new"
  const edit = parts.at(-1) === "edit"
  const catalog = catalogRoutes[section]
  if (catalog)
    return {
      all: create
        ? [`${catalog}.create`]
        : edit
          ? [`${catalog}.read`, `${catalog}.update`]
          : [`${catalog}.read`],
    }
  switch (section) {
    case "reports":
      if (parts[0] === "documents" && parts[1] === "new")
        return { any: ["reports.submit_cluster", "reports.submit_district"] }
      if (parts[0] === "documents")
        return {
          any: [
            "reports.submit_cluster",
            "reports.submit_district",
            "reports.receive_district",
            "reports.receive_all",
          ],
        }
      if (parts[0] === "routing") return { all: ["reports.configure_routing"] }
      return { all: ["reports.read"] }
    case "report-routing":
      return { all: ["reports.configure_routing"] }
    case "assistant-settings":
      return { all: ["assistant.settings.read"] }
    case "audit-log-settings":
      return { all: ["audit_logs.retention.manage"] }
    case "email-settings":
      return { any: ["email_delivery.manage", "emails.read"] }
    case "portfolio-review-settings":
      return { all: ["portfolio_records.settings.read"] }
    case "event-settings":
      return { all: ["events.settings.read"] }
    case "feedback":
      if (parts[0] === "respond") return { all: ["feedback.submit"] }
      // A person can always open feedback they already sent.
      return parts.length
        ? { self: true }
        : { any: ["feedback.submit", "feedback.view"] }
    case "feedback-settings":
      return { any: ["feedback.submit", "feedback.view"] }
    case "my-skills-achievements":
      return {
        all:
          create || edit
            ? ["portfolio_records.manage_own", "files.upload"]
            : ["portfolio_records.manage_own"],
      }
    case "skills-achievements-review":
      return {
        any: ["portfolio_records.read_all", "portfolio_records.read_scoped"],
      }
    case "achievement-categories":
      return { all: ["achievement_categories.manage"] }
    case "catalogs":
      return parts.length ? null : { any: catalogPermissions }
    case "users":
      return { all: create ? ["users.create", "roles.assign"] : ["users.read"] }
    case "roles-permissions":
      return {
        all: create
          ? ["roles.create", "permissions.update", "permissions.read"]
          : edit
            ? [
                "roles.read",
                "roles.update",
                "permissions.update",
                "permissions.read",
              ]
            : ["roles.read"],
      }
    case "organization-types":
      return { all: ["organizations.types.manage"] }
    case "certificate-templates":
      return { all: ["certificate_templates.read"] }
    case "certificates":
      return { all: ["certificates.revoke"] }
    case "certificate-requests":
      return { all: ["certificates.review_events"] }
    case "locations":
      return { all: ["locations.read"] }
    case "organizations":
      return create
        ? { all: ["organizations.read", "organizations.create"] }
        : edit
          ? { any: ["organizations.update", "organizations.update_scoped"] }
          : { any: ["organizations.read", "organizations.read_scoped"] }
    case "public-coordinators":
      return { all: ["coordinators.assignments.read"] }
    case "my-public-coordinator-profile":
      return { self: true }
    case "coordinators":
      if (parts.length === 0)
        return {
          any: [
            "coordinators.assignments.read",
            "coordinators.assignments.read_scoped",
          ],
        }
      return {
        all: create
          ? ["coordinators.assignments.read", "coordinators.assignments.manage"]
          : ["coordinators.assignments.read"],
      }
    case "organization-requests":
      return {
        any: [
          "organizations.requests.read_all",
          "organizations.requests.read_scoped",
        ],
      }
    case "coordinator-applications":
      return { all: ["coordinators.applications.read_all"] }
    case "volunteer-applications":
      return { all: ["volunteers.applications_review"] }
    case "volunteer-shortlisting":
    case "volunteers":
      return { any: ["volunteers.read_all", "volunteers.read_scoped"] }
    case "volunteer-consents":
      return {
        any: [
          "volunteers.consents.read_all",
          "volunteers.consents.read_scoped",
        ],
      }
    case "onboarding-settings":
      return { all: ["onboarding.settings.read"] }
    case "organization-memberships":
      return { all: ["organizations.memberships.read_scoped"] }
    case "events":
      return {
        all: create
          ? ["events.create"]
          : edit
            ? ["events.read", "events.update"]
            : parts.includes("participants")
              ? ["events.read", "registrations.read"]
              : ["events.read"],
      }
    case "event-calendar":
      return { all: ["events.read"] }
    case "volunteer-events":
    case "my-participation":
      return { all: ["activities.read"] }
    case "volunteer-progress":
      return { all: ["hours.read"] }
    case "announcements":
      return create
        ? { all: ["announcements.create"] }
        : edit
          ? { all: ["announcements.read", "announcements.update"] }
          : { self: true }
    case "resources":
      return create
        ? { all: ["resources.create"] }
        : edit
          ? { all: ["resources.read", "resources.update"] }
          : { self: true }
    case "knowledge-base":
      return {
        all:
          create || edit
            ? ["knowledge.read", "knowledge.manage", "files.upload"]
            : parts[1] === "text"
              ? ["knowledge.read", "knowledge.manage"]
              : ["knowledge.read"],
      }
    case "testimonials":
      return parts[0] === "mine"
        ? { all: ["testimonials.read_own"] }
        : create
          ? { all: ["testimonials.read_all", "testimonials.create"] }
          : { any: ["testimonials.read_all", "testimonials.read_own"] }
    case "audit-logs":
      return { all: ["audit_logs.read"] }
    case "notifications":
    case "participation-setup":
      return parts.length ? null : { self: true }
    case "assistant":
      return parts.length ? null : { any: vimoPermissions }
    case "profile":
      return {
        all:
          !parts.length || parts[0] === "participation"
            ? ["profile.read"]
            : parts[0] === "photo"
              ? ["profile.read", "profile.update", "files.upload"]
              : ["profile.read", "profile.update"],
      }
    case "portfolio":
      return {
        all:
          edit || parts[0] === "participation"
            ? ["profile.read", "profile.update"]
            : ["profile.read"],
      }
    case "my-coordinator-applications":
      // Applying needs the profile. Following an application already sent does not.
      return !parts.length || ["cluster", "dzongkhag"].includes(parts[0])
        ? { all: ["profile.read"] }
        : { self: true }
    case "my-organizations":
      if (parts[0] === "manage")
        return edit
          ? { any: ["organizations.update", "organizations.update_scoped"] }
          : { any: ["organizations.read", "organizations.read_scoped"] }
      return {
        all:
          parts[0] === "organization"
            ? ["profile.read", "profile.update"]
            : ["profile.read"],
      }
    case "settings":
      return parts.length <= 1 &&
        (!parts.length || dashboardPageShapes.settings.includes(parts[0]))
        ? { self: true }
        : null
    default:
      return null
  }
}
