import type { Metadata, Viewport } from "next"
import localFont from "next/font/local"

import "lenis/dist/lenis.css"
import "./globals.css"
import { Providers } from "@/app/providers"
import { SiteHeader } from "@/components/site-header"
import { appearanceScript } from "@/features/appearance/lib/appearance"
import { homeDescription, homeTitle } from "@/lib/seo/metadata"
import { getIndexableSiteOrigin } from "@/lib/seo/site-origin"
import { cn } from "@/lib/utils"

const inter = localFont({
  src: "../node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-sans",
})

const fontMono = localFont({
  src: "../node_modules/@fontsource-variable/geist-mono/files/geist-mono-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-mono",
})

const siteOrigin = getIndexableSiteOrigin()

export const metadata: Metadata = {
  title: homeTitle,
  description: homeDescription,
  metadataBase: siteOrigin ? new URL(siteOrigin) : undefined,
  robots: siteOrigin ? undefined : { index: false, follow: false },
}

export const viewport: Viewport = {
  interactiveWidget: "resizes-content",
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={cn(
        "antialiased",
        fontMono.variable,
        "font-sans",
        inter.variable
      )}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: appearanceScript }} />
      </head>
      <body>
        <Providers>
          <SiteHeader />
          {children}
        </Providers>
      </body>
    </html>
  )
}
