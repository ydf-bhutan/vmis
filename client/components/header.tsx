import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

const navigation = [
  { label: "Opportunities", href: "/#opportunities" },
  { label: "How it works", href: "/#how-it-works" },
  { label: "About VMIS", href: "/about-us" },
] as const

type HeaderProps = {
  className?: string
  variant?: "light" | "dark"
}

export function Header({ className, variant = "light" }: HeaderProps) {
  const isDark = variant === "dark"

  return (
    <header className={cn("relative z-20", className)}>
      <nav
        aria-label="Main navigation"
        className="mx-auto flex w-full max-w-7xl items-center justify-between px-5 py-5 sm:px-8 lg:px-10"
      >
        <Link
          href="/#top"
          aria-label="Youth Development Fund home"
          className="grid size-14 place-items-center rounded-2xl border border-border/80 bg-card p-1.5 shadow-lg shadow-orange-950/10 transition-transform hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
        >
          <Image
            src="/logo-no-bg.png"
            alt=""
            width={400}
            height={399}
            sizes="44px"
            className="size-full object-contain"
            preload
          />
        </Link>

        <div
          className={cn(
            "hidden items-center gap-8 text-sm font-medium md:flex",
            isDark ? "text-white/85" : "text-foreground/80"
          )}
        >
          {navigation.map((item) => (
            <Link
              key={item.href}
              className={cn(
                "transition-colors focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring",
                isDark ? "hover:text-orange-100" : "hover:text-primary-text"
              )}
              href={item.href}
            >
              {item.label}
            </Link>
          ))}
        </div>

        <Button
          size="lg"
          nativeButton={false}
          render={<Link href="/#get-started" />}
          className="h-10 rounded-full bg-primary-button px-5 text-primary-button-foreground shadow-md shadow-primary/15 hover:bg-primary-button-hover"
        >
          Register
          <ArrowUpRight data-icon="inline-end" />
        </Button>
      </nav>
    </header>
  )
}
