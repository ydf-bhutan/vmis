"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Goal } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { DescriptionEditor } from "@/features/focus-areas/components/description-editor"
import { useDemoFocusAreas } from "@/features/focus-areas/hooks/use-demo-focus-areas"
import { saveDemoFocusArea } from "@/features/focus-areas/lib/demo-focus-area-storage"
import type { FocusArea } from "@/features/focus-areas/types/focus-area"

function FocusAreaForm({ focusArea }: { focusArea?: FocusArea }) {
  const router = useRouter()
  const [name, setName] = useState(focusArea?.name ?? "")
  const [html, setHtml] = useState(focusArea?.descriptionHtml ?? "")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setSaving(true)
    try {
      saveDemoFocusArea(
        { name, description: "", descriptionHtml: html },
        focusArea?.id
      )
      toast.success(
        focusArea
          ? "Focus area updated in demo records."
          : "Focus area added to demo records."
      )
      router.push("/dashboard/focus-areas")
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to save this focus area. Please try again."
      )
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="focus-area-name">Focus Area Name</Label>
        <Input
          id="focus-area-name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Name"
          required
          maxLength={120}
          aria-describedby={error ? "focus-area-form-error" : undefined}
          className="h-10 bg-card"
        />
      </div>
      <div className="space-y-2">
        <Label
          id="focus-area-description-label"
          htmlFor="focus-area-description"
        >
          Focus Area Description
        </Label>
        <DescriptionEditor
          initialHtml={focusArea?.descriptionHtml ?? ""}
          onChange={setHtml}
          invalid={Boolean(error)}
        />
      </div>
      {error ? (
        <p
          id="focus-area-form-error"
          role="alert"
          className="text-sm text-destructive"
        >
          {error}
        </p>
      ) : null}
      <div className="flex justify-end gap-2">
        <Button
          type="button"
          nativeButton={false}
          render={<Link href="/dashboard/focus-areas" />}
          variant="outline"
          className="h-9 bg-card"
        >
          Cancel
        </Button>
        <Button
          type="submit"
          disabled={saving}
          className="h-9 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
        >
          {saving ? "Saving..." : focusArea ? "Save Changes" : "Add Focus Area"}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Demo mode · Changes are saved in this browser.
      </p>
    </form>
  )
}

export function FocusAreaFormPage({ mode }: { mode: "create" | "edit" }) {
  const params = useParams<{ areaId: string }>()
  const focusAreas = useDemoFocusAreas()
  const focusArea =
    mode === "edit"
      ? focusAreas?.find((item) => item.id === params.areaId)
      : undefined
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/focus-areas" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      {mode === "edit" && focusAreas === null ? (
        <div
          role="status"
          aria-label="Loading Focus Areas"
          className="space-y-4"
        >
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : mode === "edit" && !focusArea ? (
        <div>
          <h1 className="text-xl font-semibold">Focus area not found</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This focus area may have been deleted from the demo records.
          </p>
        </div>
      ) : (
        <>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
            <Goal className="size-5" />
            {mode === "edit" ? "Edit Focus Area" : "Add Focus Area"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "edit"
              ? "Update the name and description of this focus area."
              : "Enter the name and description of the focus area."}
          </p>
          <FocusAreaForm key={focusArea?.id ?? "new"} focusArea={focusArea} />
        </>
      )}
    </main>
  )
}
