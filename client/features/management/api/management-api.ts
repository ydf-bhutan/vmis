import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse, PaginatedApiResponse } from "@/lib/api/types"
import type { ApiManagedUser } from "@/features/users/types/managed-user"
import { listQuery } from "../lib/workflow"
export const getReviewAvatar = async (path: string, signal?: AbortSignal) =>
  (
    await request<
      ApiResponse<{
        file_id: string
        download_url: string
        expires_at: string
      } | null>
    >(path, { signal })
  ).data
export const getDocumentUrl = async (path: string, signal?: AbortSignal) =>
  (
    await request<ApiResponse<{ download_url: string; expires_at: string }>>(
      path,
      { signal }
    )
  ).data
export const getDocumentMetadata = async (id: string, signal?: AbortSignal) =>
  (
    await request<
      ApiResponse<{
        original_filename: string
        mime_type: string
        size_bytes: number | null
      }>
    >(`/api/v1/files/${encodeURIComponent(id)}`, { signal })
  ).data
export const findAssignableUsers = (
  search: string,
  page: number,
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<ApiManagedUser>>(
    `/api/v1/users${listQuery({ search, page, page_size: 20, sort_by: "created_at", sort_order: "desc" })}`,
    { signal }
  )
