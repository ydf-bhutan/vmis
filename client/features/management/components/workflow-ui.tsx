"use client"
import {
  ReviewReasonEditor,
  ReviewContent,
  validateReviewReason,
} from "./review-reason"
import {
  useId,
  useContext,
  useRef,
  useState,
  type ReactNode,
  type ComponentProps,
} from "react"
import { useManagementQuery as useQuery } from "../hooks/use-management-mutation"
import {
  Building2,
  AlertCircle,
  ClipboardList,
  HeartHandshake,
  Inbox,
  Loader2,
  Search,
  ShieldCheck,
  UsersRound,
} from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { EmptyState } from "@/components/empty-state"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/components/ui/status-badge"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Input } from "@/components/ui/input"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import {
  AlertDialog,
  AlertDialogPortal,
  AlertDialogBackdrop,
  AlertDialogPopup,
  AlertDialogTitle,
  AlertDialogDescription,
} from "@/components/ui/alert-dialog"
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
} from "@/components/ui/dropdown-menu"
import { ChevronDown, EllipsisVertical, SlidersHorizontal } from "lucide-react"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { getManagedUser } from "@/features/users/api/users-api"
import { useVolunteer } from "@/features/volunteers/hooks/use-volunteers"
import { getDocumentUrl, getDocumentMetadata } from "../api/management-api"
import {
  workflowLabel,
  formatDate,
  managementError,
  validateDownloadUrl,
  reviewCommentSchema,
  canReview,
  type WorkflowAction,
  type ConsentMode,
} from "../lib/workflow"
export {
  RecordPage,
  RecordsTable,
  TableRow,
  TableCell,
  FilterBar,
  ManagementPagination,
} from "./management-layout"
import { FilterToolbarContext } from "./management-layout"
import {
  Choice as ExistingChoice,
  QueryState as ExistingQueryState,
  SearchField as ExistingSearchField,
} from "@/features/locations/components/management-controls"

export function Choice(props: ComponentProps<typeof ExistingChoice>) {
  const compact = useContext(FilterToolbarContext)
  if (!compact) return <ExistingChoice {...props} />
  const selected = props.options.find((option) => option.value === props.value)
  const text =
    !props.value || props.value === "all"
      ? props.label
      : (selected?.label ?? props.placeholder ?? props.value)
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            disabled={props.disabled}
            className="max-w-full gap-2 bg-card"
          />
        }
        aria-label={
          text === props.label ? props.label : `${props.label}: ${text}`
        }
        title={text}
      >
        <SlidersHorizontal className="size-4 shrink-0 text-muted-foreground" />
        <span className="truncate">{text}</span>
        <ChevronDown className="size-3.5 shrink-0 text-muted-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className="w-max max-w-[calc(100vw-2rem)]"
      >
        <DropdownMenuRadioGroup
          value={props.value}
          onValueChange={props.onChange}
        >
          {props.options.map((option) => (
            <DropdownMenuRadioItem
              key={option.value}
              value={option.value}
              closeOnClick
              className="py-2 whitespace-normal sm:whitespace-nowrap"
            >
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function SearchField(props: ComponentProps<typeof ExistingSearchField>) {
  const id = useId()
  const compact = useContext(FilterToolbarContext)
  return (
    <div
      className={compact ? "w-full min-w-0 sm:max-w-sm" : "min-w-0 space-y-2"}
    >
      {!compact && <Label htmlFor={id}>Search</Label>}
      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          id={id}
          disabled={props.disabled}
          aria-label={props.label}
          placeholder={props.label}
          value={props.value}
          onChange={(event) => props.onChange(event.target.value)}
          className="w-full bg-card pl-9"
        />
      </div>
    </div>
  )
}
export function QueryState(props: ComponentProps<typeof ExistingQueryState>) {
  if (props.error)
    return (
      <div
        role="alert"
        className="flex items-start gap-3 rounded-xl border border-destructive/20 bg-card p-5"
      >
        <AlertCircle className="mt-0.5 size-5 shrink-0 text-destructive" />
        <div className="min-w-0">
          <p className="text-sm font-medium">
            We couldn&apos;t load these records
          </p>
          <p className="mt-1 text-sm [overflow-wrap:anywhere] text-muted-foreground">
            {managementError(props.error)}
          </p>
          {props.retry && (
            <Button
              variant="outline"
              size="sm"
              className="mt-4"
              onClick={props.retry}
            >
              Retry
            </Button>
          )}
        </div>
      </div>
    )
  if (props.loading)
    return (
      <div
        role="status"
        aria-label="Loading records"
        className="space-y-5 rounded-xl border border-border bg-card p-5"
      >
        <Skeleton className="h-4 w-40" />
        {[1, 2, 3].map((row) => (
          <div key={row} className="flex items-center gap-4">
            <Skeleton className="size-9 shrink-0 rounded-lg" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="hidden h-4 w-24 shrink-0 sm:block" />
          </div>
        ))}
      </div>
    )
  if (props.empty)
    return (
      <EmptyState
        title={props.emptyTitle ?? "No matching records"}
        description={
          props.emptyMessage ?? "Try changing your search or filters."
        }
        icon={props.emptyIcon}
        action={props.emptyAction}
      />
    )
  return props.children
}

export function ManagementPage({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: ReactNode
}) {
  const Icon = title.includes("Consent")
    ? ShieldCheck
    : title.includes("Applications") || title.includes("Requests")
      ? Inbox
      : title.includes("Coordinator")
        ? UsersRound
        : title.includes("Volunteer")
          ? HeartHandshake
          : title.includes("Organization")
            ? Building2
            : ClipboardList
  return (
    <main className="mx-auto w-full max-w-[1500px] p-5 sm:p-7 lg:p-8">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <PageTitle icon={Icon}>{title}</PageTitle>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
      </div>
      {children}
    </main>
  )
}
export function WorkflowStatus({ status }: { status: string }) {
  return <StatusBadge>{workflowLabel(status)}</StatusBadge>
}
export function DetailFields({
  fields,
  surface = "muted",
}: {
  fields: [string, ReactNode][]
  surface?: "muted" | "card" | "plain"
}) {
  return (
    <dl
      className={`grid gap-x-6 gap-y-5 sm:grid-cols-2 ${surface === "plain" ? "" : `rounded-xl border border-border p-4 sm:p-5 ${surface === "card" ? "bg-card" : "bg-muted/10"}`}`}
    >
      {fields.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="mt-1 text-sm break-words whitespace-pre-wrap">
            {value ?? "—"}
          </dd>
        </div>
      ))}
    </dl>
  )
}
export function Person({
  name,
  email,
  avatar,
}: {
  name: string
  email?: string
  avatar?: ReactNode
}) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      {avatar ?? (
        <Avatar className="size-9 shrink-0">
          <AvatarFallback className="bg-primary/10 text-xs font-medium text-primary">
            {name
              .split(/\s+/)
              .slice(0, 2)
              .map((part) => part[0])
              .join("")
              .toUpperCase()}
          </AvatarFallback>
        </Avatar>
      )}
      <div className="grid min-w-0 gap-0">
        <p className="m-0 text-sm leading-5 font-medium [overflow-wrap:anywhere]">
          {name}
        </p>
        {email && (
          <p className="m-0 text-xs leading-4 break-words text-muted-foreground">
            {email}
          </p>
        )}
      </div>
    </div>
  )
}
export function RelatedPerson({ id }: { id: string | null }) {
  const access = usePermissions()
  const query = useQuery({
    queryKey: ["management", "related-user", id],
    queryFn: () => getManagedUser(id!),
    enabled: Boolean(id) && access.can("users.read"),
  })
  if (!id) return <span>Account no longer available</span>
  if (!access.can("users.read"))
    return <span>Account details are restricted</span>
  return (
    <QueryState
      loading={query.isPending}
      error={query.error}
      retry={() => void query.refetch()}
    >
      {query.data && (
        <Person name={query.data.fullName} email={query.data.email} />
      )}
    </QueryState>
  )
}
export function RelatedVolunteer({
  id,
  mode,
}: {
  id: string | null
  mode: ConsentMode
}) {
  const access = usePermissions()
  const allowed = access.can(
    ["volunteers.read_all", "volunteers.read_scoped"],
    "any"
  )
  const query = useVolunteer(mode, allowed ? (id ?? "") : "")
  if (!id) return <span>Account no longer available</span>
  if (!allowed) return <span>Volunteer profile details are restricted</span>
  return (
    <QueryState
      loading={query.isPending}
      error={query.error}
      retry={() => void query.refetch()}
    >
      {query.data && (
        <Person
          name={
            [query.data.first_name, query.data.last_name]
              .filter(Boolean)
              .join(" ") || query.data.username
          }
        />
      )}
    </QueryState>
  )
}
export function WorkflowTimeline({
  actions,
  newestFirst = false,
  showActors = true,
  formatEventDate = formatDate,
}: {
  actions: WorkflowAction[]
  newestFirst?: boolean
  showActors?: boolean
  formatEventDate?: (value: string) => string
}) {
  return (
    <ol className="ml-1 space-y-6 border-l border-border pl-5">
      {[...actions]
        .sort((a, b) =>
          newestFirst
            ? b.created_at.localeCompare(a.created_at)
            : a.created_at.localeCompare(b.created_at)
        )
        .map((action) => (
          <li key={action.id} className="relative min-w-0 space-y-1.5">
            <span
              aria-hidden="true"
              className="absolute top-1 left-[-1.55rem] size-2.5 rounded-full border-2 border-primary bg-background"
            />
            <p className="text-sm leading-5 font-semibold [overflow-wrap:anywhere]">
              {workflowLabel(action.action)}
            </p>
            <time
              dateTime={action.created_at}
              className="block text-xs leading-5 text-muted-foreground"
            >
              {formatEventDate(action.created_at)}
            </time>
            {showActors && <RelatedPerson id={action.actor_user_id} />}
            {action.comment && (
              <div className="mt-3 min-w-0 border-l-2 border-border pl-3 text-muted-foreground">
                <ReviewContent
                  html={action.comment_html}
                  text={action.comment}
                />
              </div>
            )}
          </li>
        ))}
    </ol>
  )
}

export function WorkflowHistory({
  actions,
  collapsible = false,
  title = "Workflow history",
}: {
  actions: WorkflowAction[]
  collapsible?: boolean
  title?: string
}) {
  const entries = actions.length ? (
    <WorkflowTimeline actions={actions} newestFirst={collapsible} />
  ) : collapsible ? (
    <p className="text-sm text-muted-foreground">No review history yet.</p>
  ) : (
    <EmptyState
      title="No workflow history yet"
      description="Recorded changes will appear here when they are available."
      className="py-8 sm:py-8"
    />
  )
  return collapsible ? (
    <Accordion className="rounded-xl border bg-card px-4">
      <AccordionItem value="history">
        <AccordionTrigger>{title}</AccordionTrigger>
        <AccordionContent className="pb-4">{entries}</AccordionContent>
      </AccordionItem>
    </Accordion>
  ) : (
    <section className="space-y-3">
      <h2 className="text-sm font-medium">{title}</h2>
      {entries}
    </section>
  )
}
export function DocumentAction({
  path,
  label = "View Document",
  available = true,
  fileId,
  metadataSurface = "muted",
}: {
  path: string
  label?: string
  available?: boolean
  fileId?: string | null
  metadataSurface?: "muted" | "card" | "plain"
}) {
  const access = usePermissions()
  const metadata = useQuery({
    queryKey: ["management", "document-metadata", fileId],
    queryFn: ({ signal }) => getDocumentMetadata(fileId!, signal),
    enabled: Boolean(fileId) && access.can("files.view_all"),
  })
  const [pending, setPending] = useState(false),
    [error, setError] = useState("")
  const lock = useRef(false)
  async function open() {
    if (lock.current) return
    lock.current = true
    setPending(true)
    setError("")
    // Reserve the tab during the gesture so asynchronous authorization does not trigger popup blocking.
    const tab = window.open("about:blank", "_blank")
    if (tab) {
      tab.opener = null
      const meta = tab.document.createElement("meta")
      meta.name = "referrer"
      meta.content = "no-referrer"
      tab.document.head.appendChild(meta)
    }
    try {
      if (!tab)
        throw new Error("Allow pop-ups to view this document, then try again.")
      const result = await getDocumentUrl(path)
      tab.location.replace(validateDownloadUrl(result.download_url))
    } catch (cause) {
      tab?.close()
      setError(managementError(cause))
      toast.error(managementError(cause))
    } finally {
      lock.current = false
      setPending(false)
    }
  }
  if (!available)
    return (
      <p className="text-sm text-muted-foreground">No document submitted.</p>
    )
  return (
    <div className="space-y-2">
      {access.can("files.view_all") && metadata.data && (
        <DetailFields
          surface={metadataSurface}
          fields={[
            ["Filename", metadata.data.original_filename],
            ["Type", metadata.data.mime_type],
            [
              "Size",
              metadata.data.size_bytes === null
                ? "—"
                : `${(metadata.data.size_bytes / 1024).toFixed(1)} KB`,
            ],
          ]}
        />
      )}
      {access.can("files.view_all") && metadata.error && (
        <QueryState
          error={metadata.error}
          retry={() => void metadata.refetch()}
        />
      )}
      <Button variant="outline" disabled={pending} onClick={() => void open()}>
        {pending && <Loader2 className="size-4 animate-spin" />}
        {pending ? "Authorizing document…" : label}
      </Button>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
export function ActionMenu({
  name,
  actions,
}: {
  name: string
  actions: { label: string; run: () => void; destructive?: boolean }[]
}) {
  const directAction =
    actions.length === 1 && !actions[0].destructive ? actions[0] : null

  if (directAction)
    return (
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`${directAction.label} ${name}`}
        onClick={directAction.run}
      >
        <EllipsisVertical />
      </Button>
    )

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Actions for ${name}`}
          />
        }
      >
        <EllipsisVertical />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-max max-w-[calc(100vw-2rem)] min-w-48"
      >
        {actions.map((action) => (
          <DropdownMenuItem
            key={action.label}
            onClick={action.run}
            className={action.destructive ? "text-destructive" : undefined}
          >
            {action.label}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
export function ReviewConfirmation({
  title,
  description,
  confirmLabel,
  reasonRequired = false,
  richText = false,
  withComment = true,
  destructive = false,
  confirmDisabled = false,
  pending,
  onConfirm,
  onCancel,
  children,
  wide = false,
  commentLabel,
  commentPlaceholder,
}: {
  title: string
  description: string
  confirmLabel: string
  reasonRequired?: boolean
  richText?: boolean
  withComment?: boolean
  destructive?: boolean
  confirmDisabled?: boolean
  pending: boolean
  onConfirm: (comment: string) => Promise<unknown>
  onCancel: () => void
  children?: ReactNode
  wide?: boolean
  commentLabel?: string
  commentPlaceholder?: string
}) {
  const [comment, setComment] = useState(""),
    [error, setError] = useState("")
  const reasonId = useId(),
    errorId = useId(),
    lock = useRef(false)
  async function submit() {
    if (confirmDisabled || pending || lock.current) return
    const rich = richText ? validateReviewReason(comment, reasonRequired) : null
    if (rich?.error) {
      setError(rich.error)
      return
    }
    const result = reviewCommentSchema.safeParse(comment)
    if (!richText && (reasonRequired || comment.trim()) && !result.success) {
      setError(result.error!.issues[0].message)
      return
    }
    lock.current = true
    setError("")
    try {
      await onConfirm(rich ? (rich.text ? rich.html : "") : comment.trim())
      onCancel()
    } catch (cause) {
      setError(managementError(cause))
    } finally {
      lock.current = false
    }
  }
  return (
    <AlertDialog
      open
      onOpenChange={(open) => {
        if (!open && !pending && !lock.current) onCancel()
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup
          className={`max-h-[calc(100svh-2rem)] min-w-0 grid-cols-[minmax(0,1fr)] overflow-x-hidden overflow-y-auto ${(richText || wide) && withComment ? "max-w-4xl" : ""}`}
        >
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
          {children}
          {withComment && (
            <div className="min-w-0 space-y-2">
              <Label id={`${reasonId}-label`} htmlFor={reasonId}>
                {commentLabel ??
                  (reasonRequired ? "Reason *" : "Comment (optional)")}
              </Label>
              {richText ? (
                <ReviewReasonEditor
                  value={comment}
                  onChange={setComment}
                  id={reasonId}
                  errorId={errorId}
                  invalid={Boolean(error)}
                  required={reasonRequired}
                  disabled={pending}
                  placeholder={commentPlaceholder}
                />
              ) : (
                <Textarea
                  className={wide ? "min-h-48 sm:min-h-56" : undefined}
                  id={reasonId}
                  value={comment}
                  maxLength={2000}
                  disabled={pending}
                  aria-invalid={Boolean(error)}
                  aria-describedby={error ? errorId : undefined}
                  onChange={(event) => setComment(event.target.value)}
                />
              )}
            </div>
          )}
          {error && (
            <p id={errorId} role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <div className="flex min-w-0 flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              className="w-full sm:w-auto"
              variant="outline"
              disabled={pending}
              onClick={onCancel}
            >
              Cancel
            </Button>
            <Button
              className="w-full whitespace-normal sm:w-auto"
              variant={destructive ? "destructive" : "default"}
              disabled={confirmDisabled || pending}
              onClick={() => void submit()}
            >
              {pending && <Loader2 className="size-4 animate-spin" />}
              {pending ? "Saving…" : confirmLabel}
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
export function ReviewActions({
  status,
  prefix,
  positive = "approve",
  richText = false,
  reviewToken,
  description,
  pending,
  mutate,
  children,
  compact = false,
  positiveLabel,
  heading = "Review decision",
}: {
  status: string
  prefix: string
  positive?: "approve" | "verify"
  richText?: boolean
  reviewToken?: string
  description: string
  pending: boolean
  mutate: (
    action: "approve" | "verify" | "reject" | "request-revision",
    comment: string,
    token?: string
  ) => Promise<unknown>
  children?: ReactNode
  compact?: boolean
  positiveLabel?: string
  heading?: string
}) {
  const access = usePermissions(),
    [action, setAction] = useState<
      "approve" | "verify" | "reject" | "request-revision" | null
    >(null)
  const [token, setToken] = useState<string | undefined>(undefined)
  const choices = [
    {
      value: positive,
      label:
        positiveLabel ?? (positive === "verify" ? "Verify Consent" : "Approve"),
    },
    { value: "request-revision" as const, label: "Request Changes" },
    { value: "reject" as const, label: "Reject" },
  ].filter((item) => access.can(`${prefix}.${item.value.replaceAll("-", "_")}`))
  if (!canReview(status) || (compact && !choices.length))
    return (
      <p className="text-sm text-muted-foreground">
        {status === "REVISION_REQUIRED"
          ? "Waiting for the applicant to resubmit."
          : "This review record is read-only."}
      </p>
    )
  return (
    <div className="space-y-3">
      {compact ? (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border bg-card p-5">
          <h2 className="text-base font-semibold">{heading}</h2>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
            {choices
              .filter((item) => item.value === positive)
              .map((item) => (
                <Button
                  key={item.value}
                  disabled={pending}
                  onClick={() => {
                    setToken(reviewToken)
                    setAction(item.value)
                  }}
                >
                  {item.label}
                </Button>
              ))}
            {choices.some((item) => item.value !== positive) && (
              <DropdownMenu>
                <DropdownMenuTrigger
                  disabled={pending}
                  render={<Button variant="ghost" />}
                >
                  Other actions <ChevronDown />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-44">
                  {choices
                    .filter((item) => item.value !== positive)
                    .map((item) => (
                      <DropdownMenuItem
                        key={item.value}
                        variant={
                          item.value === "reject" ? "destructive" : "default"
                        }
                        onClick={() => {
                          setToken(reviewToken)
                          setAction(item.value)
                        }}
                      >
                        {item.label}
                      </DropdownMenuItem>
                    ))}
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </div>
        </section>
      ) : (
        <div className="flex flex-wrap gap-2">
          {choices.map((item) => (
            <Button
              key={item.value}
              variant={
                item.value === "reject"
                  ? "destructive"
                  : item.value === "request-revision"
                    ? "outline"
                    : "default"
              }
              disabled={pending}
              onClick={() => {
                setToken(reviewToken)
                setAction(item.value)
              }}
            >
              {item.label}
            </Button>
          ))}
        </div>
      )}
      {action && (
        <ReviewConfirmation
          wide={compact}
          richText={richText}
          key={action}
          title={
            choices.find((item) => item.value === action)?.label ?? "Review"
          }
          description={
            action === positive
              ? description
              : action === "reject"
                ? "Explain why this record cannot be accepted. The record and its history will be retained."
                : "Explain what information or document the applicant needs to update."
          }
          confirmLabel={
            choices.find((item) => item.value === action)?.label ?? "Confirm"
          }
          reasonRequired={action !== positive}
          destructive={action === "reject"}
          pending={pending}
          onConfirm={(comment) => mutate(action, comment, token)}
          onCancel={() => setAction(null)}
        >
          {action === positive && children}
        </ReviewConfirmation>
      )}
    </div>
  )
}
export function SubmittedDates({
  from,
  to,
  onChange,
}: {
  from: string
  to: string
  onChange: (from: string, to: string) => void
}) {
  const id = useId()
  return (
    <div className="grid min-w-0 grid-cols-2 gap-3">
      <div className="min-w-0 space-y-2">
        <Label htmlFor={`${id}-from`}>Submitted from</Label>
        <Input
          id={`${id}-from`}
          type="date"
          value={from}
          max={to || undefined}
          onChange={(event) => onChange(event.target.value, to)}
        />
      </div>
      <div className="min-w-0 space-y-2">
        <Label htmlFor={`${id}-to`}>Submitted to</Label>
        <Input
          id={`${id}-to`}
          type="date"
          value={to}
          min={from || undefined}
          onChange={(event) => onChange(from, event.target.value)}
        />
      </div>
    </div>
  )
}
export function submittedRange(from: string, to: string) {
  return {
    submitted_from: from ? `${from}T00:00:00+06:00` : undefined,
    submitted_to: to ? `${to}T23:59:59.999999+06:00` : undefined,
  }
}
