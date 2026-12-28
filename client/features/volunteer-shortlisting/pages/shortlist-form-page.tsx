"use client"
import { useState } from "react"
import { useRouter } from "next/navigation"
import { ClipboardList } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { useFormChanges } from "@/hooks/use-form-changes"
import { confirmLeave } from "@/lib/leave-guard"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Label } from "@/components/ui/label"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { QueryState } from "@/features/management/components/workflow-ui"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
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
import { shortlistWorkspace, type ShortlistKind } from "../lib/routes"

export function ShortlistFormPage({
  id,
  kind = "volunteer",
}: {
  id?: string
  kind?: ShortlistKind
}) {
  return (
    <PermissionGate
      permissions={shortlistWorkspace(kind).permissions}
      mode="any"
    >
      <FormPage id={id} kind={kind} />
    </PermissionGate>
  )
}
function FormPage({ id, kind }: { id?: string; kind: ShortlistKind }) {
  const {
    detailBase: shortlistDetailBase,
    listRoute: shortlistListRoute,
    people,
  } = shortlistWorkspace(kind)
  const router = useRouter()
  const query = useQuery({
    queryKey: ["management", "volunteer-shortlists", kind, "detail", id],
    queryFn: ({ signal }) => getShortlist(id!, signal, kind),
    enabled: !!id,
  })
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title={id ? "Edit shortlist" : "Create shortlist"}
        description={`Give this shortlist a name and describe what you are selecting ${people} for.`}
        icon={ClipboardList}
        onClose={() =>
          router.push(id ? `${shortlistDetailBase}/${id}` : shortlistListRoute)
        }
      >
        {id ? (
          <QueryState
            loading={query.isPending}
            error={query.error}
            retry={() => void query.refetch()}
          >
            {query.data && (
              <ShortlistForm
                key={query.data.version}
                row={query.data}
                kind={kind}
              />
            )}
          </QueryState>
        ) : (
          <ShortlistForm kind={kind} />
        )}
      </CatalogEditorSection>
    </main>
  )
}
function ShortlistForm({
  row,
  kind,
}: {
  row?: Shortlist
  kind: ShortlistKind
}) {
  const {
    detailBase: shortlistDetailBase,
    listRoute: shortlistListRoute,
    people,
  } = shortlistWorkspace(kind)
  const router = useRouter(),
    [name, setName] = useState(row?.name ?? ""),
    [purpose, setPurpose] = useState(row?.purpose ?? "")
  const mutation = useMutation(
    async () =>
      row
        ? updateShortlist(
            row.id,
            {
              name: name.trim(),
              purpose: purpose.trim(),
              version: row.version,
            },
            kind
          )
        : createShortlist({ name: name.trim(), purpose: purpose.trim() }, kind),
    [["management", "volunteer-shortlists", kind]]
  )
  const changes = useFormChanges({ name, purpose }, (values) => {
    setName(values.name)
    setPurpose(values.purpose)
  })
  const archived = row?.status === "ARCHIVED"
  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault()
        if (!name.trim() || mutation.isPending || archived) return
        void mutation
          .mutateAsync()
          .then((saved) => router.push(`${shortlistDetailBase}/${saved.id}`))
          .catch(() => undefined)
      }}
    >
      {archived && (
        <p role="status" className="text-sm text-muted-foreground">
          Restore this shortlist before editing.
        </p>
      )}
      <div className="space-y-2">
        <Label htmlFor="shortlist-name">
          Shortlist name{" "}
          <span className="text-destructive" aria-hidden="true">
            *
          </span>
        </Label>
        <Input
          id="shortlist-name"
          required
          maxLength={150}
          value={name}
          disabled={mutation.isPending || archived}
          onChange={(event) => setName(event.target.value)}
          placeholder={`For example, community outreach ${people}`}
          className="bg-card"
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="shortlist-purpose">
          Purpose / notes{" "}
          <span className="text-muted-foreground">(optional)</span>
        </Label>
        <Textarea
          id="shortlist-purpose"
          rows={5}
          maxLength={2000}
          value={purpose}
          disabled={mutation.isPending || archived}
          onChange={(event) => setPurpose(event.target.value)}
          placeholder="Describe the activity or selection criteria."
          aria-describedby="shortlist-purpose-help"
          className="resize-y bg-card"
        />
        <p
          id="shortlist-purpose-help"
          className="text-xs text-muted-foreground"
        >
          {purpose.length}/2000 characters.
        </p>
      </div>
      <FormActions
        changes={changes}
        editing={Boolean(row)}
        pending={mutation.isPending}
        saved={mutation.isSuccess}
        disabled={!name.trim() || archived}
        submitLabel="Save changes"
      >
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={() => confirmLeave(() => router.push(shortlistListRoute))}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={!name.trim() || mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Create shortlist"}
          </Button>
        </div>
      </FormActions>
    </form>
  )
}
