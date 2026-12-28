"use client"

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react"
import { useRouter } from "next/navigation"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import { confirmLeave } from "@/lib/leave-guard"
import { SidebarMenuButton, useSidebar } from "@/components/ui/sidebar"
import {
  Command,
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command"
import { useNavigation } from "../hooks/use-navigation"

const SearchContext = createContext<(() => void) | null>(null)

export function NavigationSearchProvider({
  children,
}: {
  children: ReactNode
}) {
  const [openFor, setOpenFor] = useState<string>()
  const router = useRouter()
  const { setOpenMobile } = useSidebar()
  const { searchGroups, accountId } = useNavigation()
  const open = Boolean(accountId && openFor === accountId)
  const setOpen = (next: boolean) => setOpenFor(next ? accountId : undefined)
  useEffect(() => {
    if (!accountId) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        event.key.toLowerCase() === "k" &&
        (event.ctrlKey || event.metaKey) &&
        !event.altKey &&
        !event.isComposing
      ) {
        event.preventDefault()
        setOpenFor((owner) => (owner === accountId ? undefined : accountId))
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [accountId])
  return (
    <SearchContext.Provider value={() => setOpen(true)}>
      {children}
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Go to a page"
        description="Search pages available to your account. Use the arrow keys to choose a page and Enter to open it."
        showCloseButton
        className="top-[min(12dvh,4rem)] max-h-[calc(100dvh-min(12dvh,4rem)-1rem)] sm:max-w-xl"
      >
        <Command
          key={`${accountId}:${open}`}
          label="Search pages"
          filter={(_value, query, keywords) =>
            (keywords ?? [])
              .join(" ")
              .toLocaleLowerCase()
              .includes(query.trim().toLocaleLowerCase())
              ? 1
              : 0
          }
        >
          <CommandInput
            placeholder="Search pages…"
            aria-label="Search pages"
            className="pr-12"
          />
          <CommandList className="max-h-[min(calc(100dvh-min(12dvh,4rem)-5rem),24rem)] overscroll-contain">
            <CommandEmpty>No matching pages. Try another name.</CommandEmpty>
            {searchGroups.map((group) => (
              <CommandGroup key={group.id} heading={group.label}>
                {group.items.map((item) => (
                  <CommandItem
                    key={item.href}
                    value={item.href}
                    keywords={[
                      item.label,
                      group.label,
                      ...(item.aliases ?? []),
                    ]}
                    onSelect={() => {
                      setOpen(false)
                      setOpenMobile(false)
                      confirmLeave(() => router.push(item.href))
                    }}
                    className="gap-3"
                  >
                    <item.icon aria-hidden="true" />
                    <span className="min-w-0 wrap-anywhere">{item.label}</span>
                  </CommandItem>
                ))}
              </CommandGroup>
            ))}
          </CommandList>
        </Command>
      </CommandDialog>
    </SearchContext.Provider>
  )
}

export function NavigationSearch({ compact = false }: { compact?: boolean }) {
  const openSearch = useContext(SearchContext)
  if (compact)
    return (
      <Button
        variant="ghost"
        size="icon"
        aria-label="Go to page"
        title="Go to page"
        onClick={() => openSearch?.()}
      >
        <Search />
      </Button>
    )
  return (
    <SidebarMenuButton
      tooltip="Go to page"
      aria-label="Go to page"
      onClick={() => openSearch?.()}
      className="border border-border bg-background text-muted-foreground"
    >
      <Search />
      <span>Go to…</span>
      <span className="ml-auto hidden text-[0.625rem] group-data-[collapsible=icon]:hidden md:inline [@media(pointer:coarse)]:hidden">
        Ctrl / ⌘ K
      </span>
    </SidebarMenuButton>
  )
}
