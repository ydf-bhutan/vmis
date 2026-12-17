import { apiRequest } from "@/lib/api/http"
import type { ApiResponse } from "@/lib/api/types"

export type NetworkCounts = {
  volunteers: number
  male_volunteers: number
  female_volunteers: number
  organizations: number
  schools: number
  clusters: number
  coordinators: number
  events: number
}

export type DzongkhagNetwork = {
  id: string
  name: string
  counts: NetworkCounts
  gewog_count: number
  chiwog_count: number
  thromde_count: number
  demkhong_count: number
}

export type NetworkOverview = {
  national: NetworkCounts
  dzongkhags: DzongkhagNetwork[]
}

export type DzongkhagNetworkDetail = DzongkhagNetwork & {
  gewogs: {
    id: string
    name: string
    volunteers: number
    chiwog_count: number
    chiwogs: { id: string; name: string; volunteers: number }[]
  }[]
  thromdes: {
    id: string
    name: string
    volunteers: number
    demkhong_count: number
    demkhongs: { id: string; name: string; volunteers: number }[]
  }[]
}

export async function getNetworkOverview(signal?: AbortSignal) {
  return (
    await apiRequest<ApiResponse<NetworkOverview>>(
      "/api/v1/locations/network",
      {
        signal,
      }
    )
  ).data
}

export async function getDzongkhagNetwork(id: string, signal?: AbortSignal) {
  return (
    await apiRequest<ApiResponse<DzongkhagNetworkDetail>>(
      `/api/v1/locations/network/${encodeURIComponent(id)}`,
      { signal }
    )
  ).data
}
