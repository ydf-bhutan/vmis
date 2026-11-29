"use client"

import { useId, useState, type Ref } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import {
  createShortlist,
  getShortlist,
  listShortlists,
} from "@/features/volunteer-shortlisting/api/shortlists-api"
import {
  VimoShortlistSearch,
  type ShortlistChatHandle,
  type VimoProposal,
  type ShortlistClarification,
} from "@/features/volunteer-shortlisting/components/find-with-vimo"
import type { ShortlistChatHistory } from "@/features/volunteer-shortlisting/types"

export function AssistantShortlisting({
  initialRequest,
  motionEnabled,
  initialShortlistId,
  chatRef,
  onComposerState,
  history,
  initialProposal,
  shownRunId,
  initialClarification,
  initialUnresolved,
}: {
  initialRequest?: string
  motionEnabled: boolean
  initialShortlistId?: string | null
  chatRef?: Ref<ShortlistChatHandle>
  history?: ShortlistChatHistory
  initialProposal?: VimoProposal
  shownRunId?: string
  initialClarification?: ShortlistClarification
  initialUnresolved?: boolean
  onComposerState?: (state: {
    busy: boolean
    disabled: boolean
    active: boolean
  }) => void
}) {
  const [shortlistId, setShortlistId] = useState<string | undefined>(
    initialShortlistId ?? undefined
  )
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState("")
  const nameId = useId()
  const queryClient = useQueryClient()
  const shortlistKey = ["management", "volunteer-shortlists"] as const
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: shortlistKey })
  const lists = useManagementQuery({
    queryKey: [...shortlistKey, "assistant-picker", page],
    queryFn: ({ signal }) =>
      listShortlists(
        new URLSearchParams({ page: String(page), page_size: "8" }),
        signal
      ),
    enabled: !shortlistId && !creating,
  })
  const detail = useManagementQuery({
    queryKey: [...shortlistKey, "volunteer", "detail", shortlistId],
    queryFn: ({ signal }) => getShortlist(shortlistId!, signal),
    enabled: !!shortlistId,
  })
  const create = useMutation({
    mutationFn: (title: string) =>
      createShortlist({ name: title, purpose: "" }),
    onSuccess: (shortlist) => {
      setShortlistId(shortlist.id)
      setName("")
      setCreating(false)
      void refresh()
    },
  })

  const title = "Volunteer shortlisting"
  if (shortlistId) {
    const shortlist = detail.data
    return (
      <section aria-label={title} className="mt-3 min-w-0">
        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-xl border p-3">
          <h3 className="font-medium wrap-anywhere">
            {shortlist?.name ?? title}
          </h3>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setShortlistId(undefined)}
          >
            Change shortlist
          </Button>
        </div>
        {detail.isPending || (detail.isFetching && !shortlist) ? (
          <p role="status" className="pt-3 text-sm">
            Loading shortlist...
          </p>
        ) : detail.isError || !shortlist ? (
          <p role="alert" className="pt-3 text-sm">
            {detail.error?.message ?? "Could not load the shortlist."}
          </p>
        ) : shortlist.selection ||
          (shortlist.status === "ACTIVE" && shortlist.volunteer_count === 0) ? (
          <VimoShortlistSearch
            key={shortlist.id}
            pathname="/dashboard/assistant"
            id={shortlist.id}
            kind="volunteer"
            selection={
              shortlist.status === "ACTIVE"
                ? {
                    version: shortlist.version,
                    onApplied: () => void refresh(),
                  }
                : undefined
            }
            existingRun={shortlist.selection ?? undefined}
            history={history}
            initialProposal={shortlist.id === initialShortlistId ? initialProposal : undefined}
            shownRunId={shownRunId}
            initialClarification={shortlist.id === initialShortlistId ? initialClarification : undefined}
            initialUnresolved={shortlist.id === initialShortlistId && initialUnresolved}
            embedded
            chatRef={chatRef}
            onComposerState={onComposerState}
            hideInitialTurn={!!initialRequest}
            initialRequest={
              initialRequest &&
              initialRequest.length <= 300 &&
              !/^help me shortlist volunteers[.!?]*$/i.test(initialRequest)
                ? initialRequest
                : undefined
            }
            motionEnabled={motionEnabled}
          />
        ) : (
          <p className="pt-3 text-sm">
            Choose an empty, active shortlist to run a new selection.
          </p>
        )}
      </section>
    )
  }
  return (
    <section
      aria-label={title}
      className="mt-3 grid min-w-0 gap-3 rounded-xl border p-3 text-sm"
    >
      <h3 className="font-medium">{title}</h3>
      {creating ? (
        <form
          className="grid gap-3"
          onSubmit={(event) => {
            event.preventDefault()
            if (!create.isPending && name.trim()) create.mutate(name.trim())
          }}
        >
          <Label htmlFor={nameId}>Shortlist name</Label>
          <Input
            id={nameId}
            required
            maxLength={150}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          {create.error && <p role="alert">{create.error.message}</p>}
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              size="sm"
              disabled={create.isPending || !name.trim()}
            >
              {create.isPending ? "Creating..." : "Create shortlist"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={create.isPending}
              onClick={() => {
                create.reset()
                setCreating(false)
              }}
            >
              Back
            </Button>
          </div>
        </form>
      ) : (
        <>
          {lists.isPending ? (
            <p role="status">Loading shortlists...</p>
          ) : lists.isError ? (
            <p role="alert">{lists.error.message}</p>
          ) : lists.data.data.length ? (
            <ul className="grid gap-2" aria-label="Your active shortlists">
              {lists.data.data.map((shortlist) => (
                <li key={shortlist.id} className="min-w-0">
                  <Button
                    type="button"
                    variant="outline"
                    className="h-auto w-full min-w-0 justify-start py-2 text-left wrap-anywhere whitespace-normal"
                    onClick={() => setShortlistId(shortlist.id)}
                  >
                    {shortlist.name}
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <p>You have no active shortlists.</p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" onClick={() => setCreating(true)}>
              New shortlist
            </Button>
            {(page > 1 || lists.data?.meta.has_next) && (
              <>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page === 1}
                  onClick={() => setPage(page - 1)}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={!lists.data?.meta.has_next}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </Button>
              </>
            )}
          </div>
        </>
      )}
    </section>
  )
}
