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
  const [open, setOpen] = useState(false)
  const router = useRouter()
  const { setOpenMobile } = useSidebar()
  const { searchGroups, accountId } = useNavigation()
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        typeof event.key === "string" &&
        event.key.toLowerCase() === "k" &&
        (event.ctrlKey || event.metaKey) &&
        !event.altKey &&
        !event.isComposing
      ) {
        event.preventDefault()
        setOpen((value) => !value)
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [])
  return (
    <SearchContext.Provider value={() => setOpen(true)}>
      {children}
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Go to a page"
        description="Search pages available to your account. Use the arrow keys to choose a page and Enter to open it."
        showCloseButton
        className="top-[12svh] max-h-[76svh] sm:max-w-xl"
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
            className="pr-9"
          />
          <CommandList className="max-h-[min(55svh,24rem)] overscroll-contain">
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
                      router.push(item.href)
                    }}
                    className="gap-3"
                  >
                    <item.icon aria-hidden="true" />
                    <span>{item.label}</span>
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
        size="icon-sm"
        aria-label="Go to page"
        title="Go to page (Ctrl/Cmd + K)"
        onClick={() => openSearch?.()}
      >
        <Search />
      </Button>
    )
  return (
    <SidebarMenuButton
      tooltip="Go to page (Ctrl/Cmd + K)"
      aria-label="Go to page"
      onClick={() => openSearch?.()}
      className="border border-border bg-background text-muted-foreground"
    >
      <Search />
      <span>Go to…</span>
      <span className="ml-auto text-[10px] group-data-[collapsible=icon]:hidden">
        Ctrl / ⌘ K
      </span>
    </SidebarMenuButton>
  )
}
