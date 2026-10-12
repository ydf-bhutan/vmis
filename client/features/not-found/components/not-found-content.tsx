import Link from "next/link"
import { ArrowLeft, BookOpen } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"

export function NotFoundContent() {
  return (
    <main className="-mt-20 flex min-h-svh bg-background px-4 pt-32 pb-12 text-foreground sm:px-6 sm:pt-36 lg:px-8">
      <div className="mx-auto flex w-full max-w-4xl flex-col items-center justify-center text-center">
        <Badge
          variant="outline"
          className="h-auto border-primary-button/25 bg-accent px-3 py-1 text-primary-text uppercase"
        >
          Error 404
        </Badge>

        <div
          aria-hidden="true"
          className="my-6 flex w-full items-center gap-4 sm:my-8 sm:gap-8"
        >
          <span className="h-px flex-1 bg-linear-to-r from-transparent to-primary-button/30" />
          <p className="text-[8rem] leading-none font-semibold tracking-[-0.08em] text-primary-button select-none sm:text-[12rem] lg:text-[15rem]">
            404
          </p>
          <span className="h-px flex-1 bg-linear-to-l from-transparent to-primary-button/30" />
        </div>

        <div className="max-w-2xl">
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl">
            Sorry, that page could not be found.
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-sm leading-7 text-[#625950] sm:text-base">
            The page may have moved, the address may be incorrect, or the link
            may no longer be available.
          </p>
          <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Button
              size="lg"
              nativeButton={false}
              render={<Link href="/" />}
              className="w-full sm:w-auto"
            >
              <ArrowLeft aria-hidden="true" />
              Go back home
            </Button>
            <Button
              size="lg"
              variant="outline"
              nativeButton={false}
              render={<Link href="/resources" />}
              className="w-full bg-background sm:w-auto"
            >
              <BookOpen aria-hidden="true" />
              Browse resources
            </Button>
          </div>
        </div>
      </div>
    </main>
  )
}
