"use client"

import { useQuery } from "@tanstack/react-query"

import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { ApiError } from "@/lib/api/http"
import {
  getTestimonial,
  listPublicTestimonials,
  listTestimonials,
} from "../api/testimonials-api"
import type { TestimonialFilters } from "../types/testimonial"

export const testimonialKeys = { all: ["testimonials"] as const }

const workflowRefresh = {
  refetchInterval: 30_000,
  refetchIntervalInBackground: false,
  refetchOnWindowFocus: "always" as const,
  refetchOnReconnect: "always" as const,
}

export function usePublicTestimonials() {
  return useQuery({
    queryKey: [...testimonialKeys.all, "public"],
    queryFn: ({ signal }) => listPublicTestimonials(signal),
    ...workflowRefresh,
    retry,
  })
}

function retry(count: number, error: Error) {
  return (
    !(
      error instanceof ApiError &&
      [401, 403, 404, 409, 422].includes(error.status)
    ) && count < 2
  )
}

export function useTestimonials(
  mode: "admin" | "own",
  filters: TestimonialFilters
) {
  const owner = useCurrentUser().data?.id
  const access = usePermissions()
  return useQuery({
    queryKey: [...testimonialKeys.all, owner, mode, "list", filters],
    queryFn: ({ signal }) => listTestimonials(mode, filters, signal),
    enabled:
      Boolean(owner) &&
      access.can(
        mode === "admin" ? "testimonials.read_all" : "testimonials.read_own"
      ),
    ...workflowRefresh,
    retry,
  })
}

export function useTestimonial(mode: "admin" | "own", id?: string) {
  const owner = useCurrentUser().data?.id
  const access = usePermissions()
  return useQuery({
    queryKey: [...testimonialKeys.all, owner, mode, "detail", id],
    queryFn: ({ signal }) => getTestimonial(mode, id!, signal),
    enabled:
      Boolean(owner && id) &&
      access.can(
        mode === "admin" ? "testimonials.read_all" : "testimonials.read_own"
      ),
    ...workflowRefresh,
    retry,
  })
}
