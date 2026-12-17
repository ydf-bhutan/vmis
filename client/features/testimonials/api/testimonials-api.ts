import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import { apiRequest } from "@/lib/api/http"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  PublicTestimonial,
  StaffTestimonialInput,
  Testimonial,
  TestimonialFilters,
  TestimonialInput,
  TestimonialStatus,
  TestimonialSummary,
} from "../types/testimonial"

export function testimonialParams(
  mode: "admin" | "own",
  filters: TestimonialFilters
) {
  const search = new URLSearchParams({
    page: String(filters.page),
    page_size: "10",
    search: filters.search,
  })
  if (filters.status !== "ALL") search.set("status", filters.status)
  if (mode === "admin") {
    search.set("sort_order", filters.sort_order)
    if (filters.user_type !== "ALL") search.set("user_type", filters.user_type)
    // Filters represent inclusive calendar dates in Bhutan, regardless of browser timezone.
    if (filters.submitted_from)
      search.set("submitted_from", `${filters.submitted_from}T00:00:00+06:00`)
    if (filters.submitted_to)
      search.set(
        "submitted_to",
        `${filters.submitted_to}T23:59:59.999999+06:00`
      )
  }
  return search
}

export function listTestimonials(
  mode: "admin" | "own",
  filters: TestimonialFilters,
  signal?: AbortSignal
) {
  const base =
    mode === "admin" ? "/api/v1/admin/testimonials" : "/api/v1/testimonials"
  return request<PaginatedApiResponse<TestimonialSummary>>(
    `${base}?${testimonialParams(mode, filters)}`,
    { signal }
  )
}

export async function getTestimonial(
  mode: "admin" | "own",
  id: string,
  signal?: AbortSignal
) {
  const base =
    mode === "admin" ? "/api/v1/admin/testimonials" : "/api/v1/testimonials"
  return (
    await request<ApiResponse<Testimonial>>(
      `${base}/${encodeURIComponent(id)}`,
      {
        signal,
      }
    )
  ).data
}

export async function createTestimonial(input: TestimonialInput) {
  return (
    await request<ApiResponse<Testimonial>>("/api/v1/testimonials", {
      method: "POST",
      body: JSON.stringify(input),
    })
  ).data
}

export async function addTestimonial(input: StaffTestimonialInput) {
  return (
    await request<ApiResponse<Testimonial>>("/api/v1/admin/testimonials", {
      method: "POST",
      body: JSON.stringify(input),
    })
  ).data
}

export async function testimonialAction(
  id: string,
  action: "publish" | "reject" | "unpublish"
) {
  return (
    await request<ApiResponse<Testimonial>>(
      `/api/v1/admin/testimonials/${encodeURIComponent(id)}/${action}`,
      { method: "POST" }
    )
  ).data
}

export function nextActions(status: TestimonialStatus) {
  if (status === "WITHDRAWN") return [] as const
  if (status === "PUBLISHED") return ["unpublish"] as const
  if (status === "REJECTED") return ["publish"] as const
  return ["publish", "reject"] as const
}

export async function withdrawTestimonial(id: string) {
  return (
    await request<ApiResponse<Testimonial>>(
      `/api/v1/testimonials/${encodeURIComponent(id)}/withdraw`,
      { method: "POST" }
    )
  ).data
}

export function listPublicTestimonials(signal?: AbortSignal) {
  return apiRequest<PaginatedApiResponse<PublicTestimonial>>(
    "/api/v1/public/testimonials?page=1&page_size=10",
    { signal }
  )
}

export async function deleteTestimonial(id: string): Promise<void> {
  await request(`/api/v1/testimonials/${encodeURIComponent(id)}`, {
    method: "DELETE",
  })
}
