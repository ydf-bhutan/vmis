"use client"
import { useId, useRef, useState, type ReactNode } from "react"
import { MoreHorizontal, Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Badge } from "@/components/ui/badge"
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
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useLocationMutation } from "@/features/locations/hooks/use-location-mutations"
import { ApiError } from "@/lib/api/http"
import { errorMessage } from "@/features/locations/lib/location-utils"

export function Choice({
  label,
  value,
  onChange,
  options,
  disabled,
  placeholder = "Select…",
  searchable = false,
  id,
  required = false,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: { value: string; label: string }[]
  disabled?: boolean
  placeholder?: string
  searchable?: boolean
  id?: string
  required?: boolean
}) {
  const generatedId = useId()
  const controlId = id ?? generatedId
  return (
    <div className="grid min-w-0 gap-2">
      <Label htmlFor={controlId}>
        {label}
        {required ? " *" : ""}
      </Label>
      <Select
        value={value || null}
        onValueChange={(next) => onChange(next ?? "")}
        disabled={disabled}
        items={options}
      >
        <SelectTrigger
          id={controlId}
          aria-label={label}
          className="h-9! w-full min-w-0 bg-card"
        >
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent
          searchable={searchable}
          className="max-w-[calc(100vw-2rem)]"
        >
          {options.map((option) => (
            <SelectItem
              key={option.value}
              value={option.value}
              className="[&>span]:min-w-0 [&>span]:shrink [&>span]:break-words [&>span]:whitespace-normal"
            >
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}
export function SearchField({
  label,
  value,
  onChange,
  disabled,
  showLabel = false,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  showLabel?: boolean
}) {
  const id = useId()
  return (
    <div
      className={
        showLabel ? "grid min-w-0 gap-2" : "w-full min-w-0 sm:max-w-sm"
      }
    >
      {showLabel && <Label htmlFor={id}>Search</Label>}
      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          id={id}
          disabled={disabled}
          aria-label={label}
          placeholder={label}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="h-9 bg-card pl-9"
        />
      </div>
    </div>
  )
}
export function StatusBadge({ active }: { active: boolean }) {
  return (
    <Badge
      variant="outline"
      className={
        active
          ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
          : "text-muted-foreground"
      }
    >
      {active ? "Active" : "Inactive"}
    </Badge>
  )
}
export function QueryState({
  loading,
  error,
  retry,
  empty,
  emptyMessage = "No records found.",
  emptyAction,
  children,
}: {
  loading?: boolean
  error?: unknown
  retry?: () => void
  empty?: boolean
  emptyMessage?: string
  emptyAction?: ReactNode
  children?: ReactNode
}) {
  if (error)
    return (
      <div
        role="alert"
        className="rounded-lg border border-destructive/30 bg-card p-4 text-sm"
      >
        <p>{errorMessage(error)}</p>
        {retry && (
          <Button variant="outline" className="mt-3" onClick={retry}>
            Retry
          </Button>
        )}
      </div>
    )
  if (loading)
    return (
      <div
        role="status"
        aria-label="Loading location data"
        className="space-y-3 rounded-lg border bg-card p-4"
      >
        {[1, 2, 3].map((id) => (
          <Skeleton key={id} className="h-10 w-full" />
        ))}
      </div>
    )
  if (empty)
    return (
      <div className="space-y-3 rounded-lg border bg-card p-6 text-sm text-muted-foreground">
        <p>{emptyMessage}</p>
        {emptyAction}
      </div>
    )
  return children
}
export {
  RecordsTable,
  TableRow,
  TableCell,
  ManagementPagination,
} from "@/features/management/components/management-layout"
export { RecordPage } from "@/features/management/components/record-page"

export function Confirmation({
  title,
  description,
  confirmLabel,
  pending,
  error,
  onConfirm,
  onCancel,
  destructive = false,
  pendingLabel = "Saving…",
}: {
  title: string
  description: string
  confirmLabel: string
  pending: boolean
  error?: string
  onConfirm: () => void
  onCancel: () => void
  destructive?: boolean
  pendingLabel?: string
}) {
  return (
    <AlertDialog
      open
      onOpenChange={(open) => {
        if (!open && !pending) onCancel()
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={onCancel}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant={destructive ? "destructive" : "default"}
              disabled={pending}
              onClick={onConfirm}
            >
              {pending ? pendingLabel : confirmLabel}
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
export function RowActions({
  name,
  edit,
  move,
  extra,
  status,
  remove,
}: {
  name: string
  edit?: () => void
  move?: () => void
  extra?: { label: string; action: () => void }
  status?: { label: string; action: () => void }
  remove?: () => void
}) {
  if (!edit && !move && !extra && !status && !remove)
    return <span className="text-muted-foreground">—</span>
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
        <MoreHorizontal />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {edit && <DropdownMenuItem onClick={edit}>Edit</DropdownMenuItem>}
        {move && <DropdownMenuItem onClick={move}>Move</DropdownMenuItem>}
        {extra && (
          <DropdownMenuItem onClick={extra.action}>
            {extra.label}
          </DropdownMenuItem>
        )}
        {status && (
          <DropdownMenuItem onClick={status.action}>
            {status.label}
          </DropdownMenuItem>
        )}
        {remove && (
          <>
            {(edit || move || extra || status) && <DropdownMenuSeparator />}
            <DropdownMenuItem variant="destructive" onClick={remove}>
              Delete
            </DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
export function DeleteRecordDialog({
  resource,
  row,
  countryId,
  onClose,
}: {
  resource: "countries" | "types" | "areas"
  row: { id: string; name: string }
  countryId: string
  onClose: () => void
}) {
  const mutation = useLocationMutation()
  const [error, setError] = useState("")
  const pending = useRef(false)
  async function remove() {
    if (pending.current) return
    pending.current = true
    setError("")
    try {
      await mutation.mutateAsync({
        kind: "delete",
        resource,
        id: row.id,
        countryId,
      })
      onClose()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      pending.current = false
    }
  }
  return (
    <Confirmation
      title={`Delete ${row.name}?`}
      description="This permanently removes this record and cannot be undone. Records with children, configured rules, or references elsewhere cannot be deleted. Use Deactivate to keep existing references."
      confirmLabel="Delete permanently"
      destructive
      pendingLabel="Deleting…"
      pending={mutation.isPending}
      error={error}
      onCancel={onClose}
      onConfirm={() => void remove()}
    />
  )
}
export function LifecycleControl({
  resource,
  row,
  countryId,
}: {
  resource: "countries" | "types" | "areas"
  row: { id: string; name: string; is_active: boolean }
  countryId: string
}) {
  const access = usePermissions(),
    mutation = useLocationMutation()
  const [confirm, setConfirm] = useState(false),
    [cascade, setCascade] = useState(false),
    [error, setError] = useState("")
  const allowed = access.can(
    `locations.${resource}.${row.is_active ? "deactivate" : "activate"}`
  )
  async function change(active: boolean, withCascade = false) {
    if (mutation.isPending) return
    setError("")
    try {
      await mutation.mutateAsync({
        kind: "status",
        resource,
        id: row.id,
        countryId,
        active,
        cascade: withCascade,
      })
      setConfirm(false)
      setCascade(false)
    } catch (cause) {
      setError(errorMessage(cause))
      setConfirm(true)
      if (
        resource === "areas" &&
        cause instanceof ApiError &&
        cause.status === 409 &&
        /child/i.test(cause.message)
      )
        setCascade(true)
    }
  }
  return (
    <>
      <div className="flex items-center gap-2">
        <Switch
          aria-label={`${row.is_active ? "Deactivate" : "Activate"} ${row.name}`}
          checked={row.is_active}
          disabled={!allowed || mutation.isPending}
          onCheckedChange={(active) => {
            if (active) void change(true)
            else {
              setConfirm(true)
              setCascade(false)
              setError("")
            }
          }}
        />
        <StatusBadge active={row.is_active} />
      </div>
      {confirm && (
        <Confirmation
          title={
            cascade
              ? `Deactivate ${row.name} and its children?`
              : `${row.is_active ? "Deactivate" : "Activate"} ${row.name}?`
          }
          description={
            cascade
              ? "This location has active child locations. Deactivate all descendants as well? Records will be retained."
              : "This changes availability for selection. Existing records are retained, and the backend checks dependent data."
          }
          confirmLabel={
            cascade
              ? "Deactivate All"
              : row.is_active
                ? "Deactivate"
                : "Activate"
          }
          pending={mutation.isPending}
          error={error}
          onCancel={() => setConfirm(false)}
          onConfirm={() => void change(!row.is_active, cascade)}
        />
      )}
    </>
  )
}
