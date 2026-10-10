import type { Organization as RegisteredOrganization } from "@/features/registration/types/api"
import type { RecordMetadata } from "@/features/management/lib/workflow"
import type { PaginationParams } from "@/lib/api/types"
export type Organization = RegisteredOrganization &
  RecordMetadata & {
    status: "ACTIVE" | "SUSPENDED" | "ARCHIVED"
    registration_number: string | null
    email: string | null
    phone: string | null
    address_text: string | null
    latitude: string | number | null
    longitude: string | number | null
    created_by_user_id: string | null
    approved_by_user_id: string | null
    approved_at: string | null
    archived_at: string | null
  }
export type OrganizationFilters = PaginationParams & {
  search?: string
  status?: string
  organization_type_id?: string
  location_id?: string
}
