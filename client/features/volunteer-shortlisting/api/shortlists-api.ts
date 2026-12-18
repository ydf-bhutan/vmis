import {
  authenticatedApiBlobRequest,
  authenticatedApiRequest as request,
} from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type {
  Candidate,
  RankingSignal,
  SelectionPolicy,
  SelectionPreview,
  SelectionRun,
  Shortlist,
  ShortlistInput,
  TieResolution,
} from "../types"
import type { ShortlistKind } from "../lib/routes"

const base = "/api/v1/volunteer-shortlists"
const path = (id: string) => `${base}/${encodeURIComponent(id)}`
function scoped(url: string, kind?: ShortlistKind, params?: URLSearchParams) {
  const query = new URLSearchParams(params)
  if (kind === "coordinator") query.set("kind", kind)
  return query.size ? `${url}?${query}` : url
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
export const deleteShortlist = (
  id: string,
  version: number,
  kind?: ShortlistKind
) =>
  request<void>(scoped(path(id), kind), {
    method: "DELETE",
    body: JSON.stringify({ version }),
  })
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

export async function previewSelection(id: string, policy: SelectionPolicy) {
  return (
    await request<ApiResponse<SelectionPreview>>(
      `${path(id)}/selection/preview`,
      {
        method: "POST",
        body: JSON.stringify(policy),
      }
    )
  ).data
}

export async function applySelection(
  id: string,
  policy: SelectionPolicy,
  runId: string,
  digest: string,
  tie?: TieResolution
) {
  return (
    await request<ApiResponse<SelectionRun>>(`${path(id)}/selection/apply`, {
      method: "POST",
      body: JSON.stringify({
        ...policy,
        run_id: runId,
        preview_digest: digest,
        ...tie,
      }),
    })
  ).data
}

export const downloadSelectionReport = (id: string, runId?: string) =>
  authenticatedApiBlobRequest(
    `${path(id)}/selection/report?${new URLSearchParams(runId ? { run_id: runId } : { current: "true" })}`,
    {
      cache: "no-store",
    }
  )

export function listSelectionResults(
  id: string,
  group: "selected" | "waitlist",
  page: number,
  signal: AbortSignal,
  runId?: string
) {
  const query = new URLSearchParams({
    group,
    page: String(page),
    page_size: "10",
  })
  if (runId) query.set("run_id", runId)
  return request<
    PaginatedApiResponse<{
      position: number
      name: string
      username: string
      evidence?: Partial<Record<RankingSignal, string | null>>
    }>
  >(`${path(id)}/selection/results?${query}`, { signal, cache: "no-store" })
}
