import type { Metadata, Viewport } from "next"
import localFont from "next/font/local"

import "lenis/dist/lenis.css"
import "./globals.css"
import { Providers } from "@/app/providers"
import { SiteHeader } from "@/components/site-header"
import { appearanceScript } from "@/features/appearance/lib/appearance"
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

export const metadata: Metadata = {
  title: "VMIS — Volunteer. Lead. Grow.",
  description:
    "Discover Y-VIA volunteering opportunities, track verified service, and build a digital portfolio with Bhutan's Volunteer Management Information System.",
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
