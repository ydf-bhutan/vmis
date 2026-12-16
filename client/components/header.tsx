"use client"

import { useEffect, useState, useSyncExternalStore } from "react"
import Image from "next/image"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { ArrowUpRight, Menu } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { UserAccountMenu } from "@/features/users/components/user-account-menu"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

const navigation = [
  { label: "Home", href: "/" },
  { label: "About us", href: "/about-us" },
  { label: "Events", href: "/events" },
  { label: "Coordinators", href: "/coordinators" },
  { label: "Resources", href: "/resources" },
] as const

function subscribeToScroll(onChange: () => void) {
  window.addEventListener("scroll", onChange, { passive: true })
  return () => window.removeEventListener("scroll", onChange)
}

const getScrolled = () => window.scrollY > 32
const getServerScrolled = () => false

type HeaderProps = {
  showLoginCurrent?: boolean
  variant?: "default" | "hero"
}

export function Header({
  showLoginCurrent = true,
  variant = "default",
}: HeaderProps) {
  const scrolled = useSyncExternalStore(
    subscribeToScroll,
    getScrolled,
    getServerScrolled
  )
  const pathname = usePathname()
  const currentUser = useCurrentUser()
  const user = currentUser.isError ? undefined : currentUser.data
  const [menuOpen, setMenuOpen] = useState(false)
  const expanded = !scrolled
  const overHero = variant === "hero" && expanded

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 64rem)")
    const closeOnDesktop = () => {
      if (desktop.matches) setMenuOpen(false)
    }

    desktop.addEventListener("change", closeOnDesktop)
    return () => desktop.removeEventListener("change", closeOnDesktop)
  }, [])

  return (
    <header
      data-appearance={overHero ? "hero" : "solid"}
      className={cn(
        "z-50 mx-auto transition-[width,max-width] duration-500 ease-in-out motion-reduce:transition-none",
        variant === "hero"
          ? "fixed inset-x-0 top-4 sm:top-5"
          : "sticky top-5 mt-5 sm:top-6 sm:mt-6",
        expanded
          ? "w-[calc(100%-2.5rem)] max-w-7xl sm:w-[calc(100%-4rem)]"
          : "w-[calc(100%-2.5rem)] max-w-[980px] sm:w-[calc(100%-6rem)]"
      )}
    >
      <nav
        aria-label="Main navigation"
        className={cn(
          "relative flex h-[60px] items-center justify-between rounded-2xl border px-3 transition-[background-color,border-color,box-shadow,backdrop-filter] duration-500 motion-reduce:transition-none sm:px-4",
          overHero
            ? "border-white/60 bg-background/80 shadow-[0_8px_32px_rgb(41_35_29/0.1)] backdrop-blur-xl"
            : variant === "hero"
              ? "border-border/90 bg-background/95 backdrop-blur-md"
              : "border-border/90 bg-background/75 shadow-[0_1px_2px_rgb(0_0_0/0.02)] backdrop-blur-sm"
        )}
      >
        <Link
          href="/"
          aria-label="Y-VIA home"
          className="grid size-11 shrink-0 place-items-center rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          <Image
            src="/images/brand/logo.png"
            alt="Y-VIA, Youth Development Fund"
            width={400}
            height={399}
            sizes="44px"
            className="size-full object-contain"
            preload
          />
        </Link>

        <div className="absolute left-1/2 hidden -translate-x-1/2 items-center gap-6 text-[13px] font-medium text-foreground/90 lg:flex">
          {navigation.map((item) => (
            <Link
              key={item.label}
              href={item.href}
              aria-current={pathname === item.href ? "page" : undefined}
              style={
                pathname === item.href
                  ? { color: "var(--primary-button)" }
                  : undefined
              }
              className={cn(
                "whitespace-nowrap focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring",
                pathname !== item.href && "hover:text-primary-text"
              )}
            >
              {item.label}
            </Link>
          ))}
        </div>

        <div className="ml-auto flex items-center gap-1 sm:gap-2">
          {currentUser.isPending ? (
            <div
              role="status"
              aria-label="Checking your session"
              className="flex items-center gap-2"
            >
              <Skeleton className="h-7 w-24 rounded-lg" />
              <Skeleton className="size-8 rounded-full" />
            </div>
          ) : user ? (
            <>
              <Button
                size="default"
                nativeButton={false}
                render={<Link href="/dashboard" />}
                className="hidden bg-primary-button px-2.5 text-xs text-primary-button-foreground hover:bg-primary-button-hover sm:px-3 lg:inline-flex"
              >
                Dashboard
                <ArrowUpRight data-icon="inline-end" />
              </Button>
              <UserAccountMenu user={user} />
            </>
          ) : (
            <>
              <Button
                variant="outline"
                size="default"
                nativeButton={false}
                render={
                  <Link
                    href="/login"
                    aria-current={showLoginCurrent ? "page" : undefined}
                  />
                }
                className={cn(
                  "hidden px-2.5 text-xs font-normal transition-[color,background-color,border-color,backdrop-filter] duration-500 lg:inline-flex",
                  overHero
                    ? "border-border/80 bg-white/25 text-foreground backdrop-blur-md hover:bg-white/60 hover:text-foreground"
                    : "border-border bg-card/40 text-foreground hover:bg-card"
                )}
              >
                Log in
              </Button>
              <Button
                size="default"
                nativeButton={false}
                render={<Link href="/signup" />}
                className="bg-primary-button px-2.5 text-xs text-primary-button-foreground hover:bg-primary-button-hover sm:px-3"
              >
                Sign up
                <ArrowUpRight data-icon="inline-end" />
              </Button>
            </>
          )}
          <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
            <SheetTrigger
              render={
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Open navigation menu"
                  className="text-foreground lg:hidden"
                />
              }
            >
              <Menu aria-hidden="true" className="size-5" />
            </SheetTrigger>
            <SheetContent
              side="right"
              className="gap-0 overflow-hidden border-border bg-background data-[side=right]:w-[min(22rem,88vw)]"
            >
              <SheetHeader className="shrink-0 border-b border-border/70 py-4 pr-16 pl-5">
                <SheetTitle className="text-lg">Explore Y-VIA</SheetTitle>
                <SheetDescription>
                  Find your way around the volunteer community.
                </SheetDescription>
              </SheetHeader>
              <nav
                aria-label="Mobile navigation"
                className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto overscroll-contain px-3 py-3"
              >
                {navigation.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={pathname === item.href ? "page" : undefined}
                    onClick={() => setMenuOpen(false)}
                    className={cn(
                      "flex min-h-11 shrink-0 items-center rounded-lg px-4 text-sm font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                      pathname === item.href &&
                        "bg-primary/10 text-primary-text"
                    )}
                  >
                    {item.label}
                  </Link>
                ))}
              </nav>
              <SheetFooter className="grid shrink-0 grid-cols-2 border-t border-border/70 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
                {currentUser.isPending ? (
                  <Skeleton className="col-span-2 h-11 w-full" />
                ) : user ? (
                  <>
                    <Button
                      nativeButton={false}
                      render={
                        <Link
                          href="/dashboard"
                          onClick={() => setMenuOpen(false)}
                        />
                      }
                      className="w-full"
                    >
                      Dashboard <ArrowUpRight data-icon="inline-end" />
                    </Button>
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={
                        <Link
                          href="/dashboard/settings"
                          onClick={() => setMenuOpen(false)}
                        />
                      }
                      className="w-full"
                    >
                      Account settings
                    </Button>
                  </>
                ) : (
                  <>
                    <Button
                      variant="outline"
                      nativeButton={false}
                      render={
                        <Link
                          href="/login"
                          onClick={() => setMenuOpen(false)}
                        />
                      }
                      className="w-full"
                    >
                      Log in
                    </Button>
                    <Button
                      nativeButton={false}
                      render={
                        <Link
                          href="/signup"
                          onClick={() => setMenuOpen(false)}
                        />
                      }
                      className="w-full"
                    >
                      Sign up
                      <ArrowUpRight data-icon="inline-end" />
                    </Button>
                  </>
                )}
              </SheetFooter>
            </SheetContent>
          </Sheet>
        </div>
      </nav>
    </header>
  )
}
