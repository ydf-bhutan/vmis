import {
  BadgeCheck,
  Bell,
  BookOpenText,
  BriefcaseBusiness,
  CalendarCog,
  CalendarDays,
  Award,
  ClipboardList,
  Compass,
  FileClock,
  FileText,
  FolderKanban,
  GraduationCap,
  Heart,
  LayoutDashboard,
  LibraryBig,
  Mail,
  MapPinned,
  Megaphone,
  MessageSquareQuote,
  MessageSquareText,
  Network,
  Route,
  Settings2,
  Shapes,
  ShieldCheck,
  Trophy,
  UserRound,
  UserRoundPlus,
  UsersRound,
  Waves,
  type LucideIcon,
} from "lucide-react"
import { VimoMark } from "@/features/assistant/components/vimo-mark"

export type NavigationItem = {
  label: string
  href: string
  icon: LucideIcon
  permissions?: readonly string[]
  description?: string
  aliases?: readonly string[]
  publicCoordinatorOwner?: boolean
  membershipReview?: boolean
  /** Coordinators see it only while area review is switched on. */
  organizationReview?: boolean
  reportRole?: ReportingRole | "any" | "viewer"
  /** Administrators can never use the page, whatever their permissions. */
  notForAdministrators?: boolean
}

export type ReportingRole =
  "ADMIN" | "DZONGKHAG_COORDINATOR" | "CLUSTER_COORDINATOR"

export function reportingRole(
  roleCodes: ReadonlySet<string>
): ReportingRole | null {
  if (roleCodes.has("ADMIN")) return "ADMIN"
  if (roleCodes.has("DZONGKHAG_COORDINATOR")) return "DZONGKHAG_COORDINATOR"
  if (roleCodes.has("CLUSTER_COORDINATOR")) return "CLUSTER_COORDINATOR"
  return null
}

/** Matches the server: a custom role that sees all areas may view, not submit. */
export function canViewProgrammeReports(
  roleCodes: ReadonlySet<string>,
  permissions: ReadonlySet<string>
) {
  return (
    reportingRole(roleCodes) !== null ||
    (permissions.has("volunteers.read_all") &&
      permissions.has("events.manage_all"))
  )
}

/** Matches the server: coordinators review requests only while area review is on. */
export function canReviewOrganizationRequests(
  permissions: ReadonlySet<string>,
  areaReview: boolean | undefined
) {
  return (
    permissions.has("organizations.requests.read_all") ||
    (areaReview === true &&
      permissions.has("organizations.requests.read_scoped"))
  )
}

const reportNavigationPermissions = ["reports.view", "reports.read"] as const

export type NavigationGroup = {
  id: string
  label: string
  icon: LucideIcon
  items: NavigationItem[]
}

export const catalogGroups: NavigationGroup[] = [
  {
    id: "impact",
    label: "Impact Frameworks",
    icon: Heart,
    items: [
      {
        label: "SDGs",
        href: "/dashboard/sdgs",
        icon: Waves,
        permissions: ["sdgs.read"],
        description:
          "Sustainable Development Goals used to classify programme impact.",
        aliases: ["sustainable development goals"],
      },
      {
        label: "GNH Pillars",
        href: "/dashboard/gnh-pillars",
        icon: Heart,
        permissions: ["gnh_pillars.read"],
        description:
          "Gross National Happiness pillars linked to programme activities.",
        aliases: ["gross national happiness"],
      },
      {
        label: "Focus Areas",
        href: "/dashboard/focus-areas",
        icon: MapPinned,
        permissions: ["focus_areas.read"],
        description:
          "The themes and priorities that guide volunteer activities.",
      },
    ],
  },
  {
    id: "volunteer",
    label: "Volunteer Details",
    icon: UserRound,
    items: [
      {
        label: "Skills",
        href: "/dashboard/skills",
        icon: BadgeCheck,
        permissions: ["skills.read"],
        description:
          "Skills members can submit for verification and activities can require.",
      },
      {
        label: "Qualifications",
        href: "/dashboard/qualifications",
        icon: GraduationCap,
        permissions: ["qualifications.read"],
        description:
          "Education and qualification choices for volunteer profiles.",
      },
      {
        label: "Achievement Categories",
        href: "/dashboard/achievement-categories",
        icon: Trophy,
        permissions: ["achievement_categories.manage"],
        description: "Achievement categories and per-user submission limits.",
      },
      {
        label: "Occupations",
        href: "/dashboard/occupations",
        icon: BriefcaseBusiness,
        permissions: ["occupations.read"],
        description: "Occupation choices used in volunteer profiles.",
      },
    ],
  },
  {
    id: "programme",
    label: "Activities & Recognition",
    icon: CalendarDays,
    items: [
      {
        label: "Event Types",
        href: "/dashboard/event-types",
        icon: Shapes,
        permissions: ["event_types.read"],
        description: "Categories used to organize programme events.",
      },
      {
        label: "Badge & Milestone Rules",
        href: "/dashboard/badge-rules",
        icon: Trophy,
        permissions: ["badge_rules.read"],
        description: "Recognition levels and milestone rule configuration.",
      },
    ],
  },
  {
    id: "organization",
    label: "Organizations / Institutions & Geography",
    icon: Network,
    items: [
      {
        label: "Organization / Institution Types",
        href: "/dashboard/organization-types",
        icon: Network,
        permissions: ["organizations.types.manage"],
        description: "Organization / Institution classifications.",
        aliases: ["institution types"],
      },
      {
        label: "Locations",
        href: "/dashboard/locations",
        icon: MapPinned,
        permissions: ["locations.read"],
        description: "Countries, location types, areas and parent rules.",
      },
    ],
  },
  {
    id: "content",
    label: "Content",
    icon: LibraryBig,
    items: [
      {
        label: "Resource Categories",
        href: "/dashboard/resource-categories",
        icon: FolderKanban,
        permissions: ["resource_categories.read"],
        description:
          "Categories for learning materials in the Resource Library.",
      },
    ],
  },
]

export const catalogItems = catalogGroups.flatMap((group) => group.items)
export const catalogPermissions = catalogItems.flatMap(
  (item) => item.permissions ?? []
)
export const catalogHub: NavigationItem = {
  label: "Categories & Frameworks",
  href: "/dashboard/catalogs",
  icon: Shapes,
  permissions: catalogPermissions,
  aliases: ["catalogs", "reference data", "configuration"],
}

export const dashboardItem: NavigationItem = {
  label: "Dashboard",
  href: "/dashboard",
  icon: LayoutDashboard,
}

export const myOrganizationsItem: NavigationItem = {
  label: "My Organizations / Institutions",
  href: "/dashboard/my-organizations",
  icon: Network,
  permissions: ["profile.read"],
  aliases: [
    "My institutions",
    "Affiliations",
    "Join Organization / Institution",
    "Membership status",
  ],
  description:
    "Your memberships, coordinator assignments and organization / institution requests.",
}

const myCoordinatorApplicationsItem: NavigationItem = {
  label: "My coordinator applications",
  href: "/dashboard/my-coordinator-applications",
  icon: ClipboardList,
  permissions: ["profile.read"],
  notForAdministrators: true,
  aliases: ["My applications", "Coordinator application status"],
}

export const navigationGroups: NavigationGroup[] = [
  {
    id: "my-activities",
    label: "My activities",
    icon: UserRound,
    items: [
      myOrganizationsItem,
      myCoordinatorApplicationsItem,
      {
        label: "My Skills & Achievements",
        href: "/dashboard/my-skills-achievements",
        icon: Trophy,
        permissions: ["portfolio_records.manage_own"],
      },
      {
        label: "Service Progress",
        href: "/dashboard/volunteer-progress",
        icon: Trophy,
        permissions: ["hours.read"],
      },
    ],
  },
  {
    id: "people",
    label: "People",
    icon: UsersRound,
    items: [
      {
        label: "Volunteers",
        href: "/dashboard/volunteers",
        icon: UserRound,
        permissions: ["volunteers.read_all", "volunteers.read_scoped"],
        aliases: [
          "Volunteer directory",
          "Volunteer shortlisting",
          "Shortlists",
        ],
      },
      {
        label: "My public coordinator profile",
        href: "/dashboard/my-public-coordinator-profile",
        icon: UserRound,
        publicCoordinatorOwner: true,
      },
      {
        label: "Coordinators",
        href: "/dashboard/coordinators",
        icon: UsersRound,
        permissions: [
          "coordinators.assignments.read",
          "coordinators.assignments.read_scoped",
        ],
        aliases: ["Public coordinator directory", "Coordinator assignments"],
      },
      {
        label: "Organizations / Institutions",
        href: "/dashboard/organizations",
        icon: Network,
        permissions: ["organizations.read", "organizations.read_scoped"],
        aliases: ["institutions"],
      },
    ],
  },
  {
    id: "events",
    label: "Events",
    icon: CalendarDays,
    items: [
      {
        label: "Discover Events",
        href: "/dashboard/volunteer-events",
        icon: Compass,
        permissions: ["activities.read"],
      },
      {
        label: "My Participation",
        href: "/dashboard/my-participation",
        icon: CalendarDays,
        permissions: ["activities.read"],
      },
      {
        label: "Manage Events",
        href: "/dashboard/events",
        icon: CalendarDays,
        permissions: ["events.read"],
      },
      {
        label: "Certificate Requests",
        href: "/dashboard/certificate-requests",
        icon: Award,
        permissions: ["certificates.review_events"],
      },
      {
        label: "Event Calendar",
        href: "/dashboard/event-calendar",
        icon: CalendarDays,
        permissions: ["events.read"],
      },
    ],
  },
  {
    id: "catalogs",
    label: "Categories & Frameworks",
    icon: Shapes,
    items: [...catalogItems, { ...catalogHub, label: "View all" }],
  },
  {
    id: "reviews",
    label: "Reviews & Requests",
    icon: ClipboardList,
    items: [
      {
        label: "Skills & Achievements",
        href: "/dashboard/skills-achievements-review",
        icon: BadgeCheck,
        permissions: [
          "portfolio_records.read_all",
          "portfolio_records.read_scoped",
        ],
      },
      {
        label: "Organization / Institution Requests",
        href: "/dashboard/organization-requests",
        icon: FileClock,
        permissions: [
          "organizations.requests.read_all",
          "organizations.requests.read_scoped",
        ],
        organizationReview: true,
      },
      {
        label: "Coordinator Applications",
        href: "/dashboard/coordinator-applications",
        icon: ClipboardList,
        permissions: ["coordinators.applications.read_all"],
      },
      {
        label: "Volunteer Applications",
        href: "/dashboard/volunteer-applications",
        icon: ClipboardList,
        permissions: ["volunteers.applications_review"],
      },
      {
        label: "Consent Verification",
        href: "/dashboard/volunteer-consents",
        icon: BadgeCheck,
        permissions: [
          "volunteers.consents.read_all",
          "volunteers.consents.read_scoped",
        ],
      },
      {
        label: "Membership Requests",
        href: "/dashboard/organization-memberships",
        icon: UsersRound,
        permissions: ["organizations.memberships.read_scoped"],
      },
    ],
  },
  {
    id: "communication",
    label: "Communication",
    icon: Megaphone,
    items: [
      {
        label: "Announcements",
        href: "/dashboard/announcements",
        icon: Megaphone,
      },
      {
        label: "Resource Library",
        href: "/dashboard/resources",
        icon: LibraryBig,
      },
      {
        label: "Testimonials",
        href: "/dashboard/testimonials",
        icon: MessageSquareQuote,
        permissions: ["testimonials.read_all", "testimonials.read_own"],
      },
      {
        label: "Feedback",
        href: "/dashboard/feedback",
        icon: MessageSquareText,
        permissions: ["feedback.submit", "feedback.view"],
        description: "Submit or analyze overall VMIS feedback.",
      },
    ],
  },
  {
    id: "reports",
    label: "Reports",
    icon: FileText,
    items: [
      {
        label: "Programme reports",
        href: "/dashboard/reports",
        icon: FileText,
        permissions: reportNavigationPermissions,
        reportRole: "viewer",
      },
      {
        label: "Event reports",
        href: "/dashboard/events/reports",
        icon: CalendarDays,
        permissions: ["events.read"],
      },
      {
        label: "Report submissions",
        href: "/dashboard/reports/documents",
        icon: FileText,
        permissions: [
          "reports.submit_cluster",
          "reports.submit_district",
          "reports.receive_district",
          "reports.receive_all",
        ],
        reportRole: "any",
      },
    ],
  },
  {
    id: "administration",
    label: "Administration",
    icon: ShieldCheck,
    items: [
      {
        label: "User Accounts",
        href: "/dashboard/users",
        icon: UserRound,
        permissions: ["users.read"],
      },
      {
        label: "Roles & Permissions",
        href: "/dashboard/roles-permissions",
        icon: ShieldCheck,
        permissions: ["roles.read"],
      },
      {
        label: "Knowledge Base",
        href: "/dashboard/knowledge-base",
        icon: BookOpenText,
        permissions: ["knowledge.read"],
        description: "Documents and articles Vimo uses to answer questions.",
        aliases: ["Vimo documents", "Vimo knowledge", "Policies"],
      },
      {
        label: "Audit Logs",
        href: "/dashboard/audit-logs",
        icon: FileClock,
        permissions: ["audit_logs.read"],
      },
      {
        label: "Certificate Templates",
        href: "/dashboard/certificate-templates",
        icon: Award,
        permissions: ["certificate_templates.read"],
      },
      {
        label: "Issued Certificates",
        href: "/dashboard/certificates",
        icon: BadgeCheck,
        permissions: ["certificates.revoke"],
      },
    ],
  },
  {
    id: "settings",
    label: "Settings",
    icon: Settings2,
    items: [
      {
        label: "Audit Log Settings",
        href: "/dashboard/audit-log-settings",
        icon: FileClock,
        permissions: ["audit_logs.retention.manage"],
        description: "Choose how long audit records are kept.",
      },
      {
        label: "Email Settings",
        href: "/dashboard/email-settings",
        icon: Mail,
        permissions: ["email_delivery.manage", "emails.read"],
        description:
          "Set up the sender, mail server and limits, and retry failed emails.",
        aliases: [
          "SMTP",
          "Email quota",
          "Email delivery",
          "Test email",
          "Failed emails",
        ],
      },
      {
        label: "Vimo Settings",
        href: "/dashboard/assistant-settings",
        icon: VimoMark,
        permissions: ["assistant.settings.read"],
        description:
          "Turn Vimo on or off, choose its AI provider and set limits.",
      },
      {
        label: "Onboarding Settings",
        href: "/dashboard/onboarding-settings",
        icon: UserRoundPlus,
        permissions: ["onboarding.settings.read"],
        description:
          "Sign-ups, volunteer requirements, guardian consent and reviewers.",
        aliases: [
          "Sign-up settings",
          "Registration settings",
          "Review policy",
          "Membership settings",
          "Consent settings",
        ],
      },
      {
        label: "Event Settings",
        href: "/dashboard/event-settings",
        icon: CalendarCog,
        permissions: ["events.settings.read"],
        description:
          "Set the time between events, administrator service hours and when records are finalized.",
        aliases: [
          "Finalize records",
          "Archive events",
          "Event records",
          "Administrator service hours",
          "Badges for administrators",
        ],
      },
      {
        label: "Report routing",
        href: "/dashboard/report-routing",
        icon: Route,
        permissions: ["reports.configure_routing"],
        reportRole: "ADMIN",
        description: "Choose who receives new cluster reports.",
      },
      {
        label: "Skills & Achievement Verification",
        href: "/dashboard/portfolio-review-settings",
        icon: BadgeCheck,
        permissions: ["portfolio_records.settings.read"],
        description:
          "Choose whether skills and achievements are checked, and by whom.",
        aliases: [
          "Skills settings",
          "Achievement settings",
          "Verification policy",
        ],
      },
    ],
  },
]

/** Any one of these lets a person talk to Vimo. The server checks the same list. */
export const vimoPermissions = [
  "assistant.guidance.use",
  "assistant.personal.use",
  "assistant.coordination.use",
  "assistant.reporting.use",
  "assistant.actions.use",
] as const

export const vimoItem: NavigationItem = {
  label: "Vimo Assistant",
  href: "/dashboard/assistant",
  icon: VimoMark,
  permissions: vimoPermissions,
}

export const notificationItem: NavigationItem = {
  label: "Notifications",
  href: "/dashboard/notifications",
  icon: Bell,
}

export const primaryItems: NavigationItem[] = [
  dashboardItem,
  notificationItem,
  vimoItem,
]

export const personalItems: NavigationItem[] = [
  {
    label: "My profile",
    href: "/dashboard/profile",
    icon: UserRound,
    permissions: ["profile.read"],
    aliases: [
      "Portfolio",
      "My portfolio",
      "Participation details",
      "Qualifications",
      "Affiliation",
    ],
  },
  vimoItem,
  notificationItem,
  {
    label: "Account Settings",
    href: "/dashboard/settings",
    icon: Settings2,
    aliases: ["Appearance", "Theme", "Dark mode", "Text size", "Security"],
  },
]

export function routeMatches(pathname: string, href: string) {
  const path = pathname.replace(/\/+$/, "") || "/"
  return path === href || (href !== "/dashboard" && path.startsWith(`${href}/`))
}

export function navigationItemActive(pathname: string, item: NavigationItem) {
  if (!routeMatches(pathname, item.href)) return false

  const allItems = [
    ...primaryItems,
    ...navigationGroups.flatMap((group) => group.items),
  ]
  const hasMoreSpecificMatch = allItems.some(
    (candidate) =>
      candidate.href.length > item.href.length &&
      candidate.href.startsWith(`${item.href}/`) &&
      routeMatches(pathname, candidate.href)
  )

  return !hasMoreSpecificMatch
}

export function navigationItemVisible(
  item: NavigationItem,
  permissions: ReadonlySet<string>,
  membershipReview: boolean,
  roleCodes: ReadonlySet<string> = new Set()
) {
  return (
    (!item.permissions ||
      item.permissions.some((code) => permissions.has(code))) &&
    (!item.membershipReview || membershipReview) &&
    (!item.notForAdministrators || !roleCodes.has("ADMIN")) &&
    (!item.reportRole ||
      (item.reportRole === "viewer"
        ? canViewProgrammeReports(roleCodes, permissions)
        : item.reportRole === "any"
          ? reportingRole(roleCodes) !== null
          : item.reportRole === reportingRole(roleCodes)))
  )
}

export function personalizeItem(
  item: NavigationItem,
  permissions: ReadonlySet<string>
): NavigationItem {
  return item.href === "/dashboard/testimonials" &&
    !permissions.has("testimonials.read_all")
    ? {
        ...item,
        label: "My Testimonials",
        href: "/dashboard/testimonials/mine",
      }
    : item
}
