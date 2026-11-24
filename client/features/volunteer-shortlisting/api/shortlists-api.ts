import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { Candidate, Shortlist, ShortlistInput } from "../types"
import type { ShortlistKind } from "../lib/routes"

const base = "/api/v1/volunteer-shortlists"
const path = (id: string) => `${base}/${encodeURIComponent(id)}`
function scoped(url: string, kind?: ShortlistKind, params?: URLSearchParams) {
  const query = new URLSearchParams(params)
  if (kind === "coordinator") query.set("kind", kind)
  return query.size ? `${url}?${query}` : url
}

export async function interpretShortlistRequest(
  id: string,
  kind: ShortlistKind,
  input: string,
  signal: AbortSignal
) {
  const result = await request<
    ApiResponse<{
      outcome: "match" | "clarify" | "unsupported"
      assignment_type: "ORGANIZATION" | "ADMINISTRATIVE_AREA" | null
      skill_name: string | null
      min_hours: string | null
      max_hours: string | null
    }>
  >(scoped(`${path(id)}/interpret`, kind), {
    method: "POST",
    body: JSON.stringify({ request: input }),
    signal,
    cache: "no-store",
  })
  return result.data
}
export const listShortlists = (
  params: URLSearchParams,
  signal?: AbortSignal,
  kind?: ShortlistKind
) =>
  request<PaginatedApiResponse<Shortlist>>(scoped(base, kind, params), {
    signal,
    cache: "no-store",
  })
export const getShortlist = async (
  id: string,
  signal?: AbortSignal,
  kind?: ShortlistKind
) =>
  (
    await request<ApiResponse<Shortlist>>(scoped(path(id), kind), {
      signal,
      cache: "no-store",
    })
  ).data
export const createShortlist = async (
  data: ShortlistInput,
  kind?: ShortlistKind
) =>
  (
    await request<ApiResponse<Shortlist>>(scoped(base, kind), {
      method: "POST",
      body: JSON.stringify(data),
    })
  ).data
export const updateShortlist = async (
  id: string,
  data: ShortlistInput & { version: number },
  kind?: ShortlistKind
) =>
  (
    await request<ApiResponse<Shortlist>>(scoped(path(id), kind), {
      method: "PUT",
      body: JSON.stringify(data),
    })
  ).data
export const setShortlistStatus = async (
  id: string,
  version: number,
  action: "archive" | "restore",
  kind?: ShortlistKind
) =>
  (
    await request<ApiResponse<Shortlist>>(
      scoped(`${path(id)}/${action}`, kind),
      {
        method: "POST",
        body: JSON.stringify({ version }),
      }
    )
  ).data
export const listCandidates = (
  id: string,
  params: URLSearchParams,
  signal?: AbortSignal,
  kind?: ShortlistKind
) =>
  request<PaginatedApiResponse<Candidate>>(
    scoped(`${path(id)}/volunteers`, kind, params),
    {
      signal,
      cache: "no-store",
    }
  )
export const changeMembers = async (
  id: string,
  version: number,
  volunteer_ids: string[],
  action: "add" | "remove",
  kind?: ShortlistKind
) =>
  (
    await request<ApiResponse<Shortlist>>(
      scoped(`${path(id)}/volunteers/${action}`, kind),
      {
        method: "POST",
        body: JSON.stringify({ version, volunteer_ids }),
      }
    )
  ).data
