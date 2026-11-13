"use client"
import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import {
  useManagementQuery as useQuery,
  useManagementMutation as useMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  RecordPage,
  QueryState,
  DetailFields,
} from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  getProfile,
  profileAction,
  profileBase,
  saveProfile,
} from "../api/directory-api"
import { portraitError, uploadPortrait } from "../api/portrait-upload"
import { CoordinatorCard } from "../components/coordinator-card"
import type { Profile } from "../types"

export function PublicProfileEditorPage({
  id,
  preview = false,
}: {
  id?: string
  preview?: boolean
}) {
  return id ? (
    <PermissionGate permissions="coordinators.assignments.read">
      <Editor id={id} initialPreview={preview} />
    </PermissionGate>
  ) : (
    <Editor initialPreview={preview} />
  )
}
function Editor({
  id,
  initialPreview,
}: {
  id?: string
  initialPreview: boolean
}) {
  const router = useRouter()
  const query = useQuery({
    queryKey: ["public-coordinators", "detail", id ?? "mine"],
    queryFn: ({ signal }) => getProfile(id, signal),
  })
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <RecordPage
        title={
          id ? "Public coordinator profile" : "My public coordinator profile"
        }
        description="Prepare public content, preview it and submit it for admin review. Names and appointments come from system records."
        onClose={() =>
          router.push(id ? "/dashboard/public-coordinators" : "/dashboard")
        }
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <ProfileForm
              key={`${query.data.id}-${query.data.version}`}
              profile={query.data}
              adminId={id}
              initialPreview={initialPreview}
            />
          )}
        </QueryState>
      </RecordPage>
    </main>
  )
}
function ProfileForm({
  profile,
  adminId,
  initialPreview,
}: {
  profile: Profile
  adminId?: string
  initialPreview: boolean
}) {
  const access = usePermissions()
  const canEdit = !adminId || access.can("coordinators.assignments.manage")
  const [intro, setIntro] = useState(profile.draft?.introduction ?? ""),
    [quote, setQuote] = useState(profile.draft?.quote ?? "")
  const [file, setFile] = useState<File | null>(null),
    [localPortrait, setLocalPortrait] = useState("")
  const [preview, setPreview] = useState(initialPreview),
    [showPublished, setShowPublished] = useState(false)
  const [feedback, setFeedback] = useState(""),
    [validation, setValidation] = useState("")
  const [confirm, setConfirm] = useState<
    "submit" | "hide" | "publish" | "request-changes" | "reject" | null
  >(null)
  const affected = [
    ["public-coordinators"],
    ["public-coordinator-directory"],
  ] as const
  const save = useMutation(async () => {
    const portrait = file
      ? await uploadPortrait(file)
      : (profile.draft?.portrait_file_id ?? null)
    return saveProfile(
      {
        version: profile.version,
        portrait_file_id: portrait,
        introduction: intro,
        quote: quote || null,
      },
      adminId
    )
  }, affected)
  const action = useMutation(
    async (value: NonNullable<typeof confirm>) =>
      profileAction(adminId, profile.version, value, feedback || undefined),
    affected
  )
  useEffect(() => {
    if (!file) {
      setLocalPortrait("")
      return
    }
    const url = URL.createObjectURL(file)
    setLocalPortrait(url)
    return () => URL.revokeObjectURL(url)
  }, [file])
  const dirty =
    !!file ||
    intro !== (profile.draft?.introduction ?? "") ||
    quote !== (profile.draft?.quote ?? "")
  const pending = save.isPending || action.isPending
  const revision = showPublished ? profile.published : profile.draft
  const portraitPath = revision?.portrait_file_id
    ? `${profileBase(adminId)}/portraits/${revision.id}`
    : ""
  return (
    <div className="space-y-6">
      <DetailFields
        fields={[
          ["Name", profile.name],
          [
            "Current assignments",
            profile.assignments.map((a, i) => (
              <p key={i}>
                {a.role}:{" "}
                {[a.organization, a.dzongkhag].filter(Boolean).join(" · ")}
              </p>
            )),
          ],
        ]}
      />
      <div className="flex flex-wrap gap-2">
        <StatusBadge>
          {profile.visibility === "PUBLISHED" ? "Published" : "Not published"}
        </StatusBadge>
        <StatusBadge>
          {profile.review_status.replaceAll("_", " ").toLowerCase()}
        </StatusBadge>
      </div>
      {profile.draft?.feedback && (
        <div className="rounded-lg border bg-muted/30 p-4">
          <h3 className="font-medium">Review feedback</h3>
          <p className="mt-2 whitespace-pre-line text-sm">
            {profile.draft.feedback}
          </p>
        </div>
      )}
      <p className="text-sm text-muted-foreground">
        Changes need admin approval. Your currently published version stays
        visible during review. Hiding is immediate; publishing again requires a
        new submission and admin approval.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          onClick={() => {
            setPreview(!preview)
            setShowPublished(false)
          }}
        >
          {preview ? "Back to editor" : "Preview draft"}
        </Button>
        {profile.published && (
          <Button
            variant="outline"
            onClick={() => {
              setPreview(true)
              setShowPublished(true)
            }}
          >
            Preview approved version
          </Button>
        )}
      </div>
      {preview ? (
        <div className="mx-auto max-w-sm">
          <CoordinatorCard
            key={showPublished ? "published" : "draft"}
            privatePreview
            localPortrait={!showPublished ? localPortrait : undefined}
            person={{
              id: profile.id,
              name: profile.name,
              assignments: profile.assignments,
              portrait_url: portraitPath,
              introduction: showPublished
                ? (revision?.introduction ?? "")
                : intro,
              quote: showPublished ? (revision?.quote ?? null) : quote || null,
            }}
          />
        </div>
      ) : (
        <form
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault()
            setValidation("")
            void save.mutateAsync().catch(() => undefined)
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="public-portrait">Public portrait</Label>
            <Input
              id="public-portrait"
              type="file"
              accept="image/jpeg,image/png"
              disabled={!canEdit || pending}
              onChange={(event) => {
                const next = event.target.files?.[0]
                if (!next) return
                const error = portraitError(next)
                if (error) {
                  setValidation(error)
                  event.target.value = ""
                  return
                }
                setValidation("")
                setFile(next)
              }}
            />
            <p className="text-xs text-muted-foreground">
              JPEG or PNG, up to 5 MB and 4096 pixels per dimension. This
              portrait is separate from private account documents.
            </p>
            {profile.draft?.portrait_file_id && (
              <p className="text-xs text-muted-foreground">
                A portrait is attached. Use Preview draft to view it.
              </p>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="public-introduction">Short introduction</Label>
            <Textarea
              id="public-introduction"
              value={intro}
              maxLength={1200}
              rows={5}
              disabled={!canEdit || pending}
              onChange={(event) => setIntro(event.target.value)}
            />
            <p className="text-xs text-muted-foreground">
              {intro.length}/1200 characters
            </p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="public-quote">Quote (optional)</Label>
            <Textarea
              id="public-quote"
              value={quote}
              maxLength={600}
              rows={3}
              disabled={!canEdit || pending}
              onChange={(event) => setQuote(event.target.value)}
            />
          </div>
          {validation && (
            <p role="alert" className="text-sm text-destructive">
              {validation}
            </p>
          )}
          {canEdit && (
            <Button type="submit" disabled={pending || !dirty}>
              Save draft
            </Button>
          )}
        </form>
      )}
      {dirty && (
        <p role="status" className="text-sm text-muted-foreground">
          Save your changes before submitting or reviewing.
        </p>
      )}
      {canEdit && (
        <div className="space-y-4 border-t pt-5">
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={
                pending ||
                dirty ||
                !profile.draft ||
                profile.review_status === "PENDING"
              }
              onClick={() => setConfirm("submit")}
            >
              Submit for review
            </Button>
            {profile.visibility === "PUBLISHED" && (
              <Button
                variant="outline"
                disabled={pending}
                onClick={() => setConfirm("hide")}
              >
                Unpublish immediately
              </Button>
            )}
          </div>
          {adminId && profile.review_status === "PENDING" && (
            <div className="space-y-3">
              <Label htmlFor="review-feedback">
                Review feedback (required for changes or rejection)
              </Label>
              <Textarea
                id="review-feedback"
                value={feedback}
                maxLength={2000}
                onChange={(event) => setFeedback(event.target.value)}
                disabled={pending || dirty}
              />
              <div className="flex flex-wrap gap-2">
                <Button
                  disabled={pending || dirty}
                  onClick={() => setConfirm("publish")}
                >
                  Publish
                </Button>
                <Button
                  variant="outline"
                  disabled={pending || dirty || feedback.trim().length < 3}
                  onClick={() => setConfirm("request-changes")}
                >
                  Request changes
                </Button>
                <Button
                  variant="outline"
                  disabled={pending || dirty || feedback.trim().length < 3}
                  onClick={() => setConfirm("reject")}
                >
                  Reject
                </Button>
              </div>
            </div>
          )}
          {confirm && (
            <div
              role="group"
              aria-label="Confirm profile action"
              className="space-y-3 rounded-lg border bg-muted/30 p-4"
            >
              <p className="text-sm">
                {confirm === "hide"
                  ? "Hide this profile now? Any pending submission will be withdrawn. Unsaved edits will not be kept."
                  : confirm === "publish"
                    ? "Publish this reviewed revision on the public website?"
                    : `Confirm ${confirm.replaceAll("-", " ")}?`}
              </p>
              <div className="flex gap-2">
                <Button
                  disabled={pending}
                  onClick={() =>
                    void action
                      .mutateAsync(confirm)
                      .then(() => setConfirm(null))
                      .catch(() => undefined)
                  }
                >
                  Confirm
                </Button>
                <Button
                  variant="outline"
                  disabled={pending}
                  onClick={() => setConfirm(null)}
                >
                  Cancel
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
      <section
        className="space-y-3 border-t pt-5"
        aria-labelledby="publication-history"
      >
        <h3 id="publication-history" className="font-medium">
          Publication history
        </h3>
        {!profile.history.length ? (
          <p className="text-sm text-muted-foreground">No changes yet.</p>
        ) : (
          <ol className="space-y-3">
            {profile.history.map((item) => (
              <li key={item.id} className="rounded-lg border p-3 text-sm">
                <p>
                  {item.action.replaceAll("_", " ").toLowerCase()} ·{" "}
                  {new Date(item.created_at).toLocaleString()}
                </p>
                {item.feedback && (
                  <p className="mt-2 whitespace-pre-line text-muted-foreground">
                    {item.feedback}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  )
}
