"use client"

import { useId, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { eventKeys } from "@/features/events/api/events-api"
import { ChevronDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { StatusBadge } from "@/components/ui/status-badge"
import { Textarea } from "@/components/ui/textarea"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  assignContributor,
  getEventCoordinatorOptions,
  type EventCoordinatorOption,
  decideContribution,
  listContributions,
  submitContribution,
  type ContributionDecision,
  type ContributionInterval,
  type ContributionStatus,
  type CoordinatorContribution,
} from "../api"

const pageSize = 20
const statusLabel: Record<ContributionStatus, string> = {
  ASSIGNED: "Awaiting submission",
  PENDING: "In review",
  VERIFIED: "Verified",
  CHANGES_REQUESTED: "Changes requested",
  REJECTED: "Rejected",
}
const dateTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
})

function localDateTime(value: string) {
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16)
}

function MutationError({ error }: { error: Error | null }) {
  return (
    error && (
      <p role="alert" className="text-sm text-destructive">
        {error.message}
      </p>
    )
  )
}

function SubmissionForm({
  item,
  refresh,
}: {
  item: CoordinatorContribution
  refresh: () => Promise<void>
}) {
  const id = useId()
  const [description, setDescription] = useState(item.description ?? "")
  const [intervals, setIntervals] = useState<ContributionInterval[]>(
    item.intervals.length
      ? item.intervals.map(({ start, end }) => ({
          start: localDateTime(start),
          end: localDateTime(end),
        }))
      : [{ start: "", end: "" }]
  )
  const mutation = useMutation({
    mutationFn: () =>
      submitContribution(
        item.event_id,
        item.version,
        description,
        intervals.map(({ start, end }) => ({
          start: new Date(start).toISOString(),
          end: new Date(end).toISOString(),
        }))
      ),
    onSuccess: refresh,
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (event.currentTarget.reportValidity()) mutation.mutate()
  }
  return (
    <form onSubmit={submit} className="space-y-4 border-t pt-4">
      <div className="space-y-2">
        <Label htmlFor={`${id}-description`}>What did you do?</Label>
        <Textarea
          id={`${id}-description`}
          required
          maxLength={2000}
          placeholder="Describe your preparation, facilitation, or other work."
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </div>
      <p className="text-sm text-muted-foreground">
        Enter the actual time you contributed in{" "}
        {Intl.DateTimeFormat().resolvedOptions().timeZone}.
      </p>
      {intervals.map((interval, index) => (
        <div
          key={index}
          className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]"
        >
          {(["start", "end"] as const).map((field) => (
            <div key={field} className="min-w-0 space-y-2">
              <Label htmlFor={`${id}-${field}-${index}`}>
                {field === "start" ? "Start" : "End"}{" "}
                {intervals.length > 1 && index + 1}
              </Label>
              <Input
                id={`${id}-${field}-${index}`}
                type="datetime-local"
                required
                value={interval[field]}
                onChange={(event) =>
                  setIntervals((current) =>
                    current.map((window, position) =>
                      position === index
                        ? { ...window, [field]: event.target.value }
                        : window
                    )
                  )
                }
              />
            </div>
          ))}
          {intervals.length > 1 && (
            <Button
              type="button"
              variant="ghost"
              onClick={() =>
                setIntervals((current) =>
                  current.filter((_, position) => position !== index)
                )
              }
            >
              Remove
            </Button>
          )}
        </div>
      ))}
      <MutationError error={mutation.error} />
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          disabled={intervals.length >= 20}
          onClick={() =>
            setIntervals((current) => [...current, { start: "", end: "" }])
          }
        >
          Add time range
        </Button>
        <Button
          type="submit"
          disabled={mutation.isPending || !description.trim()}
        >
          {mutation.isPending ? "Submitting…" : "Submit for review"}
        </Button>
      </div>
    </form>
  )
}

function ReviewForm({
  item,
  refresh,
}: {
  item: CoordinatorContribution
  refresh: () => Promise<void>
}) {
  const id = useId()
  const [feedback, setFeedback] = useState("")
  const mutation = useMutation({
    mutationFn: (decision: ContributionDecision) =>
      decideContribution(
        item.event_id,
        item.user_id,
        item.version,
        decision,
        feedback
      ),
    onSuccess: refresh,
  })
  return (
    <div className="space-y-3 border-t pt-4">
      <div className="space-y-2">
        <Label htmlFor={id}>Reviewer feedback</Label>
        <Textarea
          id={id}
          value={feedback}
          maxLength={2000}
          onChange={(event) => setFeedback(event.target.value)}
          placeholder="Required when requesting changes or rejecting"
        />
      </div>
      <MutationError error={mutation.error} />
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={mutation.isPending}
          onClick={() => mutation.mutate("VERIFIED")}
        >
          Verify hours
        </Button>
        <Button
          variant="outline"
          disabled={mutation.isPending || !feedback.trim()}
          onClick={() => mutation.mutate("CHANGES_REQUESTED")}
        >
          Request changes
        </Button>
        <Button
          variant="outline"
          className="text-destructive"
          disabled={mutation.isPending || !feedback.trim()}
          onClick={() => mutation.mutate("REJECTED")}
        >
          Reject
        </Button>
      </div>
    </div>
  )
}

function TimeRanges({ intervals }: { intervals: ContributionInterval[] }) {
  if (!intervals.length) return null
  return (
    <ul className="space-y-1 text-sm text-muted-foreground">
      {intervals.map(({ start, end }) => (
        <li key={start}>
          {dateTime.format(new Date(start))} – {dateTime.format(new Date(end))}
        </li>
      ))}
    </ul>
  )
}

export function CoordinatorContributions({
  eventId,
  canAssign = false,
  canReview = false,
  canManageCoordinators = false,
  creatorHours,
  creatorCredited = false,
  hideWhenEmpty = false,
}: {
  eventId?: string
  canAssign?: boolean
  canReview?: boolean
  canManageCoordinators?: boolean
  creatorHours?: number | string | null
  creatorCredited?: boolean
  hideWhenEmpty?: boolean
}) {
  const emailId = useId()
  const user = useCurrentUser()
  const userId = user.data?.id
  const [selectedCoordinator, setSelectedCoordinator] =
    useState<EventCoordinatorOption | null>(null)
  const [search, setSearch] = useState("")
  const debouncedSearch = useDebouncedValue(search.trim())
  const options = useQuery({
    queryKey: ["event-coordinator-options", userId, eventId, debouncedSearch],
    queryFn: ({ signal }) =>
      getEventCoordinatorOptions(eventId!, debouncedSearch, signal),
    enabled: Boolean(userId && eventId && canAssign && canManageCoordinators),
  })
  const [offset, setOffset] = useState(0)
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: ["service-hours", "contributions", userId, eventId, offset],
    queryFn: ({ signal }) => listContributions(eventId, offset, signal),
    enabled: Boolean(userId),
  })
  const refresh = () => cache.invalidateQueries({ queryKey: ["service-hours"] })
  const assignment = useMutation({
    mutationFn: ({
      targetEmail,
      managesEvent,
    }: {
      targetEmail: string
      managesEvent?: boolean
    }) => assignContributor(eventId!, targetEmail, managesEvent),
    onSuccess: async () => {
      setSelectedCoordinator(null)
      setSearch("")
      setOffset(0)
      await Promise.all([
        refresh(),
        cache.invalidateQueries({ queryKey: eventKeys.all }),
      ])
    },
  })

  if (hideWhenEmpty && query.isSuccess && query.data.items.length === 0) {
    return null
  }

  return (
    <Card>
      <CardHeader>
        {eventId ? (
          <CardTitle>Event coordinators</CardTitle>
        ) : (
          <h2 className="text-base font-semibold">Coordinator contributions</h2>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {eventId && creatorHours != null && (
          <div className="rounded-lg border p-4">
            <p className="font-medium">Lead coordinator ? Event creator</p>
            <p className="text-sm text-muted-foreground">
              {Number(creatorHours).toLocaleString()} h{" "}
              {creatorCredited
                ? "credited automatically"
                : "credited once the event ends, all attendance records are resolved, and at least one participant is confirmed present."}
            </p>
          </div>
        )}
        {eventId && canAssign && (
          <form
            className="space-y-2"
            onSubmit={(event) => {
              event.preventDefault()
              if (selectedCoordinator) {
                assignment.mutate({
                  targetEmail: selectedCoordinator.email,
                  managesEvent: true,
                })
              }
            }}
          >
            <Label htmlFor={emailId}>Coordinator</Label>
            <div className="flex flex-wrap items-end gap-2">
              <div className="w-full max-w-sm">
                <Combobox
                  items={options.data ?? []}
                  value={selectedCoordinator}
                  inputValue={search}
                  onInputValueChange={setSearch}
                  onValueChange={setSelectedCoordinator}
                  itemToStringLabel={(item) => item.name}
                  itemToStringValue={(item) => item.id}
                  isItemEqualToValue={(item, selected) =>
                    item.id === selected.id
                  }
                  filter={null}
                >
                  <ComboboxInput
                    id={emailId}
                    placeholder="Search coordinators"
                    aria-label="Search coordinators"
                    className="w-full bg-card"
                  />
                  <ComboboxContent>
                    <ComboboxEmpty>
                      {options.isError
                        ? "Could not load coordinators."
                        : options.isFetching
                          ? "Loading coordinators?"
                          : "No matching coordinators."}
                    </ComboboxEmpty>
                    <ComboboxList>
                      {(item) => (
                        <ComboboxItem key={item.id} value={item}>
                          <span className="flex min-w-0 flex-col">
                            <span className="truncate font-medium">
                              {item.name}
                            </span>
                            <span className="truncate text-xs text-muted-foreground">
                              {item.email}
                            </span>
                          </span>
                        </ComboboxItem>
                      )}
                    </ComboboxList>
                  </ComboboxContent>
                </Combobox>
              </div>
              <Button
                type="submit"
                variant="outline"
                disabled={assignment.isPending || !selectedCoordinator}
              >
                Add coordinator
              </Button>
            </div>
            {canManageCoordinators && (
              <p className="text-sm text-muted-foreground">
                Added coordinators can edit event details and manage attendance
                with their existing permissions.
              </p>
            )}
          </form>
        )}
        <MutationError error={assignment.error} />
        {query.isPending && (
          <p role="status" className="text-sm text-muted-foreground">
            Loading contributions…
          </p>
        )}
        {query.isError && (
          <div className="flex flex-wrap items-center gap-3">
            <MutationError error={query.error} />
            <Button
              variant="outline"
              size="sm"
              onClick={() => void query.refetch()}
            >
              Try again
            </Button>
          </div>
        )}
        {query.data?.items.length === 0 && (
          <p className="text-sm text-muted-foreground">
            {eventId
              ? "No additional coordinators or contributors yet."
              : "No coordinator contributions yet."}
          </p>
        )}
        {query.data?.items.map((item) => (
          <article
            key={`${item.event_id}-${item.user_id}`}
            className={
              eventId
                ? "space-y-3 rounded-lg border p-4"
                : "space-y-3 border-t pt-4 first:border-t-0 first:pt-0"
            }
          >
            <header className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="min-w-0 font-medium wrap-anywhere">
                {eventId ? item.email : item.event_title}
              </h3>
              <div className="flex items-center gap-2">
                {item.manages_event && eventId && (
                  <StatusBadge>Coordinating event</StatusBadge>
                )}
                <StatusBadge>{statusLabel[item.status]}</StatusBadge>
                {item.intervals.length > 0 && (
                  <span className="text-sm tabular-nums">
                    {Number(item.hours).toLocaleString()} h
                  </span>
                )}
              </div>
            </header>
            {item.automatic_hours != null && !eventId && (
              <p className="text-sm text-muted-foreground">
                {Number(item.automatic_hours).toLocaleString()} h credited
                automatically as lead coordinator
              </p>
            )}
            {eventId && canManageCoordinators && item.manages_event && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={assignment.isPending}
                onClick={() =>
                  assignment.mutate({
                    targetEmail: item.email,
                    managesEvent: false,
                  })
                }
              >
                Remove coordinator access
              </Button>
            )}
            {item.description && (
              <p className="text-sm break-words whitespace-pre-wrap">
                {item.description}
              </p>
            )}
            <TimeRanges intervals={item.intervals} />
            {item.feedback && (
              <p className="text-sm break-words whitespace-pre-wrap">
                <span className="font-medium">Feedback</span> · {item.feedback}
              </p>
            )}
            {item.event_cancelled && (
              <p className="text-sm text-muted-foreground">
                This event was cancelled.
              </p>
            )}
            {!eventId &&
              item.status === "ASSIGNED" &&
              !item.event_cancelled &&
              !item.event_ended && (
                <p className="text-sm text-muted-foreground">
                  You can submit your hours after the event ends.
                </p>
              )}
            {!eventId &&
              item.event_ended &&
              ["ASSIGNED", "CHANGES_REQUESTED"].includes(item.status) && (
                <SubmissionForm
                  key={item.version}
                  item={item}
                  refresh={refresh}
                />
              )}
            {eventId &&
              canReview &&
              item.status === "PENDING" &&
              item.event_ended &&
              (item.user_id === userId ? (
                <p className="text-sm text-muted-foreground">
                  Another authorized reviewer must review your hours.
                </p>
              ) : (
                <ReviewForm key={item.version} item={item} refresh={refresh} />
              ))}
            <Collapsible className="text-sm">
              <CollapsibleTrigger
                render={
                  <Button
                    variant="ghost"
                    size="sm"
                    className="group text-muted-foreground"
                  />
                }
              >
                Contribution history
                <ChevronDown
                  className="size-4 group-aria-expanded:rotate-180"
                  aria-hidden="true"
                />
              </CollapsibleTrigger>
              <CollapsibleContent>
                <ol className="mt-2 space-y-3 border-l pl-3">
                  {[...item.history].reverse().map((action) => (
                    <li key={action.version} className="space-y-1">
                      <p>
                        {statusLabel[action.status]} ·{" "}
                        {dateTime.format(new Date(action.created_at))}
                      </p>
                      {action.feedback && (
                        <p className="break-words whitespace-pre-wrap text-muted-foreground">
                          {action.feedback}
                        </p>
                      )}
                      {action.status === "PENDING" && (
                        <>
                          <p className="break-words whitespace-pre-wrap text-muted-foreground">
                            {action.description}
                          </p>
                          <TimeRanges intervals={action.intervals} />
                        </>
                      )}
                    </li>
                  ))}
                </ol>
              </CollapsibleContent>
            </Collapsible>
          </article>
        ))}
        {(offset > 0 || query.data?.has_next) && (
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={!offset || query.isFetching}
              onClick={() => setOffset(offset - pageSize)}
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!query.data?.has_next || query.isFetching}
              onClick={() => setOffset(offset + pageSize)}
            >
              Next
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
