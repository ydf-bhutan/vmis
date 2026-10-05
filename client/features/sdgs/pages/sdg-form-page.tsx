"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, Globe } from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { DescriptionEditor } from "@/features/sdgs/components/description-editor"
import { useDemoSdgs } from "@/features/sdgs/hooks/use-demo-sdgs"
import { saveDemoSdg } from "@/features/sdgs/lib/demo-sdg-storage"
import type { Sdg } from "@/features/sdgs/types/sdg"

function SdgForm({ sdg }: { sdg?: Sdg }) {
  const router = useRouter()
  const [name, setName] = useState(sdg?.name ?? "")
  const [html, setHtml] = useState(sdg?.descriptionHtml ?? "")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setSaving(true)
    try {
      saveDemoSdg({ name, description: "", descriptionHtml: html }, sdg?.id)
      toast.success(
        sdg ? "SDG updated in demo records." : "SDG added to demo records."
      )
      router.push("/dashboard/sdgs")
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Unable to save this SDG. Please try again."
      )
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="mt-7 space-y-5">
      <div className="space-y-2">
        <Label htmlFor="sdg-name">SDG Name</Label>
        <Input
          id="sdg-name"
          name="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Name"
          required
          maxLength={120}
          aria-describedby={error ? "sdg-form-error" : undefined}
          className="h-10 bg-card"
        />
      </div>
      <div className="space-y-2">
        <Label id="sdg-description-label" htmlFor="sdg-description">
          SDG description
        </Label>
        <DescriptionEditor
          initialHtml={sdg?.descriptionHtml ?? ""}
          onChange={setHtml}
          invalid={Boolean(error)}
        />
      </div>
      {error ? (
        <p
          id="sdg-form-error"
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
          render={<Link href="/dashboard/sdgs" />}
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
          {saving ? "Saving..." : sdg ? "Save Changes" : "Add SDG"}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Demo mode · Changes are saved in this browser.
      </p>
    </form>
  )
}

export function SdgFormPage({ mode }: { mode: "create" | "edit" }) {
  const params = useParams<{ sdgId: string }>()
  const sdgs = useDemoSdgs()
  const sdg =
    mode === "edit" ? sdgs?.find((item) => item.id === params.sdgId) : undefined
  return (
    <main className="mx-auto w-full max-w-[900px] p-5 sm:p-7 lg:p-10">
      <Button
        nativeButton={false}
        render={<Link href="/dashboard/sdgs" />}
        variant="outline"
        size="sm"
        className="mb-5 gap-2 bg-card"
      >
        <ArrowLeft className="size-3.5" />
        Back
      </Button>
      {mode === "edit" && sdgs === null ? (
        <div role="status" aria-label="Loading SDG" className="space-y-4">
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : mode === "edit" && !sdg ? (
        <div>
          <h1 className="text-xl font-semibold">SDG not found</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This SDG may have been deleted from the demo records.
          </p>
        </div>
      ) : (
        <>
          <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
            <Globe className="size-5" />
            {mode === "edit" ? "Edit SDG" : "Add SDG"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "edit"
              ? "Update the name and description of this Sustainable Development Goal."
              : "Enter the name and description of the Sustainable Development Goal."}
          </p>
          <SdgForm key={sdg?.id ?? "new"} sdg={sdg} />
        </>
      )}
    </main>
  )
}
