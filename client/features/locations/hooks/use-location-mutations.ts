"use client"
import {
  useMutation,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query"
import { toast } from "sonner"
import * as api from "@/features/locations/api/admin-locations-api"
import { locationKeys as keys } from "@/features/locations/api/query-keys"
import type {
  CountryInput,
  CountryUpdate,
  LocationTypeInput,
  LocationTypeUpdate,
  LocationInput,
  LocationUpdate,
} from "@/features/locations/types"

export type LocationMutation =
  | {
      kind: "delete"
      resource: "countries" | "types" | "areas"
      id: string
      countryId: string
    }
  | { kind: "country"; id?: string; data: CountryInput | CountryUpdate }
  | {
      kind: "type"
      id?: string
      countryId: string
      data: LocationTypeInput | LocationTypeUpdate
    }
  | {
      kind: "location"
      id?: string
      countryId: string
      data: LocationInput | LocationUpdate
    }
  | { kind: "move"; id: string; countryId: string; parentId: string | null }
  | {
      kind: "rule"
      countryId: string
      parentId: string
      childId: string
      remove?: boolean
    }
  | {
      kind: "status"
      resource: "countries" | "types" | "areas"
      id: string
      countryId: string
      active: boolean
      cascade?: boolean
    }

export function useLocationMutation() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (input: LocationMutation): Promise<unknown> => {
      switch (input.kind) {
        case "delete":
          return api.deleteRecord(input.resource, input.id)
        case "country":
          return input.id
            ? api.updateCountry(input.id, input.data)
            : api.createCountry(input.data)
        case "type":
          return input.id
            ? api.updateLocationType(input.id, input.data as LocationTypeUpdate)
            : api.createLocationType(input.data as LocationTypeInput)
        case "location":
          return input.id
            ? api.updateLocation(input.id, input.data as LocationUpdate)
            : api.createLocation(input.data as LocationInput)
        case "move":
          return api.moveLocation(input.id, input.parentId)
        case "rule":
          return input.remove
            ? api.deleteParentRule(input.parentId, input.childId)
            : api.createParentRule({
                parent_type_id: input.parentId,
                child_type_id: input.childId,
              })
        case "status":
          return api.setRecordActive(
            input.resource,
            input.id,
            input.active,
            input.cascade
          )
      }
    },
    onSuccess: async (_, input) => {
      await invalidateLocationMutation(client, input)
      toast.success(
        input.kind === "delete"
          ? "Record deleted."
          : input.kind === "status"
            ? input.active
              ? "Record activated."
              : "Record deactivated."
            : input.kind === "move"
              ? "Location moved."
              : input.kind === "rule" && input.remove
                ? "Parent rule removed."
                : "Changes saved."
      )
    },
  })
}

async function invalidateLocationMutation(
  client: QueryClient,
  input: LocationMutation
) {
  const countryId = input.kind === "country" ? input.id : input.countryId
  const isCountry =
    input.kind === "country" ||
    ((input.kind === "status" || input.kind === "delete") &&
      input.resource === "countries")
  const isStructure =
    input.kind === "type" ||
    input.kind === "rule" ||
    ((input.kind === "status" || input.kind === "delete") &&
      input.resource === "types")
  const prefixes: (readonly unknown[])[] = isCountry
    ? [
        keys.adminCountries,
        keys.publicCountries,
        ["locations", "public", "structure", ...(countryId ? [countryId] : [])],
      ]
    : isStructure
      ? [
          keys.adminTypes(countryId!),
          keys.adminRules(countryId!),
          keys.publicStructure(countryId!),
          keys.adminAreas(countryId!),
          keys.publicAreas(countryId!),
        ]
      : [
          keys.adminAreas(countryId!),
          keys.publicAreas(countryId!),
          keys.publicAreas(""),
          keys.paths,
        ]
  // Country lifecycle also changes visibility of every dependent public location.
  if (isCountry && countryId)
    prefixes.push(
      keys.publicAreas(countryId),
      keys.adminAreas(countryId),
      keys.adminTypes(countryId),
      keys.adminRules(countryId),
      keys.paths
    )
  await Promise.all(
    [
      ...prefixes,
      ["registration", "directory"],
      ["registration", "location-children"],
    ].map((queryKey) => client.invalidateQueries({ queryKey }))
  )
}

// Bulk callers reuse the same transports and invalidation, without per-row refetches/toasts.
export function useLocationBulkActions(
  resource: "countries" | "types" | "areas" | "parent-rules",
  countryId: string
) {
  const client = useQueryClient()
  return {
    onDelete: async (id: string) => {
      if (resource === "parent-rules") {
        const [parentId, childId] = id.split(":")
        if (!parentId || !childId) throw new Error("Invalid parent rule.")
        return api.deleteParentRule(parentId, childId)
      }
      return api.deleteRecord(resource, id)
    },
    onDeactivate: async (id: string) => {
      if (resource === "parent-rules")
        throw new Error("Parent rules cannot be deactivated.")
      return api.setRecordActive(resource, id, false)
    },
    onReactivate: async (id: string) => {
      if (resource === "parent-rules")
        throw new Error("Parent rules cannot be reactivated.")
      return api.setRecordActive(resource, id, true)
    },
    onComplete: () =>
      resource === "countries"
        ? Promise.all(
            [
              keys.all,
              ["registration", "directory"],
              ["registration", "location-children"],
            ].map((queryKey) => client.invalidateQueries({ queryKey }))
          )
        : invalidateLocationMutation(
            client,
            resource === "parent-rules"
              ? {
                  kind: "rule",
                  countryId,
                  parentId: "",
                  childId: "",
                  remove: true,
                }
              : {
                  kind: "status",
                  resource,
                  id: countryId,
                  countryId,
                  active: false,
                }
          ),
  }
}
