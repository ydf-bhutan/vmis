import { useQuery } from "@tanstack/react-query"

import { volunteerTermKeys } from "@/features/volunteer-terms/api/query-keys"
import { getVolunteerTerm, getVolunteerTerms } from "@/features/volunteer-terms/api/volunteer-terms-api"

export function useVolunteerTerms() {
  return useQuery({
    queryKey: volunteerTermKeys.list(),
    queryFn: getVolunteerTerms,
    enabled: typeof window !== "undefined",
  })
}

export function useVolunteerTerm(termId: string) {
  return useQuery({
    queryKey: volunteerTermKeys.detail(termId),
    queryFn: () => getVolunteerTerm(termId),
    enabled: Boolean(termId) && typeof window !== "undefined",
  })
}
