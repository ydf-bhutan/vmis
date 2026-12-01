import { authenticatedApiRequest as request } from "@/lib/api/authenticated-request"
import type {
  ApiResponse,
  PaginatedApiResponse,
  PaginationParams,
} from "@/lib/api/types"
import type { Volunteer, VolunteerDetail } from "../types/volunteer"
import { listQuery, type ConsentMode } from "@/features/management/lib/workflow"
export const getVolunteers = (
  mode: ConsentMode,
  filters: PaginationParams & {
    search?: string
    organization_id?: string
    account_status?: string
    country_id?: string
    location_id?: string
    qualification_id?: string
    skill_id?: string
    min_age?: string
    max_age?: string
    min_hours?: string
    max_hours?: string
  },
  signal?: AbortSignal
) =>
  request<PaginatedApiResponse<Volunteer>>(
    `/api/v1/${mode}/volunteers${listQuery(filters)}`,
    { signal }
  )
export const getVolunteer = async (
  mode: ConsentMode,
  id: string,
  signal?: AbortSignal
) =>
  (
    await request<ApiResponse<VolunteerDetail>>(
      `/api/v1/${mode}/volunteers/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
