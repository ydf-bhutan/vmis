"use client"

import { Button } from "@/components/ui/button"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"

export function ConfirmDeleteDialog({
  target,
  onCancel,
  onConfirm,
  title = "Delete this record?",
  description,
  confirmLabel = "Delete",
}: {
  target: { id: string; name: string } | null
  onCancel: () => void
  onConfirm: () => void
  title?: string
  description?: string
  confirmLabel?: string
}) {
  return (
    <AlertDialog
      open={Boolean(target)}
      onOpenChange={(open) => {
        if (!open) onCancel()
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>
            {description ??
              `"${target?.name}" will be removed from your demo records.`}
          </AlertDialogDescription>
          <div className="flex justify-end gap-2">
            <AlertDialogCancel
              render={
                <Button type="button" variant="outline" onClick={onCancel} />
              }
            >
              Cancel
            </AlertDialogCancel>
            <Button type="button" variant="destructive" onClick={onConfirm}>
              {confirmLabel}
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
