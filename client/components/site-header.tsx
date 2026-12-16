"use client"

import { usePathname } from "next/navigation"

import { Header } from "@/components/header"

// These pages render their own back link inside the auth card.
const authPaths = new Set([
  "/login",
  "/signup",
  "/forgot-password",
  "/set-password",
])

export function SiteHeader() {
  const pathname = usePathname()
  const isDashboardRoute =
    pathname === "/dashboard" || pathname?.startsWith("/dashboard/")
  const isAuthPage = authPaths.has(pathname ?? "")
  const isLandingPage = pathname === "/"

  if (isDashboardRoute || isAuthPage || isLandingPage) {
    return null
  }

  return <Header showLoginCurrent={false} />
}
