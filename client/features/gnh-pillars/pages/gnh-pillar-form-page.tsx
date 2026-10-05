"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Heart } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { DescriptionEditor } from "@/features/gnh-pillars/components/description-editor"
import { useDemoGnhPillars } from "@/features/gnh-pillars/hooks/use-demo-gnh-pillars"
import { saveDemoGnhPillar } from "@/features/gnh-pillars/lib/demo-gnh-pillar-storage"
import type { GnhPillar } from "@/features/gnh-pillars/types/gnh-pillar"

function GnhPillarForm({ gnhPillar }: { gnhPillar?: GnhPillar }) {
  const router = useRouter()
  const [name, setName] = useState(gnhPillar?.name ?? "")
  const [html, setHtml] = useState(gnhPillar?.descriptionHtml ?? "")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setSaving(true)
    try {
      saveDemoGnhPillar(
        { name, description: "", descriptionHtml: html },
        gnhPillar?.id
      )
      toast.success(
        gnhPillar
          ? "GNH pillar updated in demo records."
          : "GNH pillar added to demo records."
      )
      router.push("/dashboard/gnh-pillars")
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to save this GNH pillar. Please try again."
      )
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="gnh-pillar-name">GNH Pillar Name</Label>
        <Input
          id="gnh-pillar-name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Name"
          required
          maxLength={120}
          aria-describedby={error ? "gnh-pillar-form-error" : undefined}
          className="h-10 bg-card"
        />
      </div>
      <div className="space-y-2">
        <Label
          id="gnh-pillar-description-label"
          htmlFor="gnh-pillar-description"
        >
          GNH Pillar Description
        </Label>
        <DescriptionEditor
          initialHtml={gnhPillar?.descriptionHtml ?? ""}
          onChange={setHtml}
          invalid={Boolean(error)}
        />
      </div>
      {error ? (
        <p
          id="gnh-pillar-form-error"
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
          render={<Link href="/dashboard/gnh-pillars" />}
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
          {saving ? "Saving..." : gnhPillar ? "Save Changes" : "Add Pillar"}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Demo mode · Changes are saved in this browser.
      </p>
    </form>
  )
}

export function GnhPillarFormPage({ mode }: { mode: "create" | "edit" }) {
  const params = useParams<{ pillarId: string }>()
  const gnhPillars = useDemoGnhPillars()
  const gnhPillar =
    mode === "edit"
      ? gnhPillars?.find((item) => item.id === params.pillarId)
      : undefined
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/gnh-pillars" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      {mode === "edit" && gnhPillars === null ? (
        <div role="status" aria-label="Loading GNH" className="space-y-4">
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : mode === "edit" && !gnhPillar ? (
        <div>
          <h1 className="text-xl font-semibold">GNH pillar not found</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This GNH pillar may have been deleted from the demo records.
          </p>
        </div>
      ) : (
        <>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
            <Heart className="size-5" />
            {mode === "edit" ? "Edit GNH Pillar" : "Add GNH Pillar"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "edit"
              ? "Update the name and description of this Gross National Happiness pillar."
              : "Enter the name and description of the Gross National Happiness pillar."}
          </p>
          <GnhPillarForm key={gnhPillar?.id ?? "new"} gnhPillar={gnhPillar} />
        </>
      )}
    </main>
  )
}
