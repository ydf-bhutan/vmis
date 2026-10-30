"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ClipboardList } from "lucide-react"
import { toast } from "sonner"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { DataTablePagination } from "@/components/ui/data-table-pagination"
import { AlertDialog, AlertDialogPortal, AlertDialogBackdrop, AlertDialogPopup, AlertDialogTitle, AlertDialogDescription } from "@/components/ui/alert-dialog"
import { EmptyState } from "@/components/empty-state"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { workflowLabel } from "@/features/management/lib/workflow"
import { registrationRequest, uploadDocument, setRegistrationOwner } from "../api/registration-api"
import { DocumentUpload } from "../components/document-upload"
import { useMyApplications } from "../hooks/use-my-onboarding"
import { useRegistrationDirectory } from "../hooks/use-registration-directory"
import type { Application } from "../types/api"

function ApplicationCorrections({ application, onSaved, onClose }: { application: Application; onSaved: () => void; onClose: () => void }) {
  const { data: user } = useCurrentUser()
  const access = usePermissions()
  const directory = useRegistrationDirectory()
  const [designation, setDesignation] = useState(application.designation ?? "")
  const [reason, setReason] = useState(application.reason)
  const [experience, setExperience] = useState(application.experience ?? "")
  const [supporting, setSupporting] = useState<File | null>(null)
  const [psea, setPsea] = useState<File | null>(null)
  const [savedUploads, setSavedUploads] = useState<Record<string, string>>({})
  const mutation = useMutation({
    mutationFn: async () => {
      if (!user || !reason.trim()) throw new Error("Explain why you are applying before resubmitting.")
      if (directory.data?.policies.coordinator_documents_required && !supporting && !application.supporting_file_id) throw new Error("Add your supporting letter.")
      setRegistrationOwner(user.id)
      const path = `/me/coordinator-applications/${application.id}`
      const current = await registrationRequest<Application>(path)
      if (current.status === "PENDING") return current
      const uploads = { ...savedUploads }
      if (supporting && !uploads.supporting_file_id) { uploads.supporting_file_id = await uploadDocument(supporting, "COORDINATOR_DOCUMENT", user.id); setSavedUploads({ ...uploads }) }
      if (psea && !uploads.psea_certificate_file_id) { uploads.psea_certificate_file_id = await uploadDocument(psea, "COORDINATOR_DOCUMENT", user.id); setSavedUploads({ ...uploads }) }
      await registrationRequest(path, "PATCH", { designation: designation.trim() || null, reason: reason.trim(), experience: experience.trim() || null, ...uploads })
      return registrationRequest<Application>(`${path}/resubmit`, "POST")
    },
    onSuccess: () => { toast.success("Application is awaiting review."); onSaved() },
  })
  function submit(event: FormEvent) { event.preventDefault(); if (!mutation.isPending) mutation.mutate() }
  return <form onSubmit={submit} className="space-y-4">
    <p className="text-sm text-muted-foreground">Correct the information requested by your reviewer. Existing documents are kept unless you choose replacements. The application target stays unchanged.</p>
    <div className="space-y-2"><Label htmlFor="correction-designation">Designation</Label><Input id="correction-designation" value={designation} maxLength={255} onChange={(event) => setDesignation(event.target.value)} disabled={mutation.isPending} /></div>
    <div className="space-y-2"><Label htmlFor="correction-reason">Reason for applying</Label><Textarea id="correction-reason" value={reason} maxLength={4000} required onChange={(event) => setReason(event.target.value)} disabled={mutation.isPending} /></div>
    <div className="space-y-2"><Label htmlFor="correction-experience">Relevant experience</Label><Textarea id="correction-experience" value={experience} maxLength={4000} onChange={(event) => setExperience(event.target.value)} disabled={mutation.isPending} /></div>
    {access.can("files.upload") && <><DocumentUpload id="correction-supporting" label="Replace supporting letter" file={supporting} onChange={(file) => { setSupporting(file); setSavedUploads((current) => { const next = { ...current }; delete next.supporting_file_id; return next }) }} disabled={mutation.isPending} /><DocumentUpload id="correction-psea" label="Replace PSEA certificate" file={psea} onChange={(file) => { setPsea(file); setSavedUploads((current) => { const next = { ...current }; delete next.psea_certificate_file_id; return next }) }} disabled={mutation.isPending} /></>}
    {mutation.isError && <p role="alert" className="text-sm text-destructive">{mutation.error.message}</p>}
    <div className="flex flex-wrap gap-2"><Button type="submit" disabled={mutation.isPending || !reason.trim() || directory.isPending || directory.isError}>Save and resubmit</Button><Button type="button" variant="outline" disabled={mutation.isPending} onClick={onClose}>Keep for now</Button></div>
    {directory.isError && <Button type="button" variant="outline" onClick={() => void directory.refetch()}>Retry application options</Button>}
  </form>
}

export function MyCoordinatorApplicationsPage() {
  const { data: user } = useCurrentUser()
  const [page, setPage] = useState(1)
  const query = useMyApplications(page)
  const client = useQueryClient()
  const [editing, setEditing] = useState<string | null>(null)
  const [cancelled, setCancelled] = useState<Application | null>(null)
  async function refresh() { await client.invalidateQueries({ queryKey: ["my-coordinator-applications"] }); await client.invalidateQueries({ queryKey: ["onboarding"] }) }
  const cancel = useMutation({ mutationFn: (id: string) => { if (!user) throw new Error("Sign in again to continue."); setRegistrationOwner(user.id); return registrationRequest(`/me/coordinator-applications/${id}/cancel`, "POST") }, onSuccess: async () => { setCancelled(null); await refresh(); toast.success("Application cancelled.") } })
  return <main className="mx-auto w-full max-w-4xl space-y-6 p-5 sm:p-7 lg:p-8">
    <div><PageTitle icon={ClipboardList}>My coordinator applications</PageTitle><p className="mt-1 text-sm text-muted-foreground">Track your review and make requested corrections. Your volunteer participation is managed separately.</p></div>
    <div className="flex flex-wrap gap-2"><Button nativeButton={false} role="link" variant="outline" render={<Link href="/apply/cluster-coordinator" />}>Apply as a Cluster Coordinator</Button><Button nativeButton={false} role="link" variant="outline" render={<Link href="/apply/dzongkhag-coordinator" />}>Apply as a Dzongkhag Coordinator</Button><Button nativeButton={false} role="link" variant="outline" render={<Link href="/dashboard/participation-setup" />}>Participation details</Button></div>
    {query.isPending ? <p role="status">Loading your applications…</p> : query.isError ? <div role="alert"><p>{query.error.message}</p><Button onClick={() => void query.refetch()}>Try again</Button></div> : !query.data.data.length ? <EmptyState icon={ClipboardList} title="No coordinator applications yet" description="Apply for an appointment whenever you are ready. You can participate in eligible events independently of an application." /> : <>
      {query.data.data.map((application) => <Card key={application.id}><CardHeader><CardTitle>{application.application_type === "ORGANIZATION" ? "Cluster Coordinator" : "Dzongkhag Coordinator"}</CardTitle><Badge variant={application.status === "APPROVED" ? "active" : "outline"}>{workflowLabel(application.status)}</Badge></CardHeader><CardContent className="space-y-4">
        {application.review_comment && <div className="rounded-lg border bg-muted/30 p-4 text-sm"><p className="mb-1 font-medium">Reviewer feedback</p><p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{application.review_comment}</p></div>}
        {editing === application.id ? <ApplicationCorrections application={application} onSaved={() => { setEditing(null); void refresh() }} onClose={() => setEditing(null)} /> : <><p className="text-sm whitespace-pre-wrap [overflow-wrap:anywhere]">{application.reason}</p><p className="text-xs text-muted-foreground">Reference: {application.id}</p><div className="flex flex-wrap gap-2">{application.status === "REVISION_REQUIRED" && <Button onClick={() => setEditing(application.id)}>Make requested corrections</Button>}{["PENDING", "REVISION_REQUIRED"].includes(application.status) && <Button variant="outline" onClick={() => setCancelled(application)}>Cancel application</Button>}</div></>}
      </CardContent></Card>)}
      <DataTablePagination page={page} pageSize={20} totalItems={query.data.meta.total_items} onPageChange={setPage} />
    </>}
    <AlertDialog open={cancelled !== null} onOpenChange={(open) => { if (!open && !cancel.isPending) setCancelled(null) }}><AlertDialogPortal><AlertDialogBackdrop /><AlertDialogPopup><AlertDialogTitle>Cancel this application?</AlertDialogTitle><AlertDialogDescription>This ends the current application. Your account and volunteer participation remain available.</AlertDialogDescription>{cancel.isError && <p role="alert">{cancel.error.message}</p>}<div className="flex justify-end gap-2"><Button variant="outline" disabled={cancel.isPending} onClick={() => setCancelled(null)}>Keep application</Button><Button variant="destructive" disabled={cancel.isPending} onClick={() => cancelled && cancel.mutate(cancelled.id)}>Cancel application</Button></div></AlertDialogPopup></AlertDialogPortal></AlertDialog>
  </main>
}
