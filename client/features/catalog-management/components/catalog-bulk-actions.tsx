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
type Operation = "delete" | "deactivate" | "reactivate"
type BulkProps = {
  records: BulkRecord[]
  scope: string
  children: ReactNode
  onDelete?: (id: string) => Promise<unknown>
  onDeactivate?: (id: string) => Promise<unknown>
  onReactivate?: (id: string) => Promise<unknown>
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
  return (
    <BulkScope
      {...props}
      scope={JSON.stringify([
        account.data?.id,
        props.scope,
        Boolean(props.onDelete),
        Boolean(props.onDeactivate),
        Boolean(props.onReactivate),
      ])}
    />
  )
}

function BulkScope({
  records,
  scope,
  onDelete,
  onDeactivate,
  onReactivate,
  onComplete,
  disabled = false,
  children,
}: BulkProps) {
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [knownRows, setKnownRows] = useState("")
  const [knownScope, setKnownScope] = useState(scope)
  const [operation, setOperation] = useState<Operation | null>(null)
  const [pending, setPending] = useState(false)
  const [progress, setProgress] = useState(0)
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
    setOperation(null)
    setFailures([])
  } else if (knownRows !== rowKey) {
    setKnownRows(rowKey)
    setSelected(new Set([...selected].filter((id) => ids.has(id))))
  }
  const chosen = records.filter((record) => selected.has(record.id))
  const active = chosen.filter((record) => record.is_active === true)
  const inactive = chosen.filter((record) => record.is_active === false)
  const targets =
    operation === "deactivate"
      ? active
      : operation === "reactivate"
        ? inactive
        : chosen
  const operationLabel =
    operation === "delete"
      ? "Delete"
      : operation === "reactivate"
        ? "Reactivate"
        : "Deactivate"
  const enabled = Boolean(onDelete || onDeactivate || onReactivate)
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
    const action =
      operation === "delete"
        ? onDelete
        : operation === "reactivate"
          ? onReactivate
          : onDeactivate
    if (lock.current || disabled || !operation || !action || !targets.length)
      return
    lock.current = true
    setPending(true)
    setProgress(0)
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
          await action(record.id)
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
        }
        setProgress(index + 1)
      }
      setSelected(
        (current) => new Set([...current].filter((id) => !succeeded.has(id)))
      )
      if (succeeded.size)
        toast.success(
          `${succeeded.size} record${succeeded.size === 1 ? "" : "s"} ${operation === "delete" ? "deleted" : operation === "reactivate" ? "reactivated" : "deactivated"}.`
        )
      try {
        await onComplete()
      } catch {
        toast.error(
          "Changes were saved, but the list could not be refreshed. Refresh it before continuing."
        )
      }
      setFailures(errors)
      if (!errors.length) setOperation(null)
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
        Bulk actions{chosen.length ? ` (${chosen.length})` : ""}
        <ChevronDown className="size-4" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-52">
        {onReactivate && (
          <DropdownMenuItem
            disabled={!inactive.length}
            onClick={() => {
              setFailures([])
              setOperation("reactivate")
            }}
          >
            <Power />
            Reactivate selected
          </DropdownMenuItem>
        )}
        {onDeactivate && (
          <DropdownMenuItem
            disabled={!active.length}
            onClick={() => {
              setFailures([])
              setOperation("deactivate")
            }}
          >
            <PowerOff />
            Deactivate selected
          </DropdownMenuItem>
        )}
        {onDelete && (
          <DropdownMenuItem
            variant="destructive"
            onClick={() => {
              setFailures([])
              setOperation("delete")
            }}
          >
            <Trash2 />
            Delete selected
          </DropdownMenuItem>
        )}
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
          if (!open && !lock.current) setOperation(null)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {operationLabel} {targets.length} selected record
              {targets.length === 1 ? "" : "s"}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              {operation === "delete"
                ? "Deletion is permanent. Referenced records may be rejected by the server."
                : operation === "reactivate"
                  ? "Inactive selected records will become available for selection again. Existing records are retained."
                  : "Active selected records will become unavailable for new selections. Existing records are retained."}{" "}
              Each record is processed separately; some may succeed while others
              fail.
            </AlertDialogDescription>
            <ul className="max-h-32 overflow-y-auto text-sm break-words">
              {targets.map((record) => (
                <li key={record.id}>{record.name}</li>
              ))}
            </ul>
            {pending && (
              <p role="status" className="text-sm text-muted-foreground">
                Processed {progress} of {targets.length}…
              </p>
            )}
            {failures.length > 0 && (
              <div
                role="alert"
                className="max-h-40 overflow-y-auto text-sm text-destructive"
              >
                <p className="font-medium">
                  These records remain selected. You can retry the action.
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
                onClick={() => setOperation(null)}
              >
                Cancel
              </Button>
              <Button
                variant={operation === "reactivate" ? "default" : "destructive"}
                disabled={pending || disabled || !targets.length}
                onClick={() => void run()}
              >
                {pending
                  ? "Processing…"
                  : failures.length
                    ? "Retry failed records"
                    : `${operationLabel} selected`}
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

export function BulkSelectAll({ children }: { children?: ReactNode }) {
  const context = useContext(BulkContext)
  if (!context?.enabled) return children
  const count = context.records.filter((row) =>
    context.selected.has(row.id)
  ).length
  return (
    <span className="inline-flex items-center gap-3">
      <Checkbox
        aria-label="Select all records on this page"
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
  if (!context?.enabled || !context.records.some((row) => row.id === id))
    return children
  return (
    <span className="inline-flex max-w-full min-w-0 items-center gap-3">
      <Checkbox
        aria-label={`Select ${name}`}
        checked={context.selected.has(id)}
        disabled={context.busy}
        onCheckedChange={(checked) => context.toggle([id], checked)}
      />
      {children}
    </span>
  )
}
