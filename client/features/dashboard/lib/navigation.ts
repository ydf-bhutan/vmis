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
  membershipReview?: boolean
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
          "Skills volunteers can declare and activities can require.",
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
    label: "Organizations & Geography",
    icon: Network,
    items: [
      {
        label: "Organization Types",
        href: "/dashboard/organization-types",
        icon: Network,
        permissions: ["organizations.types.manage"],
        description: "Organization and institution classifications.",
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

export const navigationGroups: NavigationGroup[] = [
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
      },
      {
        label: "Coordinators",
        href: "/dashboard/coordinators",
        icon: UsersRound,
        permissions: ["coordinators.assignments.read"],
      },
      {
        label: "Organizations",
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
        label: "Manage Events",
        href: "/dashboard/events",
        icon: CalendarDays,
        permissions: ["events.read"],
      },
      {
        label: "Event Reports",
        href: "/dashboard/events/reports",
        icon: FileText,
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
        label: "Organization Requests",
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
        membershipReview: true,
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
    ],
  },
  {
    id: "administration",
    label: "Administration",
    icon: Settings2,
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
]

export const vimoItem: NavigationItem = {
  label: "Vimo Assistant",
  href: "/dashboard/assistant",
  icon: Sparkles,
}

export const primaryItems: NavigationItem[] = [dashboardItem, vimoItem]

export const personalItems: NavigationItem[] = [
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
  membershipReview: boolean
) {
  return (
    (!item.permissions ||
      item.permissions.some((code) => permissions.has(code))) &&
    (!item.membershipReview || membershipReview)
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
