import {
  BadgeCheck,
  Bell,
  BriefcaseBusiness,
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
  MapPinned,
  Megaphone,
  MessageSquareQuote,
  MessageSquareText,
  Network,
  NotebookTabs,
  Settings2,
  Shapes,
  ShieldCheck,
  Sparkles,
  Trophy,
  UserRound,
  UsersRound,
  Waves,
  type LucideIcon,
} from "lucide-react"

export type NavigationItem = {
  label: string
  href: string
  icon: LucideIcon
  permissions?: readonly string[]
  description?: string
  aliases?: readonly string[]
  publicCoordinatorOwner?: boolean
  membershipReview?: boolean
  reportRole?: ReportingRole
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
      {
        label: "Volunteer Terms",
        href: "/dashboard/volunteer-terms",
        icon: NotebookTabs,
        permissions: ["volunteer_terms.read"],
        description: "The service commitments volunteers can select.",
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

export const navigationGroups: NavigationGroup[] = [
  {
    id: "people",
    label: "People",
    icon: UsersRound,
    items: [
      myOrganizationsItem,
      {
        label: "Volunteers",
        href: "/dashboard/volunteers",
        icon: UserRound,
        permissions: ["volunteers.read_all", "volunteers.read_scoped"],
      },
      {
        label: "Volunteer Shortlisting",
        href: "/dashboard/volunteer-shortlisting",
        icon: ClipboardList,
        permissions: ["volunteers.read_all", "volunteers.read_scoped"],
      },
      {
        label: "Public Coordinator Directory",
        href: "/dashboard/public-coordinators",
        icon: UsersRound,
        permissions: ["coordinators.assignments.read"],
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
        permissions: ["coordinators.assignments.read"],
      },
      {
        label: "Organizations / Institutions",
        href: "/dashboard/organizations",
        icon: Network,
        permissions: ["organizations.read"],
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
        label: "Volunteer Progress",
        href: "/dashboard/volunteer-progress",
        icon: Trophy,
        permissions: ["hours.read"],
      },
      {
        label: "Manage Events",
        href: "/dashboard/events",
        icon: CalendarDays,
        permissions: ["events.read"],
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
      },
      {
        label: "Coordinator Applications",
        href: "/dashboard/coordinator-applications",
        icon: ClipboardList,
        permissions: ["coordinators.applications.read_all"],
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
        label: "Reports Overview",
        href: "/dashboard/reports",
        icon: FileText,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "Volunteer Reports",
        href: "/dashboard/reports/volunteers",
        icon: UserRound,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "Event & Activity Reports",
        href: "/dashboard/reports/events",
        icon: CalendarDays,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "School & Institution Reports",
        href: "/dashboard/reports/schools",
        icon: GraduationCap,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "Skills & Achievements",
        href: "/dashboard/reports/skills",
        icon: BadgeCheck,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "Cluster & Dzongkhag Reports",
        href: "/dashboard/reports/submissions",
        icon: ClipboardList,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "System Reports",
        href: "/dashboard/reports/system",
        icon: ClipboardList,
        permissions: ["reports.read"],
        reportRole: "ADMIN",
      },
      {
        label: "Reports Overview",
        href: "/dashboard/reports",
        icon: FileText,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "Volunteer Reports",
        href: "/dashboard/reports/volunteers",
        icon: UserRound,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "Event & Activity Reports",
        href: "/dashboard/reports/events",
        icon: CalendarDays,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "School Reports",
        href: "/dashboard/reports/schools",
        icon: GraduationCap,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "Skills & Achievements",
        href: "/dashboard/reports/skills",
        icon: BadgeCheck,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "Cluster Reports",
        href: "/dashboard/reports/clusters",
        icon: Network,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "My Reports",
        href: "/dashboard/reports/consolidated",
        icon: FileText,
        permissions: ["reports.read"],
        reportRole: "DZONGKHAG_COORDINATOR",
      },
      {
        label: "Reports Overview",
        href: "/dashboard/reports",
        icon: FileText,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
      },
      {
        label: "Volunteer Reports",
        href: "/dashboard/reports/volunteers",
        icon: UserRound,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
      },
      {
        label: "Event & Activity Reports",
        href: "/dashboard/reports/events",
        icon: CalendarDays,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
      },
      {
        label: "School Reports",
        href: "/dashboard/reports/schools",
        icon: GraduationCap,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
      },
      {
        label: "Skills & Achievements",
        href: "/dashboard/reports/skills",
        icon: BadgeCheck,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
      },
      {
        label: "My Reports",
        href: "/dashboard/reports/mine",
        icon: ClipboardList,
        permissions: ["reports.read"],
        reportRole: "CLUSTER_COORDINATOR",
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
    ],
  },
  {
    id: "settings",
    label: "Settings",
    icon: Settings2,
    items: [
      {
        label: "Vimo Settings",
        href: "/dashboard/assistant-settings",
        icon: Settings2,
        permissions: ["assistant.settings.read"],
        description: "Configure the Vimo provider and model.",
      },
      {
        label: "Onboarding Settings",
        href: "/dashboard/onboarding-settings",
        icon: Settings2,
        permissions: ["onboarding.settings.read"],
        description: "Review routing and guardian consent requirements.",
        aliases: ["Review policy", "Membership settings", "Consent settings"],
      },
      {
        label: "Skills & Achievement Verification",
        href: "/dashboard/portfolio-review-settings",
        icon: Settings2,
        permissions: ["portfolio_records.settings.read"],
        description:
          "Verification requirements and reviewer routing for skills and achievements.",
        aliases: [
          "Skills settings",
          "Achievement settings",
          "Verification policy",
        ],
      },
    ],
  },
]

export const vimoItem: NavigationItem = {
  label: "Vimo Assistant",
  href: "/dashboard/assistant",
  icon: Sparkles,
}

export const primaryItems: NavigationItem[] = [
  dashboardItem,
  vimoItem,
  {
    label: "My Skills & Achievements",
    href: "/dashboard/my-skills-achievements",
    icon: Trophy,
    permissions: ["profile.read"],
  },
]

export const personalItems: NavigationItem[] = [
  {
    label: "My Skills & Achievements",
    href: "/dashboard/my-skills-achievements",
    icon: Trophy,
    permissions: ["profile.read"],
  },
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
  { label: "Notifications", href: "/dashboard/notifications", icon: Bell },
  vimoItem,
  {
    label: "My coordinator applications",
    href: "/dashboard/my-coordinator-applications",
    icon: ClipboardList,
    aliases: ["My applications", "Coordinator application status"],
  },
  { label: "Account Settings", href: "/dashboard/settings", icon: Settings2 },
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
    (!item.reportRole || item.reportRole === reportingRole(roleCodes))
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
