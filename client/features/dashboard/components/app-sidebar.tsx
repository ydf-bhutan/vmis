"use client"

import Image from "next/image"
import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Archive,
  BadgeCheck,
  Bell,
  Trophy,
  BriefcaseBusiness,
  CalendarDays,
  ClipboardList,
  Compass,
  FileClock,
  FolderKanban,
  GraduationCap,
  Heart,
  LibraryBig,
  LayoutDashboard,
  MapPinned,
  MessageSquareQuote,
  Megaphone,
  Network,
  NotebookTabs,
  ShieldCheck,
  Shapes,
  Sparkles,
  UserRound,
  UsersRound,
  Waves,
} from "lucide-react"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar"
import { NavUser } from "./nav-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useRegistrationDirectory } from "@/features/registration/hooks/use-registration-directory"

const managementPermissions: Record<string, string[]> = {
  "/dashboard/users": ["users.read"],
  "/dashboard/roles-permissions": ["roles.read"],
  "/dashboard/sdgs": ["sdgs.read"],
  "/dashboard/gnh-pillars": ["gnh_pillars.read"],
  "/dashboard/focus-areas": ["focus_areas.read"],
  "/dashboard/locations": ["locations.read"],
  "/dashboard/events": ["events.read"],
  "/dashboard/volunteer-events": ["activities.read"],
  "/dashboard/my-participation": ["activities.read"],
  "/dashboard/badge-rules": ["badge_rules.read"],
  "/dashboard/event-types": ["event_types.read"],
  "/dashboard/skills": ["skills.read"],
  "/dashboard/occupations": ["occupations.read"],
  "/dashboard/audit-logs": ["audit_logs.read"],
  "/dashboard/qualifications": ["qualifications.read"],
  "/dashboard/volunteer-terms": ["volunteer_terms.read"],
  "/dashboard/resource-categories": ["resource_categories.read"],
  "/dashboard/organizations": ["organizations.read"],
  "/dashboard/organization-requests": [
    "organizations.requests.read_all",
    "organizations.requests.read_scoped",
  ],
  "/dashboard/coordinator-applications": ["coordinators.applications.read_all"],
  "/dashboard/coordinators": ["coordinators.assignments.read"],
  "/dashboard/volunteer-consents": [
    "volunteers.consents.read_all",
    "volunteers.consents.read_scoped",
  ],
  "/dashboard/organization-memberships": [
    "organizations.memberships.read_scoped",
  ],
  "/dashboard/volunteers": ["volunteers.read_all", "volunteers.read_scoped"],
  "/dashboard/testimonials": ["testimonials.read_all", "testimonials.read_own"],
}

const sections = [
  {
    label: "Overview",
    items: [
      { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
      { label: "Notifications", href: "/dashboard/notifications", icon: Bell },
      { label: "Vimo Assistant", href: "/dashboard/assistant", icon: Sparkles },
      {
        label: "Testimonials",
        href: "/dashboard/testimonials",
        icon: MessageSquareQuote,
      },
      { label: "Portfolio Directory", href: "#", icon: UsersRound },
    ],
  },
  {
    label: "Administration",
    items: [
      { label: "User Accounts", href: "/dashboard/users", icon: UserRound },
      {
        label: "Roles & Permissions",
        href: "/dashboard/roles-permissions",
        icon: ShieldCheck,
      },
      { label: "Audit Logs", href: "/dashboard/audit-logs", icon: FileClock },
      { label: "Backups", href: "#", icon: Archive },
    ],
  },
  {
    label: "Categories & Frameworks",
    items: [
      { label: "SDGs", href: "/dashboard/sdgs", icon: Waves },
      { label: "GNH Pillars", href: "/dashboard/gnh-pillars", icon: Heart },
      { label: "Focus Areas", href: "/dashboard/focus-areas", icon: MapPinned },
      { label: "Locations", href: "/dashboard/locations", icon: MapPinned },
      { label: "Event Types", href: "/dashboard/event-types", icon: Shapes },
      { label: "Skills", href: "/dashboard/skills", icon: BadgeCheck },
      {
        label: "Qualifications",
        href: "/dashboard/qualifications",
        icon: GraduationCap,
      },
      {
        label: "Occupations",
        href: "/dashboard/occupations",
        icon: BriefcaseBusiness,
      },
      {
        label: "Volunteer Terms",
        href: "/dashboard/volunteer-terms",
        icon: NotebookTabs,
      },
      {
        label: "Resource Categories",
        href: "/dashboard/resource-categories",
        icon: FolderKanban,
      },
      {
        label: "Badge & Milestone Rules",
        href: "/dashboard/badge-rules",
        icon: Trophy,
      },
      {
        label: "Organization/Institution Type",
        href: "/dashboard/organization-types",
        icon: Network,
      },
    ],
  },
  {
    label: "Events & Classifications",
    items: [
      {
        label: "Discover Events",
        href: "/dashboard/volunteer-events",
        icon: Compass,
      },
      {
        label: "My Participation",
        href: "/dashboard/my-participation",
        icon: CalendarDays,
      },
      { label: "Manage Events", href: "/dashboard/events", icon: CalendarDays },
    ],
  },
  {
    label: "Programme Structure",
    items: [
      {
        label: "Organization/Institution",
        href: "/dashboard/organizations",
        icon: ClipboardList,
      },
      {
        label: "Organization Requests",
        href: "/dashboard/organization-requests",
        icon: FileClock,
      },
      {
        label: "Coordinator Applications",
        href: "/dashboard/coordinator-applications",
        icon: ClipboardList,
      },
      {
        label: "Coordinators",
        href: "/dashboard/coordinators",
        icon: UsersRound,
      },
      { label: "Volunteers", href: "/dashboard/volunteers", icon: UserRound },
      {
        label: "Consent Verification",
        href: "/dashboard/volunteer-consents",
        icon: BadgeCheck,
      },
      {
        label: "Membership Requests",
        href: "/dashboard/organization-memberships",
        icon: UsersRound,
      },
    ],
  },
  {
    label: "Communication",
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
    ],
  },
]

export function AppSidebar() {
  const pathname = usePathname()
  const access = usePermissions()
  const directory = useRegistrationDirectory()
  const visibleSections = sections
    .map((section) => ({
      ...section,
      items: section.items.filter(
        (item) =>
          (!managementPermissions[item.href] ||
            access.isLoading ||
            access.can(managementPermissions[item.href], "any")) &&
          (item.href !== "/dashboard/organization-memberships" ||
            directory.data?.policies.membership_requires_verification === true)
      ),
    }))
    .filter((section) => section.items.length > 0)

  return (
    <Sidebar collapsible="icon" className="border-r border-border bg-card">
      <SidebarHeader className="h-14 justify-center border-b border-border px-4">
        <Link
          href="/dashboard"
          className="flex items-center gap-3 overflow-hidden"
        >
          <Image
            src="/logo-no-bg.png"
            alt=""
            width={42}
            height={42}
            className="size-10 shrink-0 object-contain"
          />
          <span className="min-w-0 leading-tight">
            <span className="block text-sm font-semibold text-foreground">
              VMIS
            </span>
            <span className="block text-[11px] tracking-tight whitespace-nowrap text-muted-foreground">
              Bhutan Youth Development Fund
            </span>
          </span>
        </Link>
      </SidebarHeader>
      <SidebarContent className="gap-0 px-2 py-3">
        {visibleSections.map((section) => (
          <SidebarGroup key={section.label} className="px-1 py-2">
            <SidebarGroupLabel className="px-2 text-[11px] font-medium text-muted-foreground">
              {section.label}
            </SidebarGroupLabel>
            <SidebarMenu className="gap-0.5">
              {section.items.map((item) => {
                const Icon = item.icon
                const isParticipantTestimonials =
                  item.href === "/dashboard/testimonials" &&
                  !access.can("testimonials.read_all")
                const label = isParticipantTestimonials
                  ? "My Testimonials"
                  : item.label
                const href = isParticipantTestimonials
                  ? "/dashboard/testimonials/mine"
                  : item.href
                const active =
                  item.href === "/dashboard/roles-permissions" ||
                  item.href === "/dashboard/users" ||
                  item.href === "/dashboard/testimonials" ||
                  item.href === "/dashboard/announcements" ||
                  item.href === "/dashboard/resources" ||
                  item.href === "/dashboard/resource-categories" ||
                  item.href === "/dashboard/volunteer-terms"
                    ? pathname.startsWith(item.href)
                    : item.href !== "#" && pathname === item.href
                return (
                  <SidebarMenuItem key={item.label}>
                    <SidebarMenuButton
                      isActive={active}
                      tooltip={label}
                      render={<Link href={href} />}
                      className="h-9 rounded-md px-2.5 text-[13px] data-[active=true]:bg-orange-50 data-[active=true]:font-medium data-[active=true]:text-orange-800 dark:data-[active=true]:bg-orange-950/40 dark:data-[active=true]:text-orange-200"
                    >
                      <Icon className="size-[17px]" />
                      <span>{label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroup>
        ))}
      </SidebarContent>

      <SidebarFooter className="border-t border-border p-3">
        <NavUser />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
