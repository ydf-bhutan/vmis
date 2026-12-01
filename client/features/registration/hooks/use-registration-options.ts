"use client"

import { useQuery } from "@tanstack/react-query"
import { getRegistrationOptions } from "@/features/registration/api/registration-api"

export function useRegistrationOptions() {
  return useQuery({
    queryKey: ["registration", "options"],
    queryFn: ({ signal }) => getRegistrationOptions(signal),
    staleTime: 60_000,
  })
}
