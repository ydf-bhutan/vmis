"use client"

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react"
import { ChevronDown, ListChecks, Power, PowerOff, Trash2 } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { TableCell, TableHead } from "@/components/ui/table"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { ApiError } from "@/lib/api/http"

type BulkRecord = { id: string; name: string; is_active?: boolean }
export type BulkAction = {
  id: string
  label: string
  completed: string
  description: string
  run: (id: string) => Promise<unknown>
  eligible?: (id: string) => boolean
  destructive?: boolean
  icon?: typeof ListChecks
}
type BulkProps = {
  records: BulkRecord[]
  scope: string
  children: ReactNode
  onDelete?: (id: string) => Promise<unknown>
  onDeactivate?: (id: string) => Promise<unknown>
  onReactivate?: (id: string) => Promise<unknown>
  operations?: BulkAction[]
  onComplete: () => Promise<unknown>
  disabled?: boolean
}
type Selection = {
  records: BulkRecord[]
  selected: Set<string>
  enabled: boolean
  busy: boolean
  toggle: (ids: string[], checked: boolean) => void
  actions: ReactNode
}
const BulkContext = createContext<Selection | null>(null)

// Reset selection without remounting inputs or losing search/keyboard focus.
export function CatalogBulkProvider(props: BulkProps) {
  const account = useCurrentUser()
  const { records, onDelete, onDeactivate, onReactivate } = props
  const operations = [...(props.operations ?? [])]
  const active = new Set(
    records.filter((row) => row.is_active === true).map((row) => row.id)
  )
  const inactive = new Set(
    records.filter((row) => row.is_active === false).map((row) => row.id)
  )
  if (onReactivate)
    operations.push({
      id: "reactivate",
      label: "Reactivate",
      completed: "reactivated",
      description:
        "Inactive selected records will become available for selection again. Existing records are retained.",
      run: onReactivate,
      eligible: (id) => inactive.has(id),
      icon: Power,
    })
  if (onDeactivate)
    operations.push({
      id: "deactivate",
      label: "Deactivate",
      completed: "deactivated",
      description:
        "Active selected records will become unavailable for new selections. Existing records are retained.",
      run: onDeactivate,
      eligible: (id) => active.has(id),
      destructive: true,
      icon: PowerOff,
    })
  if (onDelete)
    operations.push({
      id: "delete",
      label: "Delete",
      completed: "deleted",
      description:
        "Deletion is permanent. Referenced records may be rejected by the server.",
      run: onDelete,
      destructive: true,
      icon: Trash2,
    })
  return (
    <BulkScope
      {...props}
      operations={operations}
      records={records.filter((row) =>
        operations.some((action) => !action.eligible || action.eligible(row.id))
      )}
      scope={JSON.stringify([
        account.data?.id,
        props.scope,
        operations.map((action) => action.id),
      ])}
    />
  )
}

function BulkScope({
  records,
  scope,
  operations,
  onComplete,
  disabled = false,
  children,
}: BulkProps & { operations: BulkAction[] }) {
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [knownRows, setKnownRows] = useState("")
  const [knownScope, setKnownScope] = useState(scope)
  const [confirmation, setConfirmation] = useState<{
    actionId: string
    ids: Set<string>
  } | null>(null)
  const [pending, setPending] = useState(false)
  const [progress, setProgress] = useState({ processed: 0, total: 0 })
  const [failures, setFailures] = useState<string[]>([])
  const lock = useRef(false)
  const mounted = useRef(true)
  const generation = useRef(0)
  useEffect(() => {
    generation.current += 1
    mounted.current = true
    return () => {
      mounted.current = false
      generation.current += 1
    }
  }, [scope])
  const ids = new Set(records.map((record) => record.id))
  const rowKey = JSON.stringify([...ids].sort())
  // Removed records cannot silently become selected again after a refetch.
  if (knownScope !== scope) {
    setKnownScope(scope)
    setKnownRows(rowKey)
    setSelected(new Set())
    setConfirmation(null)
    setFailures([])
  } else if (knownRows !== rowKey) {
    setKnownRows(rowKey)
    setSelected(new Set([...selected].filter((id) => ids.has(id))))
  }
  const chosen = records.filter((record) => selected.has(record.id))
  const operation = operations.find(
    (action) => action.id === confirmation?.actionId
  )
  const targets = operation
    ? chosen.filter(
        (record) =>
          confirmation?.ids.has(record.id) &&
          (!operation.eligible || operation.eligible(record.id))
      )
    : []
  const enabled = records.length > 0
  function toggle(nextIds: string[], checked: boolean) {
    if (lock.current || disabled) return
    setSelected((current) => {
      const next = new Set(current)
      for (const id of nextIds) {
        if (!ids.has(id)) continue
        if (checked) next.add(id)
        else next.delete(id)
      }
      return next
    })
  }
  async function run() {
    if (lock.current || disabled || !operation || !targets.length) return
    lock.current = true
    setPending(true)
    setProgress({ processed: 0, total: targets.length })
    setFailures([])
    const snapshot = [...targets]
    const runGeneration = generation.current
    const succeeded = new Set<string>()
    const errors: string[] = []
    try {
      for (const [index, record] of snapshot.entries()) {
        if (!mounted.current || generation.current !== runGeneration) break
        try {
          // Reuse authenticated per-record endpoints and their domain checks.
          await operation.run(record.id)
          succeeded.add(record.id)
        } catch (error) {
          errors.push(
            `${record.name}: ${error instanceof Error ? error.message : "The action failed."}`
          )
          if (
            error instanceof ApiError &&
            [401, 403, 429].includes(error.status)
          ) {
            if (index < snapshot.length - 1)
              errors.push(
                "Remaining records were not processed. Review your access or try again later."
              )
            break
          }
        } finally {
          if (mounted.current && generation.current === runGeneration)
            setProgress({ processed: index + 1, total: snapshot.length })
        }
      }
      if (mounted.current && generation.current === runGeneration)
        setSelected(
          (current) => new Set([...current].filter((id) => !succeeded.has(id)))
        )
      if (succeeded.size)
        toast.success(
          `${succeeded.size} record${succeeded.size === 1 ? "" : "s"} ${operation.completed}.`
        )
      try {
        await onComplete()
      } catch {
        toast.error(
          succeeded.size
            ? "Changes were saved, but the list could not be refreshed. Refresh it before continuing."
            : "The list could not be refreshed. Refresh it before trying again."
        )
      }
      if (mounted.current && generation.current === runGeneration) {
        setFailures(errors)
        if (!errors.length) setConfirmation(null)
      }
    } finally {
      lock.current = false
      setPending(false)
    }
  }
  const actions = enabled ? (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            className="bg-card"
            disabled={disabled || pending || !chosen.length}
          />
        }
      >
        <ListChecks className="size-4" />
        <span className="min-w-0 truncate text-start @max-3xl/list-toolbar:line-clamp-2 @max-3xl/list-toolbar:whitespace-normal">
          <span className="whitespace-nowrap">Bulk actions</span>
          {chosen.length ? ` (${chosen.length})` : ""}
        </span>
        <ChevronDown className="size-3.5 text-muted-foreground @max-3xl/list-toolbar:ml-auto" />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-max max-w-(--available-width) min-w-[max(13rem,var(--anchor-width))]"
      >
        {operations.map((action) => {
          const Icon = action.icon ?? ListChecks
          const eligible = chosen.filter(
            (row) => !action.eligible || action.eligible(row.id)
          )
          return (
            <DropdownMenuItem
              key={action.id}
              variant={action.destructive ? "destructive" : "default"}
              disabled={!eligible.length}
              onClick={() => {
                setFailures([])
                setConfirmation({
                  actionId: action.id,
                  ids: new Set(eligible.map((row) => row.id)),
                })
              }}
            >
              <Icon />
              {action.label} selected
            </DropdownMenuItem>
          )
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  ) : null
  return (
    <BulkContext.Provider
      value={{
        records,
        selected,
        enabled,
        busy: pending || disabled,
        toggle,
        actions,
      }}
    >
      {children}
      <AlertDialog
        open={Boolean(operation)}
        onOpenChange={(open) => {
          if (!open && !lock.current) setConfirmation(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {pending
                ? "Processing bulk action"
                : targets.length
                  ? `${operation?.label} ${targets.length} selected record${targets.length === 1 ? "" : "s"}?`
                  : "No eligible records remain"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {!pending && !targets.length ? (
                "The current selection has changed. Close this dialog to review the page."
              ) : (
                <>
                  {operation?.description}{" "}
                  {targets.length < chosen.length &&
                    "This action applies only to the records listed below. "}
                  Each record is processed separately.
                </>
              )}
            </AlertDialogDescription>
            <ul className="max-h-32 overflow-y-auto text-sm break-words">
              {targets.map((record) => (
                <li key={record.id}>{record.name}</li>
              ))}
            </ul>
            {pending && (
              <p role="status" className="text-sm text-muted-foreground">
                Processed {progress.processed} of {progress.total}…
              </p>
            )}
            {failures.length > 0 && (
              <div
                role="alert"
                className="max-h-40 overflow-y-auto text-sm text-destructive"
              >
                <p className="font-medium">
                  {targets.length
                    ? "You can retry the remaining eligible records."
                    : "Some records could not be processed."}
                </p>
                <ul>
                  {failures.map((error, index) => (
                    <li key={index}>{error}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                variant="outline"
                disabled={pending}
                onClick={() => setConfirmation(null)}
              >
                {pending || targets.length ? "Cancel" : "Close"}
              </Button>
              <Button
                variant={operation?.destructive ? "destructive" : "default"}
                disabled={pending || disabled || !targets.length}
                onClick={() => void run()}
              >
                {pending
                  ? "Processing…"
                  : failures.length
                    ? "Retry failed records"
                    : `${operation?.label} selected`}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </BulkContext.Provider>
  )
}

export function CatalogBulkActions() {
  return useContext(BulkContext)?.actions ?? null
}

export function BulkSelectionHead() {
  if (!useContext(BulkContext)?.enabled) return null
  return (
    <TableHead mobileControl="selection" className="w-12 pl-4">
      <BulkSelectAll />
    </TableHead>
  )
}

export function BulkSelectionCell({ id, name }: { id: string; name: string }) {
  if (!useContext(BulkContext)?.enabled) return null
  return (
    <TableCell mobile="selection" className="pl-4">
      <BulkSelectRow id={id} name={name} />
    </TableCell>
  )
}

export function BulkSelectionColumn() {
  return useContext(BulkContext)?.enabled ? <col className="w-12" /> : null
}

export function BulkSelectAll({ children }: { children?: ReactNode }) {
  const context = useContext(BulkContext)
  if (!context?.enabled) return null
  const count = context.records.filter((row) =>
    context.selected.has(row.id)
  ).length
  return (
    <span className="inline-flex items-center gap-3">
      <Checkbox
        aria-label="Select all records on this page"
        title="Select all eligible records on this page"
        checked={
          Boolean(context.records.length) && count === context.records.length
        }
        indeterminate={count > 0 && count < context.records.length}
        disabled={context.busy || !context.records.length}
        onCheckedChange={(checked) =>
          context.toggle(
            context.records.map((row) => row.id),
            checked
          )
        }
      />
      {children}
    </span>
  )
}

export function BulkSelectRow({
  id,
  name,
  children,
}: {
  id: string
  name: string
  children?: ReactNode
}) {
  const context = useContext(BulkContext)
  if (!context?.enabled) return children
  const eligible = context.records.some((row) => row.id === id)
  return (
    <span className="inline-flex max-w-full min-w-0 items-center gap-3">
      <span
        title={
          eligible ? undefined : "No bulk action is available for this record"
        }
      >
        <Checkbox
          aria-label={
            eligible
              ? `Select ${name}`
              : `${name} is unavailable for bulk actions`
          }
          checked={eligible && context.selected.has(id)}
          disabled={context.busy || !eligible}
          onCheckedChange={(checked) => context.toggle([id], checked)}
        />
      </span>
      {children}
    </span>
  )
}
