"use client"
import { useEffect, useRef, useState } from "react"
import { useRouter } from "next/navigation"
import { useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, ClipboardList, Upload } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import {
  useManagementQuery as useQuery,
  useManagementMutation as useMutation,
} from "@/features/management/hooks/use-management-mutation"
import {
  QueryState,
  ReviewConfirmation,
} from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { Button } from "@/components/ui/button"
import { FormActions } from "@/components/form-actions"
import { confirmLeave } from "@/lib/leave-guard"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { StatusBadge } from "@/components/ui/status-badge"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  getProfile,
  coordinatorAvatarPath,
  profileAction,
  profileBase,
  saveProfile,
  type ProfileAction,
} from "../api/directory-api"
import {
  portraitError,
  uploadAvatarAsPortrait,
  uploadPortrait,
} from "../api/portrait-upload"
import { CoordinatorCard } from "../components/coordinator-card"
import type { Profile } from "../types"
import { publicCoordinatorDirectoryRoute } from "../lib/routes"
import { reviewLabels } from "../lib/review-labels"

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
  const content = (
    <QueryState
      loading={query.isPending}
      error={query.error}
      retry={() => void query.refetch()}
    >
      {query.data && (
        <ProfileForm
          key={`${query.data.id}-${query.data.version}-${initialPreview}`}
          profile={query.data}
          adminId={id}
          initialPreview={initialPreview}
        />
      )}
    </QueryState>
  )
  return (
    <main className="mx-auto w-full max-w-[1150px] min-w-0 p-5 sm:p-7 lg:p-8">
      {id && (
        <Button
          variant="outline"
          className="mb-6"
          onClick={() =>
            confirmLeave(() => router.push(publicCoordinatorDirectoryRoute))
          }
        >
          <ArrowLeft /> Back
        </Button>
      )}
      <div className="mb-8">
        <PageTitle icon={ClipboardList}>
          {id ? "Public coordinator profile" : "My public coordinator profile"}
        </PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          {id
            ? "Review the profile and manage what appears on the website."
            : "Prepare the profile that visitors will see on the Y-VIA website."}
        </p>
      </div>
      {content}
    </main>
  )
}
const historyLabels: Record<string, string> = {
  SAVED: "Saved",
  SUBMIT: "Submitted for review",
  PUBLISH: "Approved and published",
  DIRECT_PUBLISH: "Published by YDF",
  "REQUEST-CHANGES": "Changes requested",
  REJECT: "Not approved",
  HIDE: "Unpublished",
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
  const portraitInput = useRef<HTMLInputElement>(null)
  const queryClient = useQueryClient()
  const canEdit = !adminId || access.can("coordinators.assignments.manage")
  // Reviewers opening "Preview" see the profile read-only until they choose Edit.
  const [editing, setEditing] = useState(!adminId || !initialPreview)
  const fieldsLocked = !canEdit || !editing
  const [intro, setIntro] = useState(profile.draft?.introduction ?? ""),
    [quote, setQuote] = useState(profile.draft?.quote ?? "")
  const [file, setFile] = useState<File | null>(null),
    [localPortrait, setLocalPortrait] = useState("")
  const [showPublished, setShowPublished] = useState(false)
  const [validation, setValidation] = useState("")
  const [confirm, setConfirm] = useState<ProfileAction | null>(null)
  const avatarPath = coordinatorAvatarPath(adminId)
  const avatarId = profile.draft?.portrait_file_id
    ? null
    : profile.avatar_file_id
  const affected = [
    ["public-coordinators"],
    ["public-coordinator-directory"],
  ] as const
  const saveContent = async () => {
    const portrait = file
      ? await uploadPortrait(file)
      : avatarId
        ? await uploadAvatarAsPortrait(avatarPath, avatarId)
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
  }
  const save = useMutation(saveContent, affected)
  const action = useMutation(
    async ({
      value,
      feedback,
    }: {
      value: NonNullable<typeof confirm>
      feedback: string
    }) => {
      let version = profile.version
      if (
        (value === "submit" || value === "publish-now") &&
        (dirty || !profile.draft?.portrait_file_id)
      ) {
        const saved = await saveContent()
        version = saved.version
        try {
          return await profileAction(adminId, version, value)
        } catch (error) {
          await queryClient.invalidateQueries({
            queryKey: ["public-coordinators"],
          })
          throw error
        }
      }
      return profileAction(adminId, version, value, feedback || undefined)
    },
    affected
  )
  useEffect(() => {
    if (localPortrait) return () => URL.revokeObjectURL(localPortrait)
  }, [localPortrait])
  const dirty =
    !!file ||
    intro !== (profile.draft?.introduction ?? "") ||
    quote !== (profile.draft?.quote ?? "")
  const pending = save.isPending || action.isPending
  function restore(next: { intro: string; quote: string; file: File | null }) {
    setIntro(next.intro)
    setQuote(next.quote)
    setFile(next.file)
    setLocalPortrait(next.file ? URL.createObjectURL(next.file) : "")
    if (portraitInput.current) portraitInput.current.value = ""
    setValidation("")
    save.reset()
  }
  const changes = {
    dirty,
    discard() {
      restore({
        intro: profile.draft?.introduction ?? "",
        quote: profile.draft?.quote ?? "",
        file: null,
      })
      return () => restore({ intro, quote, file })
    },
  }
  // Reviewers can publish directly, except a submission still awaiting their
  // review (reviewed below) or the version that is already live.
  const canPublishNow =
    Boolean(adminId) &&
    editing &&
    !(profile.review_status === "PENDING" && !dirty) &&
    !(
      profile.review_status === "APPROVED" &&
      profile.visibility === "PUBLISHED" &&
      !dirty
    )
  const withinLimits = intro.length <= 300 && quote.length <= 160
  const canSave =
    withinLimits && (dirty || Boolean(avatarId && profile.draft?.introduction))
  function saveChanges() {
    if (fieldsLocked || pending || !canSave) return
    setValidation("")
    void save.mutateAsync().catch(() => undefined)
  }
  const readyToSubmit = Boolean(
    intro.trim() && (file || avatarId || profile.draft?.portrait_file_id)
  )
  const revision = showPublished ? profile.published : profile.draft
  const portraitPath = revision?.portrait_file_id
    ? `${profileBase(adminId)}/portraits/${revision.id}`
    : !showPublished && avatarId
      ? avatarPath
      : ""
  return (
    <div className="space-y-6">
      <div className="grid min-w-0 gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,360px)] lg:items-start">
        <div className="min-w-0 space-y-6">
          <section
            className="space-y-5 border-b pb-5"
            aria-label="Coordinator details"
          >
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex min-w-0 items-center gap-3">
                <ReviewAvatar
                  name={profile.name}
                  fileId={profile.avatar_file_id}
                  path={avatarPath}
                  size="lg"
                  className="shrink-0"
                />
                <div className="min-w-0">
                  <h2 className="text-base font-semibold break-words">
                    {profile.name}
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Coordinator
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <StatusBadge>
                  {profile.visibility === "PUBLISHED"
                    ? "Published"
                    : "Not published"}
                </StatusBadge>
                <StatusBadge>{reviewLabels[profile.review_status]}</StatusBadge>
              </div>
            </div>
            <div className="space-y-2">
              <h3 className="text-xs font-medium text-muted-foreground">
                Current assignments
              </h3>
              <ul className="space-y-2">
                {profile.assignments.map((assignment, index) => (
                  <li key={index} className="text-sm">
                    <span className="font-medium">{assignment.role}</span>
                    <span className="text-muted-foreground">
                      {" "}
                      ·{" "}
                      {[assignment.organization, assignment.dzongkhag]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </section>
          {profile.draft?.feedback && (
            <div className="rounded-lg border bg-muted/30 p-4">
              <h3 className="font-medium">Review feedback</h3>
              <p className="mt-2 text-sm whitespace-pre-line">
                {profile.draft.feedback}
              </p>
            </div>
          )}
          <form
            id="public-coordinator-profile-form"
            className="min-w-0 space-y-6"
            onSubmit={(event) => {
              event.preventDefault()
              saveChanges()
            }}
          >
            <div className="space-y-3">
              <Label htmlFor="public-portrait">Public portrait</Label>
              <div className="flex flex-wrap items-center gap-4">
                {avatarId && !file && (
                  <ReviewAvatar
                    name={profile.name}
                    fileId={avatarId}
                    path={avatarPath}
                    size="lg"
                  />
                )}
                <div className="space-y-1">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={fieldsLocked || pending}
                    onClick={() => portraitInput.current?.click()}
                  >
                    <Upload />{" "}
                    {file || profile.draft?.portrait_file_id || avatarId
                      ? "Change portrait"
                      : "Choose portrait"}
                  </Button>
                  <p className="text-xs text-muted-foreground">
                    {file
                      ? file.name
                      : avatarId
                        ? "Using account photo · JPEG or PNG, up to 5 MB"
                        : profile.draft?.portrait_file_id
                          ? "Portrait attached · JPEG or PNG, up to 5 MB"
                          : "JPEG or PNG, up to 5 MB"}
                  </p>
                </div>
              </div>
              <Input
                ref={portraitInput}
                id="public-portrait"
                type="file"
                className="sr-only"
                accept="image/jpeg,image/png"
                disabled={fieldsLocked || pending}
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
                  setLocalPortrait(URL.createObjectURL(next))
                  setShowPublished(false)
                }}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="public-introduction">Short introduction</Label>
              <Textarea
                id="public-introduction"
                value={intro}
                maxLength={Math.max(
                  300,
                  profile.draft?.introduction.length ?? 0
                )}
                rows={5}
                disabled={fieldsLocked || pending}
                onChange={(event) => {
                  setIntro(event.target.value)
                  setShowPublished(false)
                }}
              />
              <p className="text-xs text-muted-foreground">
                {intro.length}/300 characters
              </p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="public-quote">Quote (optional)</Label>
              <Textarea
                id="public-quote"
                value={quote}
                maxLength={Math.max(160, profile.draft?.quote?.length ?? 0)}
                rows={3}
                disabled={fieldsLocked || pending}
                onChange={(event) => {
                  setQuote(event.target.value)
                  setShowPublished(false)
                }}
              />
              <p className="text-xs text-muted-foreground">
                {quote.length}/160 characters
              </p>
            </div>
            {validation && (
              <p role="alert" className="text-sm text-destructive">
                {validation}
              </p>
            )}
          </form>
        </div>
        <div className="w-full max-w-sm space-y-3">
          {profile.published && (
            <div className="flex justify-end">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setShowPublished(!showPublished)}
              >
                {showPublished ? "View draft" : "View published"}
              </Button>
            </div>
          )}
          {!withinLimits && (
            <p role="alert" className="text-sm text-destructive">
              Shorten the introduction to 300 characters and the quote to 160
              characters before saving.
            </p>
          )}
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
      </div>
      {canEdit && (
        <div
          id="publication-actions"
          className="scroll-mt-20 space-y-4 border-t pt-5"
        >
          {(!adminId ||
            dirty ||
            !editing ||
            canPublishNow ||
            profile.visibility === "PUBLISHED") && (
            <div className="flex flex-wrap justify-end gap-2">
              {!editing && (
                <Button variant="outline" onClick={() => setEditing(true)}>
                  Edit profile
                </Button>
              )}
              {!adminId && !dirty && canSave && (
                <Button
                  variant="outline"
                  disabled={pending}
                  onClick={saveChanges}
                >
                  Save draft
                </Button>
              )}
              {!adminId && (
                <Button
                  disabled={
                    pending ||
                    !withinLimits ||
                    !readyToSubmit ||
                    (profile.review_status === "PENDING" && !dirty) ||
                    (profile.review_status === "APPROVED" &&
                      profile.visibility === "PUBLISHED" &&
                      !dirty)
                  }
                  onClick={() => setConfirm("submit")}
                >
                  Submit for review
                </Button>
              )}
              {canPublishNow && (
                <Button
                  disabled={pending || !withinLimits || !readyToSubmit}
                  onClick={() => setConfirm("publish-now")}
                >
                  {dirty ? "Save and publish" : "Publish now"}
                </Button>
              )}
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
          )}
          {!readyToSubmit && (!adminId || canPublishNow) && (
            <p className="text-sm text-muted-foreground">
              {adminId
                ? "Add a portrait and introduction to publish this profile."
                : "Add a portrait and introduction to submit your profile."}
            </p>
          )}
          {!adminId && profile.review_status === "PENDING" && dirty && (
            <p className="text-sm text-muted-foreground">
              Saving changes withdraws your submission until you submit again.
            </p>
          )}
          {adminId && profile.review_status === "PENDING" && (
            <div className="space-y-3">
              <h2 className="font-medium">Review submission</h2>
              {dirty && (
                <p className="text-sm text-muted-foreground">
                  Save or discard your edits before reviewing the submitted
                  profile.
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button
                  disabled={pending || dirty}
                  onClick={() => setConfirm("publish")}
                >
                  Publish
                </Button>
                <Button
                  variant="outline"
                  disabled={pending || dirty}
                  onClick={() => setConfirm("request-changes")}
                >
                  Request changes
                </Button>
                <Button
                  variant="outline"
                  disabled={pending || dirty}
                  onClick={() => setConfirm("reject")}
                >
                  Reject
                </Button>
              </div>
            </div>
          )}
          {confirm && (
            <ReviewConfirmation
              title={
                confirm === "request-changes"
                  ? "Request changes"
                  : confirm === "reject"
                    ? "Reject profile"
                    : confirm === "publish" || confirm === "publish-now"
                      ? "Publish profile"
                      : confirm === "hide"
                        ? "Unpublish profile"
                        : "Submit profile"
              }
              description={
                confirm === "hide"
                  ? "The profile will be hidden and any pending submission withdrawn."
                  : confirm === "publish-now"
                    ? "This version will appear on the public website straight away, without waiting for the coordinator to submit it."
                    : confirm === "publish"
                      ? "This version will appear on the public website."
                      : confirm === "request-changes" || confirm === "reject"
                        ? "Your feedback will be shared with the coordinator."
                        : "Send this profile for review."
              }
              confirmLabel={
                confirm === "request-changes"
                  ? "Request changes"
                  : confirm === "reject"
                    ? "Reject"
                    : confirm === "publish" || confirm === "publish-now"
                      ? "Publish"
                      : confirm === "hide"
                        ? "Unpublish"
                        : "Submit"
              }
              withComment={
                confirm === "request-changes" || confirm === "reject"
              }
              reasonRequired={
                confirm === "request-changes" || confirm === "reject"
              }
              commentLabel="Feedback"
              pending={pending}
              onConfirm={(feedback) => {
                if (
                  (confirm === "request-changes" || confirm === "reject") &&
                  feedback.trim().length < 3
                ) {
                  return Promise.reject(
                    new Error("Enter at least three characters of feedback.")
                  )
                }
                return action.mutateAsync({ value: confirm, feedback })
              }}
              onCancel={() => setConfirm(null)}
            />
          )}
        </div>
      )}
      <Accordion className="border-t">
        <AccordionItem value="history">
          <AccordionTrigger>Publication history</AccordionTrigger>
          <AccordionContent>
            {!profile.history.length ? (
              <p className="text-sm text-muted-foreground">No changes yet.</p>
            ) : (
              <ol className="divide-y">
                {profile.history.map((item) => (
                  <li key={item.id} className="py-3 text-sm">
                    <p>
                      {historyLabels[item.action] ??
                        item.action.replaceAll("_", " ").toLowerCase()}{" "}
                      · {new Date(item.created_at).toLocaleString()}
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
          </AccordionContent>
        </AccordionItem>
      </Accordion>
      {canEdit && (
        <FormActions
          changes={changes}
          pending={pending}
          disabled={!canSave}
          submitLabel={adminId ? "Save changes" : "Save draft"}
          onSave={saveChanges}
        />
      )}
    </div>
  )
}
