"use client"

import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { useState } from "react"
import Link from "next/link"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays } from "lucide-react"
import { ProfileSection } from "@/components/profile-section"
import { ListEmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { Skeleton } from "@/components/ui/skeleton"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Table,
  TableFrame,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useDebouncedSearch } from "@/features/catalog-management/hooks/use-catalog"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { PaginatedApiResponse } from "@/lib/api/types"

type Experience = {
  event_id: string
  title: string
  start_at: string | null
  timezone_name: string
  event_status: string
  registration_status: string | null
  attendance_status: string | null
  attendance_review_required: boolean
  contribution_status: string | null
  event_creator: boolean
  hours_status: string | null
  verified_hours: string | null
}

function readable(value: string) {
  const label = value.replaceAll("_", " ").toLowerCase()
  return label.charAt(0).toUpperCase() + label.slice(1)
}

export function EventExperience({
  kind,
  userId,
}: {
  kind: "volunteers" | "coordinators"
  userId: string
}) {
  const access = usePermissions()
  const account = useCurrentUser().data?.id
  const [tab, setTab] = useState<"participated" | "coordinated">("participated")
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(1)
  const debounced = useDebouncedSearch(search.trim())
  const query = useQuery({
    queryKey: [
      "portfolio-event-experience",
      account,
      kind,
      userId,
      tab,
      debounced,
      page,
    ],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        kind: tab,
        page: String(page),
        page_size: "10",
        search: debounced,
      })
      return authenticatedApiRequest<PaginatedApiResponse<Experience>>(
        `/api/v1/admin/${kind}/${encodeURIComponent(userId)}/event-experience?${params}`,
        { signal }
      )
    },
    enabled: Boolean(account && access.can("hours.read_others")),
    retry: false,
  })
  if (!access.can("hours.read_others")) return null
  return (
    <ProfileSection
      title="Event experience"
      icon={CalendarDays}
      description={
        access.can("events.manage_all")
          ? "Registrations, event creators and coordinator contributions recorded in VMIS."
          : "Shows events you manage. Other event experience may not be visible."
      }
    >
      <div className="space-y-4">
        <Tabs
          value={tab}
          onValueChange={(value) => {
            if (value === "participated" || value === "coordinated") {
              setTab(value)
              setPage(1)
            }
          }}
        >
          <TabsList>
            <TabsTrigger value="participated">Participated</TabsTrigger>
            <TabsTrigger value="coordinated">Coordinated</TabsTrigger>
          </TabsList>
        </Tabs>
        <ListToolbar
          onRefresh={() => void query.refetch()}
          refreshing={query.isFetching}
          primaryControl={
            <SearchField
              label="Search event experience"
              maxLength={200}
              value={search}
              onChange={(next) => {
                setSearch(next)
                setPage(1)
              }}
            />
          }
        />
        {query.isPending || search.trim() !== debounced ? (
          <Skeleton className="h-32 w-full" />
        ) : query.isError ? (
          <div role="alert" className="space-y-3 text-sm text-muted-foreground">
            <p>Could not load event experience.</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : query.data?.data.length ? (
          <TableFrame className="bg-transparent">
            <Table responsive className="min-w-[600px]">
              <TableHeader>
                <TableRow>
                  <TableHead>Event</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead>
                    {tab === "participated" ? "Participation" : "Contribution"}
                  </TableHead>
                  <TableHead className="text-right">Verified hours</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.data.map((item) => {
                  const status =
                    tab === "coordinated"
                      ? item.contribution_status
                        ? readable(item.contribution_status)
                        : "Event creator"
                      : item.registration_status === "CANCELLED"
                        ? "Registration cancelled"
                        : item.attendance_review_required
                          ? "Attendance needs review"
                          : item.attendance_status === "PRESENT"
                            ? "Attended"
                            : item.attendance_status === "ABSENT"
                              ? "Absent"
                              : "Registered"
                  return (
                    <TableRow key={item.event_id}>
                      <TableCell
                        mobile="title"
                        className="max-w-xs font-medium whitespace-normal"
                      >
                        {access.can("events.read") ? (
                          <Link
                            className="hover:text-primary-text"
                            href={`/dashboard/events/${item.event_id}`}
                          >
                            {item.title}
                          </Link>
                        ) : (
                          item.title
                        )}
                        <span className="mt-1 block text-xs font-normal text-muted-foreground">
                          {readable(item.event_status)}
                          {tab === "coordinated" &&
                          item.event_creator &&
                          item.contribution_status
                            ? " · Event creator"
                            : ""}
                        </span>
                      </TableCell>
                      <TableCell mobileLabel="Date">
                        {item.start_at
                          ? new Intl.DateTimeFormat(undefined, {
                              dateStyle: "medium",
                              timeZone: item.timezone_name || "Asia/Thimphu",
                            }).format(new Date(item.start_at))
                          : "—"}
                      </TableCell>
                      <TableCell
                        mobileLabel={
                          tab === "participated"
                            ? "Participation"
                            : "Contribution"
                        }
                      >
                        <StatusBadge>{status}</StatusBadge>
                        {tab === "participated" &&
                          item.hours_status &&
                          item.hours_status !== "VERIFIED" && (
                            <span className="mt-1 block text-xs text-muted-foreground">
                              Hours: {readable(item.hours_status)}
                            </span>
                          )}
                      </TableCell>
                      <TableCell
                        mobileLabel="Verified hours"
                        className="text-right tabular-nums"
                      >
                        {item.verified_hours === null
                          ? "—"
                          : Number(item.verified_hours).toLocaleString()}
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
            <DataTablePagination
              page={query.data.meta.page}
              pageSize={query.data.meta.page_size}
              totalItems={query.data.meta.total_items}
              onPageChange={setPage}
            />
          </TableFrame>
        ) : (
          <ListEmptyState
            title={search ? "No matching events" : "No event experience found"}
            description={
              search
                ? "Try a different search."
                : "No records are available in this view."
            }
            filtered={Boolean(search)}
            onReset={() => setSearch("")}
          />
        )}
      </div>
    </ProfileSection>
  )
}
