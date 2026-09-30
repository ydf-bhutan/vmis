export type ApiResponse<T> = {
  success: true
  message: string | null
  data: T
}

export type PaginationMeta = {
  page: number
  page_size: number
  total_items: number
  total_pages: number
  has_next: boolean
  has_previous: boolean
}

export type PaginatedApiResponse<T> = ApiResponse<T[]> & {
  meta: PaginationMeta
}

export type PaginationParams = {
  page?: number
  page_size?: number
}
