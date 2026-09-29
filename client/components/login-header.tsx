import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"

const navigation = [
  { label: "Home", href: "/#top" },
  { label: "About us", href: "/about-us" },
  { label: "Coordinators", href: "/#get-started" },
  { label: "Resources", href: "/#opportunities" },
] as const

export function LoginHeader({
  showLoginCurrent = true,
}: {
  showLoginCurrent?: boolean
}) {
  return (
    <header className="relative z-20 mx-auto mt-5 w-[calc(100%-2rem)] max-w-[980px] sm:mt-6 sm:w-[calc(100%-3rem)]">
      <nav
        aria-label="Main navigation"
        className="relative flex h-[60px] items-center justify-between rounded-[18px] border border-border/90 bg-background/75 px-3 shadow-[0_1px_2px_rgb(0_0_0/0.02)] backdrop-blur-sm sm:px-4"
      >
        <Link
          href="/#top"
          aria-label="Y-VIA home"
          className="grid size-11 shrink-0 place-items-center rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          <Image
            src="/logo-no-bg.png"
            alt="Y-VIA, Youth Development Fund"
            width={400}
            height={399}
            sizes="44px"
            className="size-full object-contain"
            priority
          />
        </Link>

        <div className="absolute left-1/2 hidden -translate-x-1/2 items-center gap-5 text-[13px] font-medium text-foreground/90 md:flex lg:gap-6">
          {navigation.map((item) => (
            <Link
              key={item.label}
              href={item.href}
              className="whitespace-nowrap transition-colors hover:text-primary-text focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
            >
              {item.label}
            </Link>
          ))}
        </div>

        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            nativeButton={false}
            render={
              <Link
                href="/login"
                aria-current={showLoginCurrent ? "page" : undefined}
              />
            }
            className="h-7 rounded-lg border-border bg-card/40 px-2.5 text-xs font-normal text-foreground hover:bg-card"
          >
            Log in
          </Button>
          <Button
            size="sm"
            nativeButton={false}
            render={<Link href="/#get-started" />}
            className="h-7 rounded-lg bg-primary-button px-2.5 text-xs text-primary-button-foreground hover:bg-primary-button-hover sm:px-3"
          >
            Join Y-VIA
            <ArrowUpRight data-icon="inline-end" />
          </Button>
        </div>
      </nav>
    </header>
  )
}
