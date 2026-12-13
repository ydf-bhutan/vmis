"use client"
import Link from "next/link"
import { useState } from "react"
import { BadgeCheck, Plus, Trophy } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ListToolbar } from "@/components/list-toolbar"
import { ToolbarFilter } from "@/components/toolbar-filter"
import { PageTitle } from "@/components/page-title"
import { ListEmptyState } from "@/components/empty-state"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import { ReviewRecordLink } from "@/features/management/components/review-record-link"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import {
  SearchField,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  ManagementPagination,
  Person,
} from "@/features/management/components/workflow-ui"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { formatDate } from "@/features/management/lib/workflow"
import { listRecords, workspacePath, type RecordKind } from "../api"

export function PortfolioRecordsPage({ staff = false }: { staff?: boolean }) {
  return (
    <PermissionGate
      permissions={
        staff
          ? ["portfolio_records.read_all", "portfolio_records.read_scoped"]
          : ["profile.read"]
      }
      mode="any"
    >
      <RecordsList staff={staff} />
    </PermissionGate>
  )
}
function RecordsList({ staff }: { staff: boolean }) {
  const access = usePermissions()
  const [kind, setKind] = useState<RecordKind>("SKILL"),
    [status, setStatus] = useState(staff ? "PENDING" : ""),
    [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: [
      "portfolio-records",
      staff ? "staff" : "owner",
      kind,
      status,
      term,
      page,
    ],
    queryFn: ({ signal }) =>
      listRecords(
        staff,
        { kind, status, search: term, page, page_size: 20 },
        signal
      ),
  })
  const filtered = Boolean(search.trim() || status || page > 1)
  const empty = query.isSuccess && !query.data.data.length
  const canCreate =
    !staff && access.can("profile.update") && access.can("files.upload")
  const add = canCreate ? (
    <Button
      nativeButton={false}
      render={<Link href={`${workspacePath(false)}/new?kind=${kind}`} />}
    >
      <Plus /> Add {kind === "SKILL" ? "skill" : "achievement"}
    </Button>
  ) : undefined
  function reset() {
    setStatus("")
    setSearch("")
    setPage(1)
  }
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 space-y-6 p-5 sm:p-7 lg:p-8">
      <div>
        <PageTitle icon={staff ? BadgeCheck : Trophy}>
          {staff ? "Skills & achievements review" : "My skills & achievements"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          {staff
            ? "Review evidence and help members build a verified profile."
            : "Manage your skills, achievements, evidence and review feedback."}
        </p>
      </div>
      <Tabs
        value={kind}
        onValueChange={(v) => {
          setKind(v as RecordKind)
          setPage(1)
        }}
      >
        <TabsList>
          <TabsTrigger value="SKILL">Skills</TabsTrigger>
          <TabsTrigger value="ACHIEVEMENT">Achievements</TabsTrigger>
        </TabsList>
      </Tabs>
      <ListToolbar actions={empty && !filtered ? undefined : add}>
        <SearchField
          label={kind === "SKILL" ? "Search skills" : "Search achievements"}
          value={search}
          onChange={(v) => {
            setSearch(v)
            setPage(1)
          }}
        />
        <ToolbarFilter
          label="Status"
          value={status || "all"}
          onChange={(v) => {
            setStatus(v === "all" ? "" : v)
            setPage(1)
          }}
          options={[
            { value: "all", label: "All statuses" },
            { value: "PENDING", label: "Awaiting review" },
            { value: "REVISION_REQUIRED", label: "Changes requested" },
            { value: "APPROVED", label: "Approved" },
            { value: "PUBLISHED", label: "Added without review" },
            { value: "REJECTED", label: "Rejected" },
            { value: "WITHDRAWN", label: "Withdrawn" },
          ]}
        />
      </ListToolbar>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {empty ? (
          <ListEmptyState
            filtered={filtered}
            onReset={reset}
            icon={kind === "SKILL" ? BadgeCheck : Trophy}
            title={
              staff
                ? "No submissions to review"
                : kind === "SKILL"
                  ? "Add your first skill"
                  : "Add your first achievement"
            }
            description={
              staff
                ? "Submissions you can review will appear here."
                : kind === "SKILL"
                  ? "Choose an administrator-listed skill and attach supporting evidence. Any required verification follows your current programme settings."
                  : "Share a certificate or award in a category, with evidence and any required verification."
            }
            createAction={add}
          />
        ) : (
          <RecordsTable
            headers={[
              staff ? "Applicant" : kind === "SKILL" ? "Skill" : "Achievement",
              ...(staff ? [kind === "SKILL" ? "Skill" : "Achievement"] : []),
              ...(kind === "ACHIEVEMENT" ? ["Category"] : []),
              "Submitted",
              "Status",
              "Actions",
            ]}
            footer={
              <ManagementPagination
                page={page}
                pageSize={20}
                totalItems={query.data?.meta.total_items ?? 0}
                onPageChange={setPage}
              />
            }
          >
            {query.data?.data.map((row) => (
              <TableRow key={row.id}>
                <TableCell>
                  <Link
                    href={`${workspacePath(staff)}/${row.id}`}
                    className="font-medium no-underline hover:no-underline"
                  >
                    {staff ? (
                      <Person
                        name={row.applicant_name}
                        email={row.applicant_email ?? undefined}
                        avatar={
                          <ReviewAvatar
                            name={row.applicant_name}
                            fileId={row.applicant_avatar_file_id}
                            path={`/api/v1/portfolio-records/${encodeURIComponent(row.id)}/avatar-url`}
                            className="size-9 shrink-0"
                          />
                        }
                      />
                    ) : (
                      row.title
                    )}
                  </Link>
                </TableCell>
                {staff && <TableCell>{row.title}</TableCell>}
                {kind === "ACHIEVEMENT" && (
                  <TableCell>{row.category_name}</TableCell>
                )}
                <TableCell className="whitespace-nowrap">
                  {formatDate(row.submitted_at)}
                </TableCell>
                <TableCell>
                  <WorkflowStatus status={row.status} />
                </TableCell>
                <TableCell>
                  <ReviewRecordLink
                    href={`${workspacePath(staff)}/${row.id}`}
                    name={row.title}
                  />
                </TableCell>
              </TableRow>
            ))}
          </RecordsTable>
        )}
      </QueryState>
    </main>
  )
}
