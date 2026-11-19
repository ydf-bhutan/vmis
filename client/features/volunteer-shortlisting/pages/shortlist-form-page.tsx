"use client"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Label } from "@/components/ui/label"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  RecordPage,
  QueryState,
} from "@/features/management/components/workflow-ui"
import {
  useManagementQuery as useQuery,
  useManagementMutation as useMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  createShortlist,
  updateShortlist,
  getShortlist,
} from "../api/shortlists-api"
import type { Shortlist } from "../types"
import { baseRoute, shortlistPermissions } from "./shortlisting-page"

export function ShortlistFormPage({ id }: { id?: string }) {
  return (
    <PermissionGate permissions={shortlistPermissions} mode="any">
      <FormPage id={id} />
    </PermissionGate>
  )
}
function FormPage({ id }: { id?: string }) {
  const router = useRouter()
  const query = useQuery({
    queryKey: ["management", "volunteer-shortlists", "detail", id],
    queryFn: ({ signal }) => getShortlist(id!, signal),
    enabled: !!id,
  })
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <RecordPage
        title={id ? "Edit shortlist" : "Create shortlist"}
        description="Give this shortlist a name and describe what you are selecting volunteers for."
        onClose={() => router.push(id ? `${baseRoute}/${id}` : baseRoute)}
      >
        {id ? (
          <QueryState
            loading={query.isPending}
            error={query.error}
            retry={() => void query.refetch()}
          >
            {query.data && (
              <ShortlistForm key={query.data.version} row={query.data} />
            )}
          </QueryState>
        ) : (
          <ShortlistForm />
        )}
      </RecordPage>
    </main>
  )
}
function ShortlistForm({ row }: { row?: Shortlist }) {
  const router = useRouter(),
    [name, setName] = useState(row?.name ?? ""),
    [purpose, setPurpose] = useState(row?.purpose ?? "")
  const mutation = useMutation(
    async () =>
      row
        ? updateShortlist(row.id, {
            name: name.trim(),
            purpose: purpose.trim(),
            version: row.version,
          })
        : createShortlist({ name: name.trim(), purpose: purpose.trim() }),
    [["management", "volunteer-shortlists"]]
  )
  const archived = row?.status === "ARCHIVED"
  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault()
        if (!name.trim() || mutation.isPending || archived) return
        void mutation
          .mutateAsync()
          .then((saved) => router.push(`${baseRoute}/${saved.id}`))
          .catch(() => undefined)
      }}
    >
      {archived && (
        <p role="status" className="text-sm text-muted-foreground">
          Restore this shortlist before editing.
        </p>
      )}
      <div className="space-y-2">
        <Label htmlFor="shortlist-name">Shortlist name *</Label>
        <Input
          id="shortlist-name"
          required
          maxLength={150}
          value={name}
          disabled={mutation.isPending || archived}
          onChange={(event) => setName(event.target.value)}
          placeholder="For example, community outreach volunteers"
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="shortlist-purpose">Purpose / notes</Label>
        <Textarea
          id="shortlist-purpose"
          rows={5}
          maxLength={2000}
          value={purpose}
          disabled={mutation.isPending || archived}
          onChange={(event) => setPurpose(event.target.value)}
          placeholder="Describe the activity or selection criteria."
        />
        <p className="text-xs text-muted-foreground">
          {purpose.length}/2000 characters. These notes are private to you.
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <Button
          type="submit"
          disabled={!name.trim() || mutation.isPending || archived}
        >
          {mutation.isPending
            ? "Saving…"
            : row
              ? "Save changes"
              : "Create shortlist"}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={mutation.isPending}
          onClick={() =>
            router.push(row ? `${baseRoute}/${row.id}` : baseRoute)
          }
        >
          Cancel
        </Button>
      </div>
    </form>
  )
}
