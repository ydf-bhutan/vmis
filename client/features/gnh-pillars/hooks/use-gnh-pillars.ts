import { useQuery } from "@tanstack/react-query"
import {
  getRecords,
  getRecord,
} from "@/features/gnh-pillars/api/gnh-pillars-api"
export function useRecords() {
  return useQuery({ queryKey: ["gnh-pillars", "list"], queryFn: getRecords })
}
export function useRecord(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ["gnh-pillars", "detail", id],
    queryFn: () => getRecord(id),
    enabled,
  })
}
