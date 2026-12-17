"use client"

import { useRef, useState } from "react"
import Link from "next/link"
import { useMutation } from "@tanstack/react-query"
import { EllipsisVertical, Pencil, Trash2 } from "lucide-react"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export function CatalogRowActions({
  name,
  singular,
  editHref,
  canEdit,
  canDelete = false,
  onDelete,
  deleteLabel = "Delete",
  deleteDescription,
}: {
  name: string
  singular: string
  editHref: string
  canEdit: boolean
  canDelete?: boolean
  onDelete?: () => Promise<unknown>
  deleteLabel?: string
  deleteDescription?: string
}) {
  const [open, setOpen] = useState(false)
  const lock = useRef(false)
  const remove = useMutation({
    mutationFn: async () => {
      if (!canDelete || !onDelete)
        throw new Error("This action is unavailable.")
      await onDelete()
    },
    onSuccess: () => {
      setOpen(false)
      toast.success(
        `${singular} ${deleteLabel === "Delete" ? "deleted" : "deactivated"}.`
      )
    },
    onSettled: () => {
      lock.current = false
    },
  })
  const showDelete = canDelete && Boolean(onDelete)

  if (!canEdit && !showDelete)
    return <span className="text-muted-foreground">—</span>

  return (
    <>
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
          <EllipsisVertical className="size-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="min-w-40">
          {canEdit && (
            <DropdownMenuItem render={<Link href={editHref} />}>
              <Pencil className="size-4" />
              Edit
            </DropdownMenuItem>
          )}
          {showDelete && (
            <DropdownMenuItem
              variant="destructive"
              onClick={() => {
                remove.reset()
                setOpen(true)
              }}
            >
              <Trash2 className="size-4" />
              {deleteLabel}
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      <AlertDialog
        open={open}
        onOpenChange={(next) => {
          if (!lock.current) setOpen(next)
        }}
      >
        <AlertDialogPortal>
          <AlertDialogBackdrop />
          <AlertDialogPopup>
            <AlertDialogTitle>
              {deleteLabel} {singular}?
            </AlertDialogTitle>
            <AlertDialogDescription className="wrap-anywhere">
              {deleteDescription ??
                `Permanently delete “${name}”? This cannot be undone. Records referenced elsewhere cannot be deleted.`}
            </AlertDialogDescription>
            {remove.isError && (
              <p role="alert" className="text-sm text-destructive">
                {remove.error.message}
              </p>
            )}
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={remove.isPending}
                onClick={() => setOpen(false)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={remove.isPending}
                onClick={() => {
                  if (!lock.current) {
                    lock.current = true
                    remove.mutate()
                  }
                }}
              >
                {remove.isPending ? "Please wait…" : deleteLabel}
              </Button>
            </div>
          </AlertDialogPopup>
        </AlertDialogPortal>
      </AlertDialog>
    </>
  )
}
