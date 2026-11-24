"use client"

import { useEffect, useId, useRef, useState } from "react"
import { ChevronDown } from "lucide-react"
import { ReviewAvatar } from "@/features/management/components/review-avatar"
import { OrganizationLogo } from "@/features/organizations/components/organization-logo"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Command,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"

type Option = {
  id: string
  name: string
  description?: string | null
  avatarFileId?: string | null
  logoFileId?: string | null
}

export function RemoteSearchChoice({
  label,
  placeholder,
  searchLabel,
  value,
  onChange,
  options,
  search,
  onSearchChange,
  hasNextPage,
  loadingMore,
  fetching,
  nextPageError,
  onLoadMore,
  loading,
  error,
  onRetry,
  disabled,
  showUserAvatars = false,
  showOrganizationLogos = false,
  emptyMessage = "No matching results.",
  resultsHint,
}: {
  label: string
  placeholder: string
  searchLabel: string
  value: Option | null
  onChange: (option: Option | null) => void
  options: Option[]
  search: string
  onSearchChange: (search: string) => void
  hasNextPage: boolean
  loadingMore: boolean
  fetching: boolean
  nextPageError: boolean
  onLoadMore: () => Promise<unknown>
  loading: boolean
  error: unknown
  onRetry: () => void
  disabled?: boolean
  showUserAvatars?: boolean
  showOrganizationLogos?: boolean
  emptyMessage?: string
  resultsHint?: string
}) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const [listNode, setListNode] = useState<HTMLDivElement | null>(null)
  const [sentinelNode, setSentinelNode] = useState<HTMLDivElement | null>(null)
  const loadingRef = useRef(false)
  const loadMoreRef = useRef(onLoadMore)
  useEffect(() => {
    loadMoreRef.current = onLoadMore
  }, [onLoadMore])
  useEffect(() => {
    const root = listNode
    const sentinel = sentinelNode
    if (
      !open ||
      !root ||
      !sentinel ||
      !hasNextPage ||
      loading ||
      fetching ||
      nextPageError ||
      typeof IntersectionObserver === "undefined"
    )
      return
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting || loadingRef.current) return
        loadingRef.current = true
        void loadMoreRef.current().finally(() => {
          loadingRef.current = false
        })
      },
      { root, rootMargin: "0px 0px 80px" }
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [
    open,
    hasNextPage,
    loading,
    fetching,
    nextPageError,
    listNode,
    sentinelNode,
  ])
  return (
    <div className="min-w-0 space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Popover
        open={open}
        onOpenChange={(next) => {
          setOpen(next)
          if (!next) onSearchChange("")
        }}
      >
        <PopoverTrigger
          render={
            <Button
              id={id}
              type="button"
              variant="outline"
              role="combobox"
              aria-label={label}
              aria-expanded={open}
              className="w-full min-w-0 justify-between bg-card font-normal"
              disabled={disabled}
            />
          }
        >
          <span className="min-w-0 truncate">{value?.name ?? placeholder}</span>
          <ChevronDown className="size-4 shrink-0 text-muted-foreground" />
        </PopoverTrigger>
        <PopoverContent
          align="start"
          sideOffset={6}
          className="w-[var(--anchor-width)] max-w-[calc(100vw-2rem)] min-w-0 gap-0 overflow-hidden p-0"
        >
          <Command label={searchLabel} shouldFilter={false} className="p-1.5">
            <CommandInput
              aria-label={searchLabel}
              placeholder={searchLabel}
              value={search}
              onValueChange={(next) => {
                listNode?.scrollTo?.({ top: 0 })
                onSearchChange(next)
              }}
            />
            <CommandList
              ref={setListNode}
              aria-label={`${label} results`}
              aria-busy={loading || loadingMore}
              onScroll={(event) => {
                const element = event.currentTarget
                if (
                  !loading &&
                  !fetching &&
                  !nextPageError &&
                  hasNextPage &&
                  !loadingRef.current &&
                  element.scrollHeight -
                    element.scrollTop -
                    element.clientHeight <=
                    80
                ) {
                  loadingRef.current = true
                  void onLoadMore().finally(() => {
                    loadingRef.current = false
                  })
                }
              }}
              className="space-y-0.5 p-1 pt-2"
            >
              {loading ? (
                <p
                  role="status"
                  className="px-3 py-5 text-center text-sm text-muted-foreground"
                >
                  Searching...
                </p>
              ) : error ? (
                <div
                  className="space-y-2 px-3 py-4 text-center text-sm"
                  role="alert"
                >
                  <p>Could not load results.</p>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={onRetry}
                  >
                    Try again
                  </Button>
                </div>
              ) : options.length === 0 ? (
                <p className="px-3 py-5 text-center text-sm text-muted-foreground">
                  {emptyMessage}
                </p>
              ) : (
                options.map((option) => (
                  <CommandItem
                    key={option.id}
                    value={option.id}
                    onSelect={() => {
                      onChange(option)
                      setOpen(false)
                      onSearchChange("")
                    }}
                    data-checked={value?.id === option.id}
                    className="min-w-0 gap-3 rounded-md px-3 py-2.5"
                  >
                    {showUserAvatars && (
                      <ReviewAvatar
                        name={option.name}
                        fileId={option.avatarFileId}
                        path={`/api/v1/users/${encodeURIComponent(option.id)}/avatar-url`}
                      />
                    )}
                    {showOrganizationLogos && (
                      <OrganizationLogo
                        fileId={option.logoFileId}
                        path={`/api/v1/organizations/${encodeURIComponent(option.id)}/logo-url`}
                        className="size-8"
                        decorative
                      />
                    )}
                    <span className="min-w-0 flex-1">
                      <span className="block font-medium break-words">
                        {option.name}
                      </span>
                      {option.description && (
                        <span className="mt-0.5 block text-xs [overflow-wrap:anywhere] text-muted-foreground">
                          {option.description}
                        </span>
                      )}
                    </span>
                  </CommandItem>
                ))
              )}
              {!loading && !error && hasNextPage && (
                <div
                  ref={setSentinelNode}
                  aria-hidden="true"
                  className="h-px"
                />
              )}
              {loadingMore && (
                <p
                  role="status"
                  className="px-3 py-3 text-center text-sm text-muted-foreground"
                >
                  Loading more results...
                </p>
              )}
              {!loading && !error && options.length > 0 && resultsHint && (
                <p className="px-3 py-2 text-xs text-muted-foreground">
                  {resultsHint}
                </p>
              )}
            </CommandList>
          </Command>
          {!loading && !error && hasNextPage && (
            <div className="border-t px-2 py-1">
              {nextPageError && (
                <p role="alert" className="px-2 pt-2 text-sm text-destructive">
                  Could not load more results.
                </p>
              )}
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="w-full justify-center text-muted-foreground"
                disabled={fetching}
                onClick={() => void onLoadMore()}
              >
                {nextPageError
                  ? "Retry loading results"
                  : loadingMore
                    ? "Loading more..."
                    : "Load more results"}
              </Button>
            </div>
          )}
          {value && (
            <div className="border-t p-1">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="w-full justify-start text-muted-foreground"
                onClick={() => {
                  onChange(null)
                  setOpen(false)
                  onSearchChange("")
                }}
              >
                Clear selection
              </Button>
            </div>
          )}
        </PopoverContent>
      </Popover>
    </div>
  )
}
