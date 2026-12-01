"use client"

import { useCallback, useId, useRef, useState, type Ref } from "react"
import { createPortal } from "react-dom"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ChevronDown, ListChecks, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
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
import type {
  SelectionPolicy,
  ShortlistChatHistory,
} from "@/features/volunteer-shortlisting/types"

export function AssistantShortlisting({
  initialRequest,
  initialShortlistId,
  chatRef,
  onComposerState,
  history,
  initialProposal,
  shownRunId,
  initialClarification,
  initialUnresolved,
  initialPreview,
  onGeneralRequest,
  composerHost,
  workspaceVisible = true,
  busy,
  onDismiss,
}: {
  initialRequest?: string
  initialShortlistId?: string | null
  chatRef?: Ref<ShortlistChatHandle>
  history?: ShortlistChatHistory
  initialProposal?: VimoProposal
  shownRunId?: string
  initialClarification?: ShortlistClarification
  initialUnresolved?: boolean
  initialPreview?: SelectionPolicy
  onGeneralRequest?: (text: string) => boolean
  composerHost: HTMLDivElement | null
  workspaceVisible?: boolean
  busy: boolean
  onDismiss: () => void
  onComposerState?: (state: {
    busy: boolean
    disabled: boolean
    active: boolean
    shortlistId: string | undefined
  }) => void
}) {
  const [shortlistId, setShortlistId] = useState<string | undefined>(
    initialShortlistId ?? undefined
  )
  const [page, setPage] = useState(1)
  const [pickerOpen, setPickerOpen] = useState(!initialShortlistId)
  const [forwardInitialRequest, setForwardInitialRequest] = useState(true)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState("")
  const [purpose, setPurpose] = useState("")
  const updateComposer = useCallback(
    (state: { busy: boolean; disabled: boolean; active: boolean }) =>
      onComposerState?.({ ...state, shortlistId }),
    [onComposerState, shortlistId]
  )
  const nameId = useId()
  const pickerButton = useRef<HTMLButtonElement>(null)
  const permissions = usePermissions()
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
    enabled: workspaceVisible && pickerOpen && !creating,
  })
  const detail = useManagementQuery({
    queryKey: [...shortlistKey, "volunteer", "detail", shortlistId],
    queryFn: ({ signal }) => getShortlist(shortlistId!, signal),
    enabled: !!shortlistId,
  })
  const create = useMutation({
    mutationFn: () =>
      createShortlist({ name: name.trim(), purpose: purpose.trim() }),
    onSuccess: (shortlist) => {
      choose(shortlist.id)
      setName("")
      setPurpose("")
      setCreating(false)
      void refresh()
    },
  })

  function choose(id: string) {
    if (shortlistId && shortlistId !== id) setForwardInitialRequest(false)
    setShortlistId(id)
    setPickerOpen(false)
  }

  function changePicker(open: boolean) {
    if (!open && create.isPending) return
    setPickerOpen(open)
    if (!open) setCreating(false)
    if (open) setPage(1)
  }

  const title = "Volunteer shortlisting"
  const shortlist = detail.data
  return (
    <Popover
      open={workspaceVisible && pickerOpen && !!composerHost}
      onOpenChange={changePicker}
    >
      {composerHost &&
        createPortal(
          <div className="flex min-w-0 items-center gap-1">
            <PopoverTrigger
              render={
                <Button
                  ref={pickerButton}
                  type="button"
                  size="sm"
                  variant="outline"
                  className="max-w-full min-w-0"
                  disabled={busy}
                />
              }
              aria-label={
                shortlistId
                  ? `Change shortlist: ${shortlist?.name ?? "current shortlist"}`
                  : undefined
              }
            >
              <ListChecks aria-hidden="true" className="shrink-0" />
              <span className="truncate">
                {shortlistId
                  ? (shortlist?.name ?? "Shortlist")
                  : "Choose shortlist"}
              </span>
              {shortlistId && (
                <ChevronDown aria-hidden="true" className="shrink-0" />
              )}
            </PopoverTrigger>
            <Button
              type="button"
              size="icon-sm"
              variant="ghost"
              aria-label={
                shortlistId
                  ? "Remove shortlist from chat"
                  : "Dismiss shortlisting"
              }
              disabled={busy}
              onClick={() => {
                changePicker(false)
                onDismiss()
              }}
            >
              <X />
            </Button>
          </div>,
          composerHost
        )}
      {shortlistId && (
        <section aria-label={title} className="min-w-0">
          {detail.isPending || (detail.isFetching && !shortlist) ? (
            <p role="status" className="pt-3 text-sm">
              Loading shortlist...
            </p>
          ) : detail.isError || !shortlist ? (
            <p role="alert" className="pt-3 text-sm">
              {detail.error?.message ?? "Could not load the shortlist."}
            </p>
          ) : shortlist.status === "ACTIVE" ? (
            <VimoShortlistSearch
              key={shortlist.id}
              pathname="/dashboard/assistant"
              id={shortlist.id}
              kind="volunteer"
              selection={{
                version: shortlist.version,
                onApplied: () => void refresh(),
              }}
              existingRun={shortlist.selection ?? undefined}
              history={history}
              initialProposal={
                shortlist.id === initialShortlistId
                  ? initialProposal
                  : undefined
              }
              shownRunId={
                shortlist.id === initialShortlistId ? shownRunId : undefined
              }
              initialClarification={
                shortlist.id === initialShortlistId
                  ? initialClarification
                  : undefined
              }
              initialUnresolved={
                shortlist.id === initialShortlistId && initialUnresolved
              }
              initialPreview={
                shortlist.id === initialShortlistId ? initialPreview : undefined
              }
              onGeneralRequest={onGeneralRequest}
              allowEvidenceRanking={permissions.can("hours.read")}
              embedded
              chatRef={chatRef}
              onComposerState={updateComposer}
              hideInitialTurn={!!initialRequest}
              initialRequest={
                forwardInitialRequest &&
                initialRequest &&
                initialRequest.length <= 2000 &&
                !/^help me shortlist volunteers[.!?]*$/i.test(initialRequest)
                  ? initialRequest
                  : undefined
              }
            />
          ) : (
            <p className="pt-3 text-sm">
              Restore this shortlist before changing its selection.
            </p>
          )}
        </section>
      )}
      {composerHost && (
        <PopoverContent
          anchor={composerHost}
          collisionBoundary={
            composerHost.closest('[aria-label="Vimo workspace"]') ?? undefined
          }
          container={composerHost}
          align="start"
          side="top"
          sideOffset={8}
          className="max-h-[min(28rem,var(--available-height))] w-[var(--anchor-width)] max-w-[calc(100vw-2rem)] overflow-y-auto p-4"
          finalFocus={pickerButton}
        >
          <PopoverHeader>
            <PopoverTitle>
              {creating ? "Create shortlist" : "Choose a shortlist"}
            </PopoverTitle>
            <PopoverDescription>
              {creating
                ? "Give the shortlist a name and an optional purpose."
                : "Choose which volunteer shortlist to use in this chat."}
            </PopoverDescription>
          </PopoverHeader>
          {creating ? (
            <form
              className="grid gap-3"
              onSubmit={(event) => {
                event.preventDefault()
                if (!create.isPending && name.trim()) create.mutate()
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
              <Label htmlFor={`${nameId}-purpose`}>Purpose (optional)</Label>
              <Textarea
                id={`${nameId}-purpose`}
                maxLength={2000}
                value={purpose}
                onChange={(event) => setPurpose(event.target.value)}
                placeholder="What are you selecting volunteers for?"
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
                        aria-current={
                          shortlist.id === shortlistId ? "true" : undefined
                        }
                        onClick={() => choose(shortlist.id)}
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
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setCreating(true)}
                >
                  New shortlist
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => changePicker(false)}
                >
                  Cancel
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
        </PopoverContent>
      )}
    </Popover>
  )
}
