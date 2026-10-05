"use client"

import Image from "next/image"
import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Archive,
  BadgeCheck,
  BookOpenCheck,
  BriefcaseBusiness,
  CalendarDays,
  ClipboardList,
  FileClock,
  FolderKanban,
  GraduationCap,
  Heart,
  LayoutDashboard,
  MapPinned,
  Network,
  NotebookTabs,
  Settings,
  ShieldCheck,
  Shapes,
  UserRound,
  UsersRound,
  Waves,
} from "lucide-react"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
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

const sections = [
  {
    label: "Overview",
    items: [
      { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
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
      { label: "Event Types", href: "#", icon: Shapes },
      { label: "Skills", href: "#", icon: BadgeCheck },
      { label: "Qualifications", href: "#", icon: GraduationCap },
      { label: "Occupations", href: "#", icon: BriefcaseBusiness },
      { label: "Volunteer Terms", href: "/dashboard/volunteer-terms", icon: NotebookTabs },
      { label: "Resource Categories", href: "/dashboard/resource-categories", icon: FolderKanban },
      { label: "Badge & Milestone Rules", href: "#", icon: BookOpenCheck },
      { label: "Organization/Institution Type", href: "/dashboard/organization-types", icon: Network },
    ],
  },
  {
    label: "Events & Classifications",
    items: [{ label: "Manage Events", href: "#", icon: CalendarDays }],
  },
  {
    label: "Programme Structure",
    items: [
      { label: "Organization/Institution", href: "#", icon: ClipboardList },
    ],
  },
]

export function AppSidebar() {
  const pathname = usePathname()
  const { data: user } = useCurrentUser()
  const name = user?.username ?? "VMIS Administrator"
  const initials = name
    .split(/[\s._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("")

  return (
    <Sidebar collapsible="icon" className="border-r border-border bg-card">
      <SidebarHeader className="h-[72px] justify-center border-b border-border px-4">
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
            <span className="block whitespace-nowrap text-[11px] tracking-tight text-muted-foreground">
              Bhutan Youth Development Fund
            </span>
          </span>
        </Link>
      </SidebarHeader>
      <SidebarContent className="gap-0 px-2 py-3">
        {sections.map((section) => (
          <SidebarGroup key={section.label} className="px-1 py-2">
            <SidebarGroupLabel className="px-2 text-[11px] font-medium text-muted-foreground">
              {section.label}
            </SidebarGroupLabel>
            <SidebarMenu className="gap-0.5">
              {section.items.map((item) => {
                const Icon = item.icon
                const active =
                  item.href === "/dashboard/roles-permissions" || item.href === "/dashboard/users" || item.href === "/dashboard/resource-categories" || item.href === "/dashboard/volunteer-terms"
                    ? pathname.startsWith(item.href)
                    : item.href !== "#" && pathname === item.href
                return (
                  <SidebarMenuItem key={item.label}>
                    <SidebarMenuButton
                      isActive={active}
                      tooltip={item.label}
                      render={<Link href={item.href} />}
                      className="h-9 rounded-md px-2.5 text-[13px] data-[active=true]:bg-orange-50 data-[active=true]:font-medium data-[active=true]:text-orange-800 dark:data-[active=true]:bg-orange-950/40 dark:data-[active=true]:text-orange-200"
                    >
                      <Icon className="size-[17px]" />
                      <span>{item.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroup>
        ))}
      </SidebarContent>
      <SidebarFooter className="border-t border-border p-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <Avatar className="size-8 shrink-0">
            <AvatarFallback className="bg-orange-100 text-xs font-semibold text-orange-800 dark:bg-orange-950 dark:text-orange-100">
              {initials || "VM"}
            </AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium">{name}</p>
            <p className="truncate text-[11px] text-muted-foreground">
              {user?.email ?? "Administrator"}
            </p>
          </div>
          <Settings className="size-4 shrink-0 text-muted-foreground" />
        </div>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
