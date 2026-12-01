"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { Button } from "@/components/ui/button"
import { publicPageFont } from "@/features/landing/public-page-font"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"

export function NotFoundContent() {
  const pathname = usePathname()
  const user = useCurrentUser()
  const inDashboard =
    pathname === "/dashboard" || pathname.startsWith("/dashboard/")

  return (
    <main
      className={`${publicPageFont.variable} flex min-h-[calc(100svh-7rem)] items-center bg-background px-5 py-16 text-foreground sm:px-8`}
    >
      <div className="mx-auto w-full max-w-2xl text-center">
        <p className="text-sm font-medium text-primary-text">404</p>
        <h1 className="mt-4 font-[family-name:var(--font-public-heading)] text-4xl leading-tight font-semibold text-balance sm:text-5xl">
          Page not found
        </h1>
        <p className="mx-auto mt-5 max-w-md text-base leading-7 text-muted-foreground">
          The link may be outdated, or the address may have been entered
          incorrectly.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {inDashboard && user.data?.id && (
            <Button
              className="min-h-11 px-5"
              nativeButton={false}
              render={<Link href="/dashboard" />}
            >
              Go to dashboard
            </Button>
          )}
          <Button
            className="min-h-11 px-5"
            variant={inDashboard && user.data?.id ? "outline" : "default"}
            nativeButton={false}
            render={<Link href="/" />}
          >
            Go to home page
          </Button>
        </div>
      </div>
    </main>
  )
}
