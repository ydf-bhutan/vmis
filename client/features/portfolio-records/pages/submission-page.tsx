"use client"
import { useEffect, useRef, useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { useMutation } from "@tanstack/react-query"
import { BadgeCheck, Trophy } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import {
  ReviewConfirmation as ActionDialog,
  QueryState,
} from "@/features/management/components/workflow-ui"
import { ReviewContent } from "@/features/management/components/review-reason"
import { managementError } from "@/features/management/lib/workflow"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { DocumentUpload } from "@/features/registration/components/document-upload"
import {
  uploadDocument,
  setRegistrationOwner,
} from "@/features/registration/api/registration-api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  apiFieldErrors,
  focusFormError,
  zodFieldErrors,
} from "@/lib/api/form-errors"
import {
  useAchievementCategories,
  useEvidenceRecord,
  useRefreshEvidence,
  useReviewPolicies,
} from "../hooks"
import { submissionSchema } from "../schemas"
import { SkillPicker } from "../components/skill-picker"
import {
  submitRecord,
  workspacePath,
  type EvidenceRecord,
  type RecordKind,
} from "../api"

export function PortfolioSubmissionPage({
  id,
  kind = "SKILL",
}: {
  id?: string
  kind?: RecordKind
}) {
  const query = useEvidenceRecord(id ?? "", false)
  return (
    <PermissionGate
      permissions={["profile.read", "profile.update", "files.upload"]}
    >
      <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
        {id ? (
          <QueryState
            loading={query.isPending}
            error={query.data ? undefined : query.error}
            retry={() => void query.refetch()}
          >
            {query.data && (
              <SubmissionForm
                key={query.data.id}
                row={query.data}
                kind={query.data.kind}
              />
            )}
          </QueryState>
        ) : (
          <SubmissionForm kind={kind} />
        )}
      </main>
    </PermissionGate>
  )
}
function SubmissionForm({
  row: initialRow,
  kind,
}: {
  row?: EvidenceRecord
  kind: RecordKind
}) {
  const [row] = useState(initialRow)
  const router = useRouter(),
    user = useCurrentUser(),
    refresh = useRefreshEvidence()
  const [form, setForm] = useState({
    kind,
    skill_id: row?.skill_id ?? "",
    category_id: row?.category_id ?? "",
    title: row?.title ?? "",
    issuer: row?.issuer ?? "",
    achieved_on: row?.achieved_on ?? "",
    description: row?.description ?? "",
  })
  const [initial] = useState(JSON.stringify(form)),
    requestId = useRef(crypto.randomUUID())
  const [skillName, setSkillName] = useState(row?.skill_name ?? ""),
    [file, setFile] = useState<File | null>(null),
    [errors, setErrors] = useState<Record<string, string>>({}),
    [leave, setLeave] = useState(false)
  const categories = useAchievementCategories(kind === "ACHIEVEMENT")
  const policies = useReviewPolicies()
  const rules = policies.data?.policies.find((p) => p.kind === kind)
  const verificationRequired = rules?.verification_required !== false
  const policyReady = policies.isSuccess && Boolean(rules)
  const canEdit = !row || ["REVISION_REQUIRED", "REJECTED"].includes(row.status)
  const dirty = JSON.stringify(form) !== initial || Boolean(file)
  useEffect(() => {
    if (!dirty) return
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ""
    }
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])
  const mutation = useMutation({
    mutationFn: async () => {
      setRegistrationOwner(user.data!.id)
      const data = submissionSchema.parse({
        ...form,
        title: kind === "SKILL" ? skillName : form.title,
      })
      const documentId = file
        ? await uploadDocument(file, "PORTFOLIO_EVIDENCE", user.data!.id)
        : row!.document_file_id
      return submitRecord(
        {
          ...data,
          skill_id: kind === "SKILL" ? data.skill_id : null,
          category_id: kind === "ACHIEVEMENT" ? data.category_id : null,
          achieved_on: data.achieved_on || null,
          document_file_id: documentId,
        },
        requestId.current,
        row
      )
    },
    onSuccess: async (result) => {
      await refresh()
      toast.success(
        result.status === "PUBLISHED"
          ? "Your entry was added to your profile without review."
          : "Your submission is awaiting review."
      )
      router.push(`${workspacePath(false)}/${result.id}`)
    },
    onError: (error) => {
      const mapped = apiFieldErrors(error)
      setErrors(mapped)
      focusFormError(mapped)
    },
  })
  function change(name: string, value: string) {
    setForm((f) => ({ ...f, [name]: value }))
    setErrors((e) => ({ ...e, [name]: "" }))
  }
  function close() {
    if (dirty) setLeave(true)
    else
      router.push(
        row ? `${workspacePath(false)}/${row.id}` : workspacePath(false)
      )
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    if (mutation.isPending || !policyReady) return
    const parsed = submissionSchema.safeParse({
      ...form,
      title: kind === "SKILL" ? skillName : form.title,
    })
    const found = parsed.success ? {} : zodFieldErrors(parsed.error)
    if (!file && !row?.document_file_id)
      found.document_file_id =
        "Attach a PDF certificate or supporting document."
    const category = categories.data?.find((c) => c.id === form.category_id)
    if (!row && category && category.used >= category.entry_limit)
      found.category_id =
        "This category is full. Withdraw an entry before adding another."
    setErrors(found)
    if (Object.values(found).some(Boolean)) {
      focusFormError(found)
      return
    }
    mutation.mutate()
  }
  const selectedCategory = categories.data?.find(
    (c) => c.id === form.category_id
  )
  return (
    <CatalogEditorSection
      title={`${row ? "Update" : "Add"} ${kind === "SKILL" ? "skill" : "achievement"}`}
      description={
        kind === "SKILL"
          ? "Choose a skill from the catalog and provide evidence for review."
          : "Share a certificate or award with supporting evidence."
      }
      icon={kind === "SKILL" ? BadgeCheck : Trophy}
      onClose={close}
      pending={mutation.isPending}
    >
      {!canEdit ? (
        <p className="text-sm text-muted-foreground">
          This submission cannot be edited in its current state.
        </p>
      ) : (
        <form noValidate onSubmit={submit} className="space-y-6">
          {row?.review_comment && (
            <section className="space-y-2 border-b pb-5">
              <h2 className="text-sm font-semibold">Review feedback</h2>
              <ReviewContent
                html={row.review_comment_html}
                text={row.review_comment}
              />
            </section>
          )}
          <p className="text-xs text-muted-foreground">
            Fields marked * are required. Your evidence is private.
          </p>
          <QueryState
            loading={policies.isPending}
            error={policies.error}
            retry={() => void policies.refetch()}
          />
          {rules && (
            <p className="text-sm leading-6 text-muted-foreground">
              {verificationRequired
                ? `This entry appears on your profile after verification by ${rules.review_destination === "ADMIN" ? "an administrator" : rules.review_destination === "AREA_COORDINATOR" ? "your Dzongkhag coordinator (or an administrator if unavailable)" : rules.review_destination === "ORGANIZATION_COORDINATOR" ? "your Organization / Institution coordinator (or an administrator if unavailable)" : "your relevant coordinator (or an administrator if unavailable)"}.`
                : "Verification is not required. This entry will appear on your profile immediately and be marked as not reviewed."}
            </p>
          )}
          {kind === "SKILL" ? (
            <SkillPicker
              value={form.skill_id}
              name={skillName}
              disabled={mutation.isPending || Boolean(row)}
              error={errors.skill_id}
              onChange={(id, name) => {
                change("skill_id", id)
                setSkillName(name)
                setErrors((e) => ({ ...e, title: "" }))
              }}
            />
          ) : (
            <>
              <QueryState
                error={categories.error}
                retry={() => void categories.refetch()}
              />
              <RegistrationField
                name="category_id"
                label="Category"
                value={form.category_id}
                onChange={change}
                required
                error={errors.category_id}
                disabled={
                  mutation.isPending || categories.isPending || Boolean(row)
                }
                options={[
                  ...(row?.category_id &&
                  !categories.data?.some((c) => c.id === row.category_id)
                    ? [
                        {
                          value: row.category_id,
                          label: `${row.category_name ?? "Current category"} (unavailable)`,
                        },
                      ]
                    : []),
                  ...(categories.data ?? []).map((c) => ({
                    value: c.id,
                    label: `${c.name} (${c.used} of ${c.entry_limit} used)`,
                  })),
                ]}
                description={
                  selectedCategory?.description ??
                  "Pending, returned and approved entries count toward the category limit."
                }
              />
              <RegistrationField
                name="title"
                label="Achievement title"
                value={form.title}
                onChange={change}
                required
                maxLength={200}
                error={errors.title}
                disabled={mutation.isPending}
                placeholder="For example, inter-school debate winner"
              />
            </>
          )}
          <div className="grid gap-5 sm:grid-cols-2">
            <RegistrationField
              name="issuer"
              label={kind === "ACHIEVEMENT" ? "Awarded by" : "Issued by"}
              description="Organization / Institution or person named on your certificate."
              value={form.issuer}
              onChange={change}
              required={kind === "ACHIEVEMENT"}
              optional={kind === "SKILL"}
              maxLength={200}
              error={errors.issuer}
              disabled={mutation.isPending}
            />
            <RegistrationField
              name="achieved_on"
              label={kind === "SKILL" ? "Date obtained" : "Achievement date"}
              value={form.achieved_on}
              onChange={change}
              type="date"
              required={kind === "ACHIEVEMENT"}
              optional={kind === "SKILL"}
              error={errors.achieved_on}
              disabled={mutation.isPending}
            />
          </div>
          <RegistrationField
            name="description"
            label="Details"
            value={form.description}
            onChange={change}
            type="textarea"
            optional
            maxLength={2000}
            description="Briefly explain what you learned or achieved."
            error={errors.description}
            disabled={mutation.isPending}
          />
          <div data-field-name="document_file_id">
            <DocumentUpload
              id="document_file_id"
              label="Certificate or supporting evidence"
              required
              file={file}
              savedFileName={!file ? row?.document_name : undefined}
              onChange={(f) => {
                setFile(f)
                setErrors((e) => ({ ...e, document_file_id: "" }))
              }}
              error={errors.document_file_id}
              disabled={mutation.isPending}
            />
          </div>
          {mutation.error && (
            <p role="alert" className="text-sm text-destructive">
              {managementError(mutation.error)}
              {(mutation.error as { status?: number }).status === 409
                ? " Reload the submission to see the latest status."
                : ""}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-3 border-t pt-5">
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending}
              onClick={close}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              loading={mutation.isPending}
              disabled={!policyReady}
            >
              {verificationRequired
                ? row
                  ? "Resubmit for review"
                  : "Submit for review"
                : "Add to profile"}
            </Button>
          </div>
        </form>
      )}
      {leave && (
        <ActionDialog
          title="Leave this form?"
          description="Your unsent changes will be lost."
          confirmLabel="Leave form"
          withComment={false}
          pending={false}
          onCancel={() => setLeave(false)}
          onConfirm={async () => {
            setLeave(false)
            router.push(
              row ? `${workspacePath(false)}/${row.id}` : workspacePath(false)
            )
          }}
        />
      )}
    </CatalogEditorSection>
  )
}
