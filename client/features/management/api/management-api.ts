import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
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
