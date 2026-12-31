"use client"

import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"

export function DeleteDocumentDialog({
  title,
  open,
  pending,
  onClose,
  onConfirm,
}: {
  title: string
  open: boolean
  pending: boolean
  onClose: () => void
  onConfirm: () => void
}) {
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => !next && !pending && onClose()}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>Delete this document?</AlertDialogTitle>
          <AlertDialogDescription>
            “{title}” and all its versions will be deleted. This cannot be
            undone. To stop using it but keep it, archive it instead.
          </AlertDialogDescription>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="outline" disabled={pending} onClick={onClose}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              loading={pending}
              disabled={pending}
              onClick={onConfirm}
            >
              Delete document
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
