"use client"

import { usePathname } from "next/navigation"

import { LoginHeader } from "@/components/login-header"

export function SiteHeader() {
  const pathname = usePathname()
  const isDashboardRoute =
    pathname === "/dashboard" || pathname?.startsWith("/dashboard/")
  const isLoginPage = pathname === "/login"
  const isLandingPage = pathname === "/"

  if (isDashboardRoute || isLoginPage || isLandingPage) {
    return null
  }

  return <LoginHeader showLoginCurrent={false} />
}
