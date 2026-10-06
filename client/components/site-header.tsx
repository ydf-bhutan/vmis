"use client"

import { usePathname } from "next/navigation"

import { Header } from "@/components/header"

export function SiteHeader() {
  const pathname = usePathname()
  const isDashboardRoute =
    pathname === "/dashboard" || pathname?.startsWith("/dashboard/")
  const isLoginPage = pathname === "/login"
  const isLandingPage = pathname === "/"

  if (isDashboardRoute || isLoginPage || isLandingPage) {
    return null
  }

  return <Header showLoginCurrent={false} />
}
