"use client"

import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import type { CSSProperties, ReactNode } from "react"
import { Toaster } from "sonner"

import { ApiError } from "@/lib/api/http"
import { AppearanceSync } from "@/features/appearance/components/appearance-sync"
import { RouteProgress } from "@/components/route-progress"
import { SmoothScroll } from "@/components/smooth-scroll"

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        refetchOnWindowFocus: true,
        refetchOnReconnect: true,
        retry: (failureCount, error) => {
          if (!(error instanceof ApiError)) {
            return false
          }

          const isTransientFailure = error.status === 0 || error.status >= 500
          return isTransientFailure && failureCount < 2
        },
      },
      mutations: {
        retry: 0,
      },
    },
  })
}

let browserQueryClient: QueryClient | undefined

function getQueryClient() {
  if (typeof window === "undefined") {
    return makeQueryClient()
  }

  browserQueryClient ??= makeQueryClient()
  return browserQueryClient
}

export function Providers({ children }: { children: ReactNode }) {
  const queryClient = getQueryClient()

  return (
    <QueryClientProvider client={queryClient}>
      <RouteProgress />
      <AppearanceSync />
      <SmoothScroll>{children}</SmoothScroll>
      <Toaster
        position="top-right"
        style={
          {
            "--normal-bg": "var(--popover)",
            "--normal-text": "var(--popover-foreground)",
            "--normal-border": "var(--border)",
          } as CSSProperties
        }
      />
    </QueryClientProvider>
  )
}
