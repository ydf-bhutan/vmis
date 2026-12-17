"use client"
import { StatusBadge as SharedStatusBadge } from "@/components/ui/status-badge"
import { useFieldValidation } from "@/hooks/use-field-validation"
import { FieldError } from "@/components/ui/field"
import { useId, useRef, useState, type ReactNode } from "react"
import { EllipsisVertical, type LucideIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { EmptyState } from "@/components/empty-state"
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
  error,
  validate,
  name,
  toolbar = false,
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
  error?: string
  validate?: (value: string) => string | undefined
  name?: string
  toolbar?: boolean
}) {
  const generatedId = useId()
  const controlId = id ?? generatedId
  const validation = useFieldValidation(value, error, validate)
  const [open, setOpen] = useState(false)
  // As in ToolbarFilter, the first "", "all" or "any" choice means unfiltered.
  const unfiltered = options.find((option) =>
    ["", "all", "any"].includes(option.value.toLowerCase())
  )?.value
  return (
    <div
      data-field-name={name}
      className={
        toolbar
          ? "grid max-w-full min-w-[min(10rem,100%)]"
          : "grid min-w-0 gap-2"
      }
    >
      <Label htmlFor={controlId} className={toolbar ? "sr-only" : undefined}>
        {label}
        {required ? " *" : ""}
      </Label>
      <Select
        value={value || null}
        onOpenChange={(next) => {
          setOpen(next)
          if (!next) validation.onBlur()
        }}
        onValueChange={(next) => onChange(next ?? "")}
        disabled={disabled}
        items={options}
      >
        <SelectTrigger
          id={controlId}
          aria-label={label}
          aria-required={required}
          aria-invalid={Boolean(validation.error)}
          aria-describedby={validation.error ? `${controlId}-error` : undefined}
          onBlur={() => {
            if (!open) validation.onBlur()
          }}
          className="w-full min-w-0 bg-card"
        >
          <SelectValue placeholder={toolbar ? label : placeholder}>
            {toolbar
              ? !value || value === unfiltered
                ? label
                : (options.find((option) => option.value === value)?.label ??
                  placeholder)
              : undefined}
          </SelectValue>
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
      {validation.error && (
        <FieldError id={`${controlId}-error`}>{validation.error}</FieldError>
      )}
    </div>
  )
}
export { SearchField } from "@/components/search-field"
export function StatusBadge({ active }: { active: boolean }) {
  return <SharedStatusBadge>{active ? "Active" : "Inactive"}</SharedStatusBadge>
}
export function QueryState({
  loading,
  error,
  retry,
  empty,
  emptyMessage = "No records found.",
  emptyTitle = "No matching records",
  emptyIcon,
  emptyAction,
  children,
}: {
  loading?: boolean
  error?: unknown
  retry?: () => void
  empty?: boolean
  emptyMessage?: string
  emptyTitle?: string
  emptyIcon?: LucideIcon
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
        aria-busy="true"
        className="space-y-3 rounded-lg border bg-card p-4"
      >
        {[1, 2, 3].map((id) => (
          <Skeleton key={id} className="h-10 w-full" />
        ))}
      </div>
    )
  if (empty)
    return (
      <EmptyState
        title={emptyTitle}
        description={emptyMessage}
        icon={emptyIcon}
        action={emptyAction}
      />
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
        <EllipsisVertical />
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
