import type { CSSProperties, ReactNode } from "react"
import Image from "next/image"
import Link from "next/link"
import { ArrowLeft } from "lucide-react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { publicPageFont } from "@/features/landing/public-page-font"
import publicPageStyles from "@/features/landing/public-page.module.css"
import { LegalLinks } from "@/features/legal/components/legal-links"
import { AuthImageSlider } from "./auth-image-slider"
import styles from "./auth-card-layout.module.css"

const step = (index: number) => ({ "--step": index }) as CSSProperties

/**
 * Split auth layout adapted from the shadcn `login-02` block: brand and form
 * on the left, an inset photo slider on the right (hidden below `lg`). From
 * `lg` up the page is exactly one screen tall and the form column scrolls
 * internally. The site header is hidden on these pages, so the brand link,
 * the back button and the brand link provide the way out.
 */
export function AuthCardLayout({
  title,
  description,
  children,
}: {
  title?: ReactNode
  description?: ReactNode
  children: ReactNode
}) {
  return (
    <div
      className={cn(
        publicPageFont.variable,
        publicPageStyles.publicPage,
        "grid min-h-svh bg-card lg:h-svh lg:grid-cols-2 lg:overflow-hidden"
      )}
    >
      <div
        data-lenis-prevent
        className="min-h-0 lg:[scrollbar-width:none] lg:overflow-y-auto lg:overscroll-contain lg:[&::-webkit-scrollbar]:hidden"
      >
        <div className="flex min-h-full flex-col gap-4 p-5 sm:p-6 md:p-10">
          <header
            className={cn(
              styles.rise,
              "flex items-center justify-between gap-4"
            )}
            style={step(-1)}
          >
            <Link
              href="/"
              className="group flex items-center gap-3 focus-visible:rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
            >
              <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-muted/60 ring-1 ring-border transition-transform duration-300 group-hover:scale-105 motion-reduce:transition-none motion-reduce:group-hover:scale-100">
                <Image
                  src="/images/brand/logo.png"
                  alt=""
                  width={400}
                  height={399}
                  sizes="40px"
                  className="size-10 object-contain"
                />
              </span>
              <span className="flex flex-col leading-tight">
                <span className="[font-family:var(--font-public-heading),Georgia,serif] text-xl font-semibold tracking-tight whitespace-nowrap">
                  Y-VIA VMIS
                </span>
                <span className="hidden text-xs text-muted-foreground sm:block">
                  Volunteer Management Information System
                </span>
              </span>
            </Link>
            <Button
              variant="outline"
              nativeButton={false}
              render={<Link href="/" />}
              className="group/back rounded-full"
            >
              <ArrowLeft
                data-icon="inline-start"
                className="transition-transform duration-200 group-hover/back:-translate-x-0.5 motion-reduce:transition-none"
              />
              <span className="sm:hidden">Website</span>
              <span className="max-sm:hidden">Back to website</span>
            </Button>
          </header>
          <div className="flex flex-1 items-center justify-center py-6">
            <div className="w-full max-w-md">
              {title ? (
                <header className={cn(styles.rise, "mb-8")} style={step(0)}>
                  <h1 className="text-3xl font-semibold tracking-tight text-balance md:text-4xl">
                    {title}
                  </h1>
                  {description ? (
                    <p className="mt-2 text-base leading-6 text-muted-foreground">
                      {description}
                    </p>
                  ) : null}
                </header>
              ) : null}
              <div className={styles.rise} style={step(title ? 1 : 0)}>
                {children}
              </div>
            </div>
          </div>
          <LegalLinks
            className="justify-center text-muted-foreground"
            linkClassName="hover:text-foreground"
          />
        </div>
      </div>
      <div className="hidden min-h-0 bg-card p-4 lg:block">
        <AuthImageSlider />
      </div>
    </div>
  )
}
