import { describe, expect, it } from "vitest"
import type { LocationType, ParentRule } from "../types"
import {
  allowedParentTypes,
  canBeRoot,
  nextCascadePath,
  queryString,
  statusParams,
} from "./location-utils"

const locationType = (
  id: string,
  country: string,
  level: number
): LocationType => ({
  id,
  country_id: country,
  level_order: level,
  name: id,
  code: id,
  category: "ADMINISTRATIVE",
  is_required: false,
  is_active: true,
  sort_order: level,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
})

describe("location hierarchy rules", () => {
  const district = locationType("district", "bhutan", 1)
  const block = locationType("block", "bhutan", 2)
  const village = locationType("village", "bhutan", 3)
  const foreign = locationType("foreign", "india", 1)
  const types = [district, block, village, foreign]

  it("only offers earlier levels from the same country without configured rules", () => {
    expect(allowedParentTypes(village, types, [])).toEqual([district, block])
    expect(allowedParentTypes(undefined, types, [])).toEqual([])
  })

  it("honors configured parent edges and root restrictions", () => {
    const rules: ParentRule[] = [
      {
        parent_type_id: "block",
        child_type_id: "village",
        created_at: "2026-01-01",
      },
    ]
    expect(allowedParentTypes(village, types, rules)).toEqual([block])
    expect(canBeRoot("village", rules)).toBe(false)
    expect(canBeRoot("district", rules)).toBe(true)
  })

  it("drops descendant selections when an ancestor changes or is cleared", () => {
    expect(
      nextCascadePath(["district", "block", "village"], 1, "new-block")
    ).toEqual(["district", "new-block"])
    expect(nextCascadePath(["district", "block", "village"], 1, null)).toEqual([
      "district",
    ])
  })

  it("retains false and zero in filters while omitting empty values", () => {
    expect(
      queryString({ active: false, page: 0, search: "", absent: null })
    ).toBe("?active=false&page=0")
    expect(statusParams("all")).toEqual({ include_inactive: true })
    expect(statusParams("inactive")).toEqual({ is_active: false })
  })
})
