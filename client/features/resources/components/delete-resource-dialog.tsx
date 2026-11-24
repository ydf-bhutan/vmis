"use client"

import { useMutation, useQueryClient } from "@tanstack/react-query"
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
import { deleteResource } from "../api/resources-api"
import { publicResourceKeys } from "../hooks/use-public-resources"
import { resourceKeys } from "../hooks/use-resources"

export function DeleteResourceDialog({
  resource,
  onClose,
  onDeleted,
}: {
  resource: { id: string; name: string } | null
  onClose: () => void
  onDeleted?: () => void
}) {
  const queryClient = useQueryClient()
  const deletion = useMutation({
    mutationFn: (id: string) => deleteResource(id),
    onSuccess: async () => {
      onClose()
      onDeleted?.()
      toast.success("Resource deleted.")
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: resourceKeys.all }),
        queryClient.invalidateQueries({ queryKey: publicResourceKeys.all }),
      ])
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <AlertDialog
      open={Boolean(resource)}
      onOpenChange={(open) => !open && !deletion.isPending && onClose()}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup>
          <AlertDialogTitle>Delete resource?</AlertDialogTitle>
          <AlertDialogDescription>
            “{resource?.name}” will be removed from the library and cannot be
            restored here. Its attachments and audit record will be retained.
          </AlertDialogDescription>
          <div className="mt-5 flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={deletion.isPending}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              loading={deletion.isPending}
              disabled={deletion.isPending}
              onClick={() => resource && deletion.mutate(resource.id)}
            >
              Delete resource
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
}
