"use client"
import { useId } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Choice } from "@/features/locations/components/management-controls"
import { publicCatalog } from "@/features/registration/api/registration-api"
import type { DirectoryItem } from "@/features/registration/types/api"
import type { Portfolio } from "../types"
import type { ProgrammeDraft } from "../lib/programme-draft"

export function ProgrammeFields({
  data,
  draft,
  onChange,
  disabled = false,
}: {
  data: Portfolio
  draft: ProgrammeDraft
  onChange: (field: keyof ProgrammeDraft, value: string) => void
  disabled?: boolean
}) {
  const id = useId(),
    p = data.participation
  const { term, qualification, education, interests } = draft
  const setTerm = (v: string) => onChange("term", v)
  const setQualification = (v: string) => onChange("qualification", v)
  const setEducation = (v: string) => onChange("education", v)
  const showTerm =
    data.roles.some((role) => role.code === "VOLUNTEER") ||
    Boolean(p?.volunteer_term_id)
  const qualifications = useQuery({
    queryKey: ["public", "qualifications"],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>("/public/qualifications", signal),
    staleTime: 60_000,
  })
  const terms = useQuery({
    queryKey: ["public", "volunteer-terms"],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>("/public/volunteer-terms", signal),
    staleTime: 60_000,
    enabled: showTerm,
  })
  const available = terms.data ?? []
  const availableQualifications = qualifications.data ?? []
  const qualificationOptions =
    p?.qualification_id &&
    p.qualification &&
    !availableQualifications.some((row) => row.id === p.qualification_id)
      ? [
          { id: p.qualification_id, name: `${p.qualification} (current)` },
          ...availableQualifications,
        ]
      : availableQualifications
  const options =
    p?.volunteer_term_id &&
    p.volunteer_term &&
    !available.some((t) => t.id === p.volunteer_term_id)
      ? [
          { id: p.volunteer_term_id, name: `${p.volunteer_term} (current)` },
          ...available,
        ]
      : available
  return (
    <>
      <Choice
        label="Highest qualification"
        value={qualification || "none"}
        onChange={(value) => setQualification(value === "none" ? "" : value)}
        options={[
          { value: "none", label: "Not specified" },
          ...qualificationOptions.map((row) => ({
            value: row.id,
            label: row.name,
          })),
        ]}
        disabled={
          qualifications.isPending || qualifications.isError || disabled
        }
      />
      {qualifications.isError && (
        <p role="alert" className="text-sm text-destructive">
          Qualifications could not be loaded.{" "}
          <Button
            type="button"
            variant="ghost"
            onClick={() => void qualifications.refetch()}
          >
            Try again
          </Button>
        </p>
      )}
      {showTerm && (
        <Choice
          label="Volunteer term"
          value={term || "none"}
          onChange={(v) => setTerm(v === "none" ? "" : v)}
          options={[
            { value: "none", label: "Not specified" },
            ...options.map((t) => ({ value: t.id, label: t.name })),
          ]}
          disabled={terms.isPending || terms.isError || disabled}
        />
      )}
      {showTerm && terms.isError && (
        <p role="alert" className="text-sm text-destructive">
          Terms could not be loaded.{" "}
          <Button
            type="button"
            variant="ghost"
            onClick={() => void terms.refetch()}
          >
            Try again
          </Button>
        </p>
      )}
      <div className="space-y-2">
        <Label htmlFor={`${id}-education`}>Education and experience</Label>
        <Textarea
          id={`${id}-education`}
          value={education}
          onChange={(e) => setEducation(e.target.value)}
          maxLength={2000}
          disabled={disabled}
        />
      </div>
      {(
        [
          [
            "interests",
            "Interests",
            interests,
            (value: string) => onChange("interests", value),
          ],
        ] as const
      ).map(([key, label, value, setValue]) => (
        <div className="space-y-2" key={key}>
          <Label htmlFor={`${id}-${key}`}>{label}</Label>
          <Input
            id={`${id}-${key}`}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            maxLength={5000}
            disabled={disabled}
          />
          <p className="text-xs text-muted-foreground">
            Separate entries with commas.
          </p>
        </div>
      ))}
    </>
  )
}
