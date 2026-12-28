"use client"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Textarea } from "@/components/ui/textarea"
import { transitionReport } from "@/features/reports/api"
import {
  AlertDialog,
  AlertDialogBackdrop,
  AlertDialogCancel,
  AlertDialogDescription,
  AlertDialogPopup,
  AlertDialogPortal,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"

export function useReportReturn(refresh: () => unknown) {
  const queryClient = useQueryClient()
  const [returning, setReturning] = useState<{
    id: string
    submittedAt: string
    title: string
  } | null>(null)
  const [reason, setReason] = useState("")
  const returnReport = useMutation({
    mutationFn: (snapshot: NonNullable<typeof returning>) =>
      transitionReport(
        snapshot.id,
        "RETURN",
        reason.trim(),
        snapshot.submittedAt
      ),
    onSuccess: async () => {
      setReturning(null)
      setReason("")
      toast.success("Report returned for corrections.")
      await Promise.all(
        ["events", "reports"].map((key) =>
          queryClient.invalidateQueries({ queryKey: [key] })
        )
      )
    },
    onError: (error) => {
      toast.error(error.message || "Could not return the report.")
      void refresh()
    },
  })

  function openReturn(id: string, submittedAt: string, title: string) {
    setReason("")
    setReturning({ id, submittedAt, title })
  }
  const returnDialog = (
    <AlertDialog
      open={Boolean(returning)}
      onOpenChange={(open) => {
        if (!open && !returnReport.isPending) setReturning(null)
      }}
    >
      <AlertDialogPortal>
        <AlertDialogBackdrop />
        <AlertDialogPopup className="max-w-lg gap-4 p-6">
          <AlertDialogTitle>Return report for changes?</AlertDialogTitle>
          <AlertDialogDescription>
            <strong className="block">{returning?.title}</strong>Explain what
            the coordinator needs to correct before resubmitting.
          </AlertDialogDescription>
          <Label htmlFor="report-return-reason">Reason for return</Label>
          <Textarea
            id="report-return-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={2000}
            disabled={returnReport.isPending}
          />
          <div className="flex justify-end gap-2">
            <AlertDialogCancel disabled={returnReport.isPending}>
              Cancel
            </AlertDialogCancel>
            <Button
              disabled={
                !returning || reason.trim().length < 3 || returnReport.isPending
              }
              onClick={() => returning && returnReport.mutate(returning)}
            >
              Return for changes
            </Button>
          </div>
        </AlertDialogPopup>
      </AlertDialogPortal>
    </AlertDialog>
  )
  return { openReturn, returnDialog }
}
