"use client"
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
  FolderSearch,
  HeartHandshake,
  Inbox,
  Loader2,
  Search,
  ShieldCheck,
  UsersRound,
} from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Input } from "@/components/ui/input"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Skeleton } from "@/components/ui/skeleton"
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
            className="h-9 max-w-full gap-2 bg-card"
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
        className="w-56 max-w-[calc(100vw-2rem)]"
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
              className="py-2 whitespace-normal"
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
          className="h-9 w-full bg-card pl-9"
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
      <div className="flex flex-col items-center rounded-xl border border-dashed border-border bg-card px-5 py-14 text-center">
        <div className="mb-4 grid size-12 place-items-center rounded-xl bg-muted text-muted-foreground">
          <FolderSearch className="size-5" />
        </div>
        <h2 className="text-sm font-semibold">No matching records</h2>
        <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
          {props.emptyMessage ?? "Try changing your search or filters."}
        </p>
        {props.emptyAction && <div className="mt-5">{props.emptyAction}</div>}
      </div>
    )
  return props.children
}

export function ManagementPage({
  title,
  description,
  action,
  children,
}: {
  title: string
  description: string
  action?: ReactNode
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
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
            <Icon className="size-5 shrink-0" />
            {title}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
        {action && (
          <div className="flex shrink-0 gap-2 [&>button]:h-9">{action}</div>
        )}
      </div>
      {children}
    </main>
  )
}
export function WorkflowStatus({ status }: { status: string }) {
  if (status === "ACTIVE" || status === "INACTIVE") {
    return (
      <Badge variant={status === "ACTIVE" ? "active" : "inactive"}>
        {workflowLabel(status)}
      </Badge>
    )
  }
  const color = ["APPROVED", "VERIFIED"].includes(status)
    ? "border-emerald-200/70 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
    : ["PENDING", "REVISION_REQUIRED"].includes(status)
      ? "border-amber-200/70 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300"
      : ["REJECTED", "SUSPENDED"].includes(status)
        ? "border-red-200/70 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
        : "border-border bg-muted/50 text-muted-foreground"
  return (
    <Badge
      variant="outline"
      className={`gap-1.5 rounded-md px-2 py-1 font-medium ${color}`}
    >
      <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden />
      {workflowLabel(status)}
    </Badge>
  )
}
export function DetailFields({ fields }: { fields: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-6 gap-y-5 rounded-xl border border-border bg-muted/10 p-4 sm:grid-cols-2 sm:p-5">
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
export function Person({ name, email }: { name: string; email?: string }) {
  return (
    <div className="flex min-w-0 items-center gap-2">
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
      <div className="min-w-0">
        <p className="text-sm font-medium [overflow-wrap:anywhere]">{name}</p>
        {email && (
          <p className="text-xs break-words text-muted-foreground">{email}</p>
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
export function WorkflowHistory({ actions }: { actions: WorkflowAction[] }) {
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-medium">Workflow history</h2>
      {!actions.length ? (
        <p className="text-sm text-muted-foreground">
          No workflow history was returned.
        </p>
      ) : (
        <ol className="space-y-4 border-l pl-4">
          {[...actions]
            .sort((a, b) => a.created_at.localeCompare(b.created_at))
            .map((action) => (
              <li key={action.id} className="space-y-1">
                <p className="text-sm font-medium">
                  {workflowLabel(action.action)}
                </p>
                <p className="text-xs text-muted-foreground">
                  {formatDate(action.created_at)}
                </p>
                <RelatedPerson id={action.actor_user_id} />
                {action.comment && (
                  <p className="text-sm break-words whitespace-pre-wrap">
                    {action.comment}
                  </p>
                )}
              </li>
            ))}
        </ol>
      )}
    </section>
  )
}
export function DocumentAction({
  path,
  label = "View Document",
  available = true,
  fileId,
}: {
  path: string
  label?: string
  available?: boolean
  fileId?: string | null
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
      <DropdownMenuContent align="end">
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
  withComment = true,
  destructive = false,
  pending,
  onConfirm,
  onCancel,
  children,
}: {
  title: string
  description: string
  confirmLabel: string
  reasonRequired?: boolean
  withComment?: boolean
  destructive?: boolean
  pending: boolean
  onConfirm: (comment: string) => Promise<unknown>
  onCancel: () => void
  children?: ReactNode
}) {
  const [comment, setComment] = useState(""),
    [error, setError] = useState("")
  const reasonId = useId(),
    errorId = useId(),
    lock = useRef(false)
  async function submit() {
    if (pending || lock.current) return
    const result = reviewCommentSchema.safeParse(comment)
    if ((reasonRequired || comment.trim()) && !result.success) {
      setError(result.error!.issues[0].message)
      return
    }
    lock.current = true
    setError("")
    try {
      await onConfirm(comment.trim())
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
        <AlertDialogPopup className="max-h-[calc(100svh-2rem)] overflow-y-auto">
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
          {children}
          {withComment && (
            <div className="space-y-2">
              <Label htmlFor={reasonId}>
                {reasonRequired ? "Reason *" : "Comment (optional)"}
              </Label>
              <Textarea
                id={reasonId}
                value={comment}
                maxLength={2000}
                disabled={pending}
                aria-invalid={Boolean(error)}
                aria-describedby={error ? errorId : undefined}
                onChange={(event) => setComment(event.target.value)}
              />
            </div>
          )}
          {error && (
            <p id={errorId} role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="outline" disabled={pending} onClick={onCancel}>
              Cancel
            </Button>
            <Button
              variant={destructive ? "destructive" : "default"}
              disabled={pending}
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
  description,
  pending,
  mutate,
  children,
}: {
  status: string
  prefix: string
  positive?: "approve" | "verify"
  description: string
  pending: boolean
  mutate: (
    action: "approve" | "verify" | "reject" | "request-revision",
    comment: string
  ) => Promise<unknown>
  children?: ReactNode
}) {
  const access = usePermissions(),
    [action, setAction] = useState<
      "approve" | "verify" | "reject" | "request-revision" | null
    >(null)
  const choices = [
    {
      value: positive,
      label: positive === "verify" ? "Verify Consent" : "Approve",
    },
    { value: "request-revision" as const, label: "Request Changes" },
    { value: "reject" as const, label: "Reject" },
  ].filter((item) => access.can(`${prefix}.${item.value.replaceAll("-", "_")}`))
  if (!canReview(status))
    return (
      <p className="text-sm text-muted-foreground">
        {status === "REVISION_REQUIRED"
          ? "Waiting for the applicant to resubmit."
          : "This review record is read-only."}
      </p>
    )
  return (
    <div className="space-y-3">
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
            onClick={() => setAction(item.value)}
          >
            {item.label}
          </Button>
        ))}
      </div>
      {action && (
        <ReviewConfirmation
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
          onConfirm={(comment) => mutate(action, comment)}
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
