"use client"

import Link from "next/link"
import { LayoutDashboard } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ParticipationStatus } from "@/features/registration/components/participation-status"
import { useNavigation } from "../hooks/use-navigation"
import { catalogHub } from "../lib/navigation"

// Start with the sidebar's permitted destinations, then select management work.
// Personal event discovery and public content are available through the sidebar.
const personalEventRoutes = new Set([
  "/dashboard/volunteer-events",
  "/dashboard/my-participation",
])
const contentManagementPermissions: Record<string, string> = {
  "/dashboard/announcements": "announcements.read",
  "/dashboard/resources": "resources.read",
  "/dashboard/testimonials": "testimonials.read_all",
}

export function DashboardHomePage() {
  const access = usePermissions()
  const navigation = useNavigation()
  const managementGroups = navigation.groups
    .map((group) => ({
      ...group,
      items: group.items
        .filter((item) => {
          if (personalEventRoutes.has(item.href)) return false
          if (group.id === "catalogs") return item.href === catalogHub.href
          if (group.id === "communication") {
            const permission = contentManagementPermissions[item.href]
            return Boolean(permission && access.can(permission))
          }
          return true
        })
        .map((item) => (item.href === catalogHub.href ? catalogHub : item)),
    }))
    .filter((group) => group.items.length > 0)
  const hasManagement = managementGroups.length > 0

  return (
    <main className="mx-auto w-full max-w-7xl p-6 md:p-10">
      <PageTitle icon={LayoutDashboard}>Dashboard</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Access your VMIS workspace and personal participation details.
      </p>
      {access.isLoading ? (
        <div role="status" aria-label="Loading dashboard" className="mt-6">
          <Skeleton className="h-40 w-full" />
        </div>
      ) : access.isError ? (
        <Alert className="mt-6">
          <AlertTitle>Could not load your workspace access</AlertTitle>
          <AlertDescription>
            <p>Try again to load the pages available to your account.</p>
            <Button variant="outline" onClick={() => void access.refetch()}>
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : (
        <>
          {hasManagement && (
            <section aria-labelledby="management-heading" className="mt-6">
              <h2 id="management-heading" className="text-base font-semibold">
                Your management workspace
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Open the management and review pages available to your account.
              </p>
              <div className="mt-4 grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
                {managementGroups.map((group) => (
                  <Card key={group.id} className="min-w-0">
                    <CardHeader>
                      <CardTitle role="heading" aria-level={3}>
                        {group.label}
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ul className="space-y-2">
                        {group.items.map((item) => (
                          <li key={item.href}>
                            <Button
                              nativeButton={false}
                              role="link"
                              variant="outline"
                              className="w-full justify-start"
                              render={<Link href={item.href} />}
                            >
                              <item.icon aria-hidden="true" />
                              <span className="truncate">{item.label}</span>
                            </Button>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </section>
          )}
          <section
            aria-label="Personal participation"
            className="mt-6 space-y-4"
          >
            {hasManagement && (
              <h2 className="text-base font-semibold">
                Personal participation
              </h2>
            )}
            <div className="max-w-2xl">
              <ParticipationStatus />
            </div>
          </section>
        </>
      )}
    </main>
  )
}
