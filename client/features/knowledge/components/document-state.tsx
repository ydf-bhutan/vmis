"use client"

import { useEffect, useState } from "react"
import { CircleAlert, CircleCheck, Info, LoaderCircle } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { problemOf, warningText } from "../lib/wording"
import type { KnowledgeDocument, KnowledgeVersion } from "../types/knowledge"

const SLOW_MS = 2 * 60 * 1000

/** True once reading has taken longer than it normally does. */
function useSlow(version: KnowledgeVersion) {
  const [slow, setSlow] = useState(false)
  // A second attempt starts later than the version itself.
  const first = version.processed_at === null
  useEffect(() => {
    const already = first ? Date.now() - Date.parse(version.created_at) : 0
    const timer = window.setTimeout(
      () => setSlow(true),
      Math.max(0, SLOW_MS - already)
    )
    return () => window.clearTimeout(timer)
  }, [first, version.created_at])
  return slow
}

function Reading({ version }: { version: KnowledgeVersion }) {
  const slow = useSlow(version)
  return (
    <Alert role="status">
      <LoaderCircle
        aria-hidden="true"
        className="animate-spin motion-reduce:animate-none"
      />
      <AlertTitle>Reading version {version.number}</AlertTitle>
      <AlertDescription>
        {slow
          ? "This is taking longer than usual. The document is safe and waits for its turn. If nothing changes in an hour, ask your system administrator to check that the Knowledge Base worker is running."
          : "This usually takes less than a minute. You can leave this page; reading continues."}
      </AlertDescription>
    </Alert>
  )
}

/** Where the newest version stands, and the next step. */
export function DocumentState({
  document,
  canManage,
  busy,
  onRetry,
}: {
  document: KnowledgeDocument
  canManage: boolean
  busy: boolean
  onRetry: () => void
}) {
  const version = document.latest_version
  if (document.status === "ARCHIVED")
    return (
      <Alert role="status">
        <Info aria-hidden="true" />
        <AlertTitle>Vimo does not use this document</AlertTitle>
        <AlertDescription>
          It is archived.{canManage ? " Restore it to use it again." : ""}
        </AlertDescription>
      </Alert>
    )
  const inUse = document.versions.find(
    (item) => item.id === document.published_version_id
  )
  const meanwhile = inUse
    ? ` Vimo still answers from version ${inUse.number}.`
    : ""
  if (version.status === "PROCESSING")
    return <Reading key={version.id} version={version} />
  if (version.status === "FAILED") {
    const problem = problemOf(version.error_code)
    return (
      <Alert>
        <CircleAlert aria-hidden="true" />
        <AlertTitle>{problem.title}</AlertTitle>
        <AlertDescription>
          {problem.help}
          {meanwhile}
          {canManage && problem.retry && (
            <span className="mt-3 block">
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                onClick={onRetry}
              >
                Try again
              </Button>
            </span>
          )}
        </AlertDescription>
      </Alert>
    )
  }
  if (version.id === document.published_version_id)
    return (
      <Alert role="status">
        <CircleCheck aria-hidden="true" />
        <AlertTitle>Vimo answers from this document</AlertTitle>
        <AlertDescription>
          Edit it to add a newer version. The current one stays in use until you
          publish the new one.
        </AlertDescription>
      </Alert>
    )
  return (
    <Alert role="status">
      <Info aria-hidden="true" />
      <AlertTitle>Check the text, then publish</AlertTitle>
      <AlertDescription>
        Below is what Vimo will read from version {version.number}. Compare
        tables and numbers with the original
        {canManage && version.file_name
          ? ", and use Edit text to fix what is missing or wrong."
          : "."}
        {meanwhile || " Vimo cannot use it until you publish it."}
      </AlertDescription>
    </Alert>
  )
}

export function VersionWarnings({ version }: { version: KnowledgeVersion }) {
  if (!version.warnings.length) return null
  return (
    <Alert role="status">
      <CircleAlert aria-hidden="true" />
      <AlertTitle>Check these before publishing</AlertTitle>
      <AlertDescription>
        <ul className="list-disc space-y-1 pl-4">
          {version.warnings.map((warning) => (
            <li key={warning.code}>{warningText(warning)}</li>
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  )
}
