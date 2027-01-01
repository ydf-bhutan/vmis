"use client"

import Link from "next/link"
import { useEffect, useState } from "react"
import { usePathname } from "next/navigation"
import { useQuery } from "@tanstack/react-query"
import { ClipboardList } from "lucide-react"
import { VimoMark } from "@/features/assistant/components/vimo-mark"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useOptionalAssistantSession } from "@/features/assistant/components/assistant-session"
import {
  canViewProgrammeReports,
  reportingRole,
} from "@/features/dashboard/lib/navigation"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { activityContext } from "../components/ask-vimo-report"
import { ProgrammeAnalyticsPanel } from "../components/programme-analytics-panel"
import { ProgrammePreparation } from "../components/programme-preparation"
import {
  defaultReportFilters,
  ReportFiltersBar,
} from "../components/report-filters"
import {
  programmeAnalytics,
  type EventOrder,
  type ProgrammeAnalytics,
} from "../programme-api"

export function ProgrammeOverviewPage() {
  return (
    <PermissionGate permissions="reports.read">
      <Overview />
    </PermissionGate>
  )
}

function Overview() {
  const user = useCurrentUser()
  const roles = new Set(user.data?.role_codes)
  const role = reportingRole(roles)
  const access = usePermissions()
  const canView = canViewProgrammeReports(roles, new Set(access.permissions))
  const session = useOptionalAssistantSession()
  const pathname = usePathname()
  const [tab, setTab] = useState("overview")
  const [filters, setFilters] = useState(defaultReportFilters)
  const [initialOptions, setInitialOptions] =
    useState<ProgrammeAnalytics["options"]>()
  const [page, setPage] = useState(1)
  const [order, setOrder] = useState<EventOrder>("recent")
  const query = useQuery<ProgrammeAnalytics>({
    queryKey: [
      "reports",
      user.data?.id,
      "programme-analytics",
      filters,
      page,
      order,
    ],
    enabled: Boolean(user.data?.id && canView),
    placeholderData: (previous, query) =>
      query?.queryKey[1] === user.data?.id && query?.queryKey[3] === filters
        ? previous
        : undefined,
    queryFn: ({ signal }) => programmeAnalytics(filters, page, signal, order),
  })
  const setPageReportContext = session?.setPageReportContext
  useEffect(() => {
    if (!setPageReportContext || !role || tab !== "overview") return
    setPageReportContext({ pathname, context: activityContext(filters) })
    return () => setPageReportContext(null)
  }, [filters, pathname, role, setPageReportContext, tab])
  const hasInbox = access.can(
    [
      "reports.submit_cluster",
      "reports.submit_district",
      "reports.receive_district",
      "reports.receive_all",
    ],
    "any"
  )
  if (!canView && user.data)
    return (
      <p className="p-6 text-sm text-muted-foreground">
        Programme reports are available to administrators, coordinators, and
        people who can view all volunteers and events.
      </p>
    )
  if (!initialOptions && query.data?.options) {
    const available = query.data.options
    setInitialOptions(available)
    if (
      role === "CLUSTER_COORDINATOR" &&
      available.organizations.length === 1
    ) {
      setFilters({ ...filters, organization_id: available.organizations[0].id })
    }
    if (role === "DZONGKHAG_COORDINATOR" && available.dzongkhags.length === 1) {
      setFilters({ ...filters, dzongkhag_id: available.dzongkhags[0].id })
    }
  }
  const options = query.data?.options ?? initialOptions
  const resetScope = {
    organization_id:
      role === "CLUSTER_COORDINATOR" && options?.organizations.length === 1
        ? options.organizations[0].id
        : "",
    dzongkhag_id:
      role === "DZONGKHAG_COORDINATOR" && options?.dzongkhags.length === 1
        ? options.dzongkhags[0].id
        : "",
  }
  return (
    <main className="mx-auto w-full max-w-[1500px] space-y-6 p-5 sm:p-7 lg:p-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <PageTitle icon={ClipboardList}>Programme reports</PageTitle>
          <p className="text-sm text-muted-foreground">
            {role === "ADMIN" || !role
              ? "Review programme activity across VMIS."
              : role === "DZONGKHAG_COORDINATOR"
                ? "Review programme activity in your assigned Dzongkhags and Organizations / Institutions."
                : "Review programme activity in your assigned Organizations / Institutions."}
          </p>
        </div>
        {hasInbox && (
          <Button
            nativeButton={false}
            render={<Link href="/dashboard/reports/documents" />}
          >
            Report submissions
          </Button>
        )}
      </header>
      <Tabs value={tab} onValueChange={setTab} className="gap-4">
        <TabsList aria-label="Programme reports">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          {role && <TabsTrigger value="prepare">Prepare a report</TabsTrigger>}
        </TabsList>
        <TabsContent value="overview" className="min-w-0 space-y-5">
          <ReportFiltersBar
            onRefresh={() => void query.refetch()}
            refreshing={query.isFetching}
            filters={filters}
            options={options}
            resetScope={resetScope}
            onChange={(value) => {
              setFilters(value)
              setPage(1)
            }}
            showDzongkhag={role !== "CLUSTER_COORDINATOR"}
            showVolunteerStatus={false}
            scopeOnly
            showEventType
            actions={
              session &&
              role &&
              access.can("assistant.reporting.use") && (
                <Button
                  variant="outline"
                  onClick={() => {
                    session.setReportContext({
                      pathname,
                      context: activityContext(filters),
                    })
                    session.setPrompt(
                      "Which events had high demand but low turnout in the selected period, and what should we check before running them again? Cite the events and their figures."
                    )
                    session.setOpenAssistant(true)
                  }}
                >
                  <VimoMark /> Analyze with Vimo
                </Button>
              )
            }
          />
          {query.isPending ? (
            <Skeleton className="h-48" />
          ) : query.isError ? (
            <div role="alert" className="space-y-2 text-sm">
              <p>{query.error.message || "Could not load reporting data."}</p>
              <Button variant="outline" onClick={() => void query.refetch()}>
                Try again
              </Button>
            </div>
          ) : (
            <div aria-busy={query.isFetching}>
              <ProgrammeAnalyticsPanel
                data={query.data}
                page={page}
                onPage={setPage}
                order={order}
                onOrder={(value) => {
                  setOrder(value)
                  setPage(1)
                }}
                dateFrom={filters.date_from}
                dateTo={filters.date_to}
              />
            </div>
          )}
        </TabsContent>
        <TabsContent value="prepare" className="min-w-0">
          {role && options && user.data ? (
            <ProgrammePreparation
              account={user.data.id}
              initial={filters}
              options={options}
              admin={roles.has("ADMIN")}
              cluster={roles.has("CLUSTER_COORDINATOR")}
              district={roles.has("DZONGKHAG_COORDINATOR")}
            />
          ) : query.isError ? (
            <Button variant="outline" onClick={() => void query.refetch()}>
              Retry loading report options
            </Button>
          ) : (
            <Skeleton className="h-28" />
          )}
        </TabsContent>
      </Tabs>
    </main>
  )
}
