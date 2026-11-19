import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { Candidate, Shortlist, ShortlistInput } from "../types"

const base = "/api/v1/volunteer-shortlists"
const path = (id: string) => `${base}/${encodeURIComponent(id)}`
export const listShortlists = (params: URLSearchParams, signal?: AbortSignal) =>
  request<PaginatedApiResponse<Shortlist>>(`${base}?${params}`, {
    signal,
    cache: "no-store",
  })
export const getShortlist = async (id: string, signal?: AbortSignal) =>
  (
    await request<ApiResponse<Shortlist>>(path(id), {
      signal,
      cache: "no-store",
    })
  ).data
export const createShortlist = async (data: ShortlistInput) =>
  (
    await request<ApiResponse<Shortlist>>(base, {
      method: "POST",
      body: JSON.stringify(data),
    })
  ).data
export const updateShortlist = async (
  id: string,
  data: ShortlistInput & { version: number }
) =>
  (
    await request<ApiResponse<Shortlist>>(path(id), {
      method: "PUT",
      body: JSON.stringify(data),
    })
  ).data
export const setShortlistStatus = async (
  id: string,
  version: number,
  action: "archive" | "restore"
) =>
  (
    await request<ApiResponse<Shortlist>>(`${path(id)}/${action}`, {
      method: "POST",
      body: JSON.stringify({ version }),
    })
  ).data
export const listCandidates = (
  id: string,
  params: URLSearchParams,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Candidate>>(`${path(id)}/volunteers?${params}`, {
    signal,
    cache: "no-store",
  })
export const changeMembers = async (
  id: string,
  version: number,
  volunteer_ids: string[],
  action: "add" | "remove"
) =>
  (
    await request<ApiResponse<Shortlist>>(`${path(id)}/volunteers/${action}`, {
      method: "POST",
      body: JSON.stringify({ version, volunteer_ids }),
    })
  ).data
