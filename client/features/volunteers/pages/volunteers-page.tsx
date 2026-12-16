"use client"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { PortfolioContent } from "@/features/portfolios/components/portfolio-content"
import { usePortfolio } from "@/features/portfolios/hooks"
import { ArrowLeft, HeartHandshake } from "lucide-react"
import { useRecordRoute } from "@/features/management/hooks/use-record-route"
import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { SkillPicker } from "@/features/portfolio-records/components/skill-picker"
import { QualificationPicker } from "@/features/portfolios/components/qualification-picker"
import {
  ageRangeError,
  hoursRangeError,
} from "@/features/volunteers/lib/person-filter-ranges"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { useVolunteers } from "../hooks/use-volunteers"
import { OrganizationChoice } from "@/features/management/components/management-selectors"
import { VolunteerLocationChoice } from "@/features/volunteers/components/volunteer-location-choice"
import { useCountryOptions } from "@/features/locations/hooks/use-public-locations"
import { accountStatusFilterOptions } from "@/features/management/lib/workflow"
import type { LocationSummary } from "@/features/locations/types"
import {
  ManagementPage,
  FilterBar,
  ManagementPagination as DataTablePagination,
  SearchField,
  Choice,
  QueryState,
  RecordsTable,
  TableRow,
  TableCell,
  WorkflowStatus,
  ActionMenu,
  Person,
} from "@/features/management/components/workflow-ui"
import type { ConsentMode } from "@/features/management/lib/workflow"
import {
  shortlistListRoute,
  shortlistPermissions,
} from "@/features/volunteer-shortlisting/lib/routes"
import { VolunteerShortlists } from "@/features/volunteer-shortlisting/pages/shortlisting-page"

export function VolunteersPage({
  organizationId,
  organizationName,
  showShortlists = false,
}: {
  organizationId?: string
  organizationName?: string
  showShortlists?: boolean
} = {}) {
  return (
    <PermissionGate permissions={shortlistPermissions} mode="any">
      <VolunteersWorkspace
        organizationId={organizationId}
        organizationName={organizationName}
        showShortlists={showShortlists}
      />
    </PermissionGate>
  )
}
function VolunteersWorkspace({
  organizationId,
  organizationName,
  showShortlists,
}: {
  organizationId?: string
  organizationName?: string
  showShortlists: boolean
}) {
  const access = usePermissions()
  const mode: ConsentMode = access.can("volunteers.read_all")
    ? "admin"
    : "coordinator"
  const [selected] = useRecordRoute("/dashboard/volunteers")
  const router = useRouter()
  const params = new URLSearchParams()
  if (organizationId) params.set("organization_id", organizationId)
  if (organizationId && organizationName)
    params.set("organization_name", organizationName)
  const suffix = params.size ? `?${params}` : ""
  function setSelected(id: string) {
    router.push(
      `/dashboard/volunteers${id ? `/${encodeURIComponent(id)}` : ""}${suffix}`
    )
  }
  if (selected)
    return (
      <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
        <VolunteerDetails
          mode={mode}
          id={selected}
          onClose={() => setSelected("")}
        />
      </main>
    )
  const directory = (
    <VolunteerDirectory
      mode={mode}
      organizationId={organizationId}
      membershipUrl={
        organizationId && access.can("organizations.memberships.read_scoped")
          ? `/dashboard/organization-memberships?${params}`
          : undefined
      }
      onViewProfile={setSelected}
    />
  )
  return (
    <ManagementPage
      title="Volunteers"
      description={
        organizationId
          ? `Active volunteer members of ${organizationName || "this Organization / Institution"}.`
          : "Browse volunteer profiles and manage your saved shortlists."
      }
    >
      {organizationId ? (
        directory
      ) : (
        <Tabs
          value={showShortlists ? "shortlists" : "directory"}
          onValueChange={(tab) => {
            router.push(
              tab === "shortlists"
                ? shortlistListRoute
                : "/dashboard/volunteers",
              { scroll: false }
            )
          }}
        >
          <TabsList aria-label="Volunteers">
            <TabsTrigger value="directory">Directory</TabsTrigger>
            <TabsTrigger value="shortlists">Shortlists</TabsTrigger>
          </TabsList>
          <TabsContent value="directory" className="mt-4 min-w-0">
            {directory}
          </TabsContent>
          <TabsContent value="shortlists" className="mt-4 min-w-0">
            <VolunteerShortlists />
          </TabsContent>
        </Tabs>
      )}
    </ManagementPage>
  )
}

function VolunteerDirectory({
  mode,
  organizationId,
  membershipUrl,
  onViewProfile,
}: {
  mode: ConsentMode
  organizationId?: string
  membershipUrl?: string
  onViewProfile: (id: string) => void
}) {
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(1)
  const [accountStatus, setAccountStatus] = useState("all")
  const [qualification, setQualification] = useState({ id: "", name: "" })
  const [skill, setSkill] = useState({ id: "", name: "" })
  const [minAge, setMinAge] = useState("")
  const [maxAge, setMaxAge] = useState("")
  const [minHours, setMinHours] = useState("")
  const [maxHours, setMaxHours] = useState("")
  const [organization, setOrganization] = useState<{
    id: string
    name: string
  } | null>(null)
  const [countryChoice, setCountryChoice] = useState<string | null>(null)
  const [location, setLocation] = useState<LocationSummary | null>(null)
  const countries = useCountryOptions(false)
  const country =
    countryChoice ?? countries.data?.find((item) => item.is_bhutan)?.id ?? ""
  const access = usePermissions()
  const canSkills = access.can("skills.read")
  const canHours = access.can("hours.read")
  const canFilterOrganization =
    !organizationId &&
    access.can(["organizations.read", "organizations.read_scoped"], "any")
  const currentUser = useCurrentUser()
  const term = useDebouncedValue(search.trim())
  const minAgeTerm = useDebouncedValue(minAge)
  const maxAgeTerm = useDebouncedValue(maxAge)
  const minHoursTerm = useDebouncedValue(minHours)
  const maxHoursTerm = useDebouncedValue(maxHours)
  const ageError = ageRangeError(minAge, maxAge)
  const hoursError = hoursRangeError(minHours, maxHours)
  const filtersSettling =
    search.trim() !== term ||
    minAge !== minAgeTerm ||
    maxAge !== maxAgeTerm ||
    minHours !== minHoursTerm ||
    maxHours !== maxHoursTerm ||
    !!ageError ||
    !!hoursError
  const query = useVolunteers(
    mode,
    {
      search: term,
      page,
      page_size: 20,
      organization_id: organizationId ?? organization?.id,
      account_status: accountStatus === "all" ? undefined : accountStatus,
      country_id: country || undefined,
      location_id: location?.id,
      qualification_id: qualification.id || undefined,
      skill_id: canSkills ? skill.id || undefined : undefined,
      min_age: minAgeTerm || undefined,
      max_age: maxAgeTerm || undefined,
      min_hours: canHours ? minHoursTerm || undefined : undefined,
      max_hours: canHours ? maxHoursTerm || undefined : undefined,
    },
    (countryChoice !== null || !countries.isPending) && !filtersSettling
  )
  const activeCount = [
    search.trim(),
    accountStatus !== "all",
    organization?.id,
    country,
    location?.id,
    qualification.id,
    canSkills && skill.id,
    minAge,
    maxAge,
    canHours && minHours,
    canHours && maxHours,
  ].filter(Boolean).length
  const hasFilters = Boolean(activeCount || page > 1)
  function clearFilters() {
    setSearch("")
    setAccountStatus("all")
    setOrganization(null)
    setCountryChoice("")
    setLocation(null)
    setQualification({ id: "", name: "" })
    setSkill({ id: "", name: "" })
    setMinAge("")
    setMaxAge("")
    setMinHours("")
    setMaxHours("")
    setPage(1)
  }
  return (
    <>
      <FilterBar
        activeCount={activeCount}
        onClear={clearFilters}
        onRefresh={() => {
          if (!filtersSettling) void query.refetch()
        }}
        refreshing={query.isFetching || filtersSettling}
        advanced={
          <>
            <div className="grid min-w-0 gap-4 sm:grid-cols-2 lg:col-span-2 xl:grid-cols-3">
              {canFilterOrganization && (
                <OrganizationChoice
                  searchInDropdown
                  value={organization}
                  onChange={(next) => {
                    setOrganization(next)
                    setPage(1)
                  }}
                />
              )}
              <div className="min-w-0 space-y-2">
                <Label htmlFor="volunteer-country">Current country</Label>
                <Select
                  value={country || "__all__"}
                  onValueChange={(next) => {
                    setCountryChoice(next === "__all__" ? "" : (next ?? ""))
                    setLocation(null)
                    setPage(1)
                  }}
                >
                  <SelectTrigger
                    id="volunteer-country"
                    className="w-full min-w-0 bg-card"
                    disabled={countries.isPending || countries.isError}
                  >
                    <SelectValue>
                      {country
                        ? (countries.data?.find((item) => item.id === country)
                            ?.name ?? "Select a country")
                        : "All countries"}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent
                    searchable
                    className="max-w-[calc(100vw-2rem)]"
                  >
                    {[
                      { id: "__all__", name: "All countries" },
                      ...(countries.data ?? []),
                    ].map((item) => (
                      <SelectItem
                        key={item.id}
                        value={item.id}
                        className="[&>span]:min-w-0 [&>span]:shrink [&>span]:break-words [&>span]:whitespace-normal"
                      >
                        {item.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <VolunteerLocationChoice
                countryId={country}
                value={location}
                onChange={(next) => {
                  setLocation(next)
                  setPage(1)
                }}
              />
              <QualificationPicker
                filter
                value={qualification.id}
                valueName={qualification.name}
                onChange={(id, name) => {
                  setQualification({ id, name })
                  setPage(1)
                }}
              />
              {canSkills && (
                <SkillPicker
                  catalog
                  optional
                  value={skill.id}
                  name={skill.name}
                  onChange={(id, name) => {
                    setSkill({ id, name })
                    setPage(1)
                  }}
                />
              )}
              <fieldset className="min-w-0 space-y-2">
                <legend className="mb-2 text-sm font-medium">Age</legend>
                <div className="grid grid-cols-2 gap-3">
                  <Input
                    aria-label="Minimum age"
                    type="number"
                    min="0"
                    max="120"
                    step="1"
                    placeholder="Minimum age"
                    value={minAge}
                    aria-invalid={!!ageError}
                    aria-describedby={
                      ageError ? "directory-age-error" : undefined
                    }
                    onChange={(event) => {
                      setMinAge(event.target.value)
                      setPage(1)
                    }}
                  />
                  <Input
                    aria-label="Maximum age"
                    type="number"
                    min="0"
                    max="120"
                    step="1"
                    placeholder="Maximum age"
                    value={maxAge}
                    aria-invalid={!!ageError}
                    aria-describedby={
                      ageError ? "directory-age-error" : undefined
                    }
                    onChange={(event) => {
                      setMaxAge(event.target.value)
                      setPage(1)
                    }}
                  />
                </div>
              </fieldset>
              {canHours && (
                <fieldset className="min-w-0 space-y-2">
                  <legend className="mb-2 text-sm font-medium">
                    Verified participation hours
                  </legend>
                  <div className="grid grid-cols-2 gap-3">
                    <Input
                      aria-label="Minimum hours"
                      type="number"
                      min="0"
                      max="1000000"
                      step="0.01"
                      placeholder="Minimum hours"
                      value={minHours}
                      aria-invalid={!!hoursError}
                      aria-describedby={
                        hoursError ? "directory-hours-error" : undefined
                      }
                      onChange={(event) => {
                        setMinHours(event.target.value)
                        setPage(1)
                      }}
                    />
                    <Input
                      aria-label="Maximum hours"
                      type="number"
                      min="0"
                      max="1000000"
                      step="0.01"
                      placeholder="Maximum hours"
                      value={maxHours}
                      aria-invalid={!!hoursError}
                      aria-describedby={
                        hoursError ? "directory-hours-error" : undefined
                      }
                      onChange={(event) => {
                        setMaxHours(event.target.value)
                        setPage(1)
                      }}
                    />
                  </div>
                </fieldset>
              )}
            </div>
          </>
        }
        action={
          membershipUrl ? (
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href={membershipUrl} />}
            >
              Manage memberships and requests
            </Button>
          ) : undefined
        }
        primaryControl={
          <SearchField
            label="Search volunteers"
            value={search}
            onChange={(next) => {
              setSearch(next)
              setPage(1)
            }}
          />
        }
      >
        <Choice
          label="Account status"
          value={accountStatus}
          options={accountStatusFilterOptions}
          onChange={(next) => {
            setAccountStatus(next)
            setPage(1)
          }}
        />
      </FilterBar>
      {ageError && (
        <p
          id="directory-age-error"
          role="alert"
          className="mb-4 text-sm text-destructive"
        >
          {ageError} Open Filters to update the age range.
        </p>
      )}
      {hoursError && (
        <p
          id="directory-hours-error"
          role="alert"
          className="mb-4 text-sm text-destructive"
        >
          {hoursError} Open Filters to update the hours range.
        </p>
      )}
      {countries.isError && countryChoice === null && (
        <div
          role="alert"
          className="mb-4 flex flex-wrap items-center gap-3 text-sm text-muted-foreground"
        >
          <span>Could not load countries. Showing all countries.</span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void countries.refetch()}
          >
            Retry
          </Button>
        </div>
      )}
      {!ageError && !hoursError && (
        <QueryState
          emptyIcon={HeartHandshake}
          emptyTitle={hasFilters ? "No matching records" : "No volunteers yet"}
          emptyMessage={
            hasFilters
              ? "No volunteers match the selected filters."
              : "Volunteer profiles will appear here when they are available."
          }
          emptyAction={
            hasFilters ? (
              <Button variant="outline" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null
          }
          error={query.error}
          retry={() => void query.refetch()}
          empty={
            !query.isPending && !filtersSettling && !query.data?.data.length
          }
        >
          <RecordsTable
            loading={query.isPending || filtersSettling}
            headers={[
              "Volunteer",
              "Username",
              ...(canHours
                ? ["Verified volunteer hours", "Verified coordinator hours"]
                : []),
              "Account status",
              "Actions",
            ]}
            footer={
              <DataTablePagination
                page={page}
                pageSize={20}
                totalItems={query.data?.meta.total_items ?? 0}
                onPageChange={setPage}
              />
            }
          >
            {query.data?.data.map((row) => (
              <TableRow key={row.user_id}>
                <TableCell>
                  <div className="flex min-w-0 flex-wrap items-center gap-2">
                    <Person
                      avatar={
                        <ReviewAvatar
                          name={
                            [row.first_name, row.last_name]
                              .filter(Boolean)
                              .join(" ") ||
                            row.full_name ||
                            row.username
                          }
                          fileId={row.avatar_file_id}
                          path={`/api/v1/${mode}/volunteers/${encodeURIComponent(row.user_id)}/avatar-url`}
                        />
                      }
                      name={
                        [row.first_name, row.last_name]
                          .filter(Boolean)
                          .join(" ") ||
                        row.full_name ||
                        row.username
                      }
                    />
                    {currentUser.data?.id === row.user_id && (
                      <Badge variant="secondary">You</Badge>
                    )}
                  </div>
                </TableCell>
                <TableCell>{row.username}</TableCell>
                {canHours && (
                  <>
                    <TableCell>
                      {row.verified_volunteer_hours == null
                        ? "Unavailable"
                        : `${Number(row.verified_volunteer_hours).toLocaleString()} h`}
                    </TableCell>
                    <TableCell>
                      {row.verified_coordinator_hours == null
                        ? "Unavailable"
                        : `${Number(row.verified_coordinator_hours).toLocaleString()} h`}
                    </TableCell>
                  </>
                )}
                <TableCell>
                  <WorkflowStatus status={row.account_status} />
                </TableCell>
                <TableCell>
                  <ActionMenu
                    name={row.username}
                    actions={[
                      {
                        label: "View Profile",
                        run: () => onViewProfile(row.user_id),
                      },
                    ]}
                  />
                </TableCell>
              </TableRow>
            ))}
          </RecordsTable>
        </QueryState>
      )}
    </>
  )
}

function VolunteerDetails({
  mode,
  id,
  onClose,
}: {
  mode: ConsentMode
  id: string
  onClose: () => void
}) {
  const access = usePermissions(),
    query = usePortfolio({ kind: "volunteers", userId: id }),
    row = query.data
  return (
    <section className="space-y-6" aria-label="Volunteer portfolio">
      <Button variant="outline" onClick={onClose}>
        <ArrowLeft /> Back
      </Button>
      <QueryState
        loading={query.isPending}
        error={query.error}
        retry={() => void query.refetch()}
      >
        {row && (
          <PortfolioContent
            data={row}
            staffKind="volunteers"
            avatarPath={`/api/v1/${mode}/volunteers/${encodeURIComponent(id)}/avatar-url`}
            showBlockingReasons
            participationAction={
              access.can(
                [
                  "volunteers.consents.read_all",
                  "volunteers.consents.read_scoped",
                ],
                "any"
              ) ? (
                <Button
                  variant="outline"
                  nativeButton={false}
                  role="link"
                  render={
                    <Link
                      href={`/dashboard/volunteer-consents?volunteer_search=${encodeURIComponent(row.account.username)}`}
                    />
                  }
                >
                  View Consent
                </Button>
              ) : undefined
            }
          />
        )}
      </QueryState>
    </section>
  )
}
