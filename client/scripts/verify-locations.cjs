// Run with `node scripts/verify-locations.cjs` from client. Uses the installed
// TypeScript compiler and Node assertions; no additional testing stack.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const ts = require("typescript")
const root = path.resolve(__dirname, "..")
const cache = new Map()
const requests = []
const invalidations = []
const mocks = {
  "@/lib/api/http": {
    apiRequest: async (url, options = {}) => {
      requests.push({ url, options })
      return { data: [], meta: { has_next: false } }
    },
  },
  "@/lib/api/authenticated-request": {
    authenticatedApiRequest: async (url, options = {}) => {
      requests.push({ url, options })
      return { data: [], meta: { has_next: false } }
    },
  },
  "@tanstack/react-query": {
    useMutation: (options) => options,
    useQueryClient: () => ({
      invalidateQueries: async ({ queryKey }) => invalidations.push(queryKey),
    }),
    useQuery: (options) => options,
  },
  sonner: { toast: { success: () => {} } },
}
function load(relative) {
  const direct = path.resolve(root, relative)
  const filename = fs.existsSync(direct)
    ? direct
    : direct.replace(/\.ts$/, "/index.ts")
  if (cache.has(filename)) return cache.get(filename)
  const output = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
    },
  }).outputText
  const loaded = { exports: {} }
  cache.set(filename, loaded.exports)
  const resolve = (name) =>
    mocks[name] ??
    (name.startsWith("@/") ? load(name.slice(2) + ".ts") : require(name))
  new Function("require", "module", "exports", output)(
    resolve,
    loaded,
    loaded.exports
  )
  return loaded.exports
}
async function main() {
  const utils = load("features/locations/lib/location-utils.ts")
  const schemas = load("features/locations/schemas/location-schemas.ts")
  const publicApi = load("features/locations/api/locations-api.ts")
  const adminApi = load("features/locations/api/admin-locations-api.ts")
  const keys = load("features/locations/api/query-keys.ts").locationKeys
  const countryId = "00000000-0000-4000-8000-000000000001",
    typeId = "00000000-0000-4000-8000-000000000002"
  let checks = 0
  const check = (run) => {
    run()
    checks++
  }
  const country = {
    name: " Sample ",
    official_name: "",
    iso2: " ab ",
    iso3: "abc",
    numeric_code: "007",
    structured_locations_enabled: true,
    is_active: true,
  }
  check(() => assert.equal(schemas.countrySchema.parse(country).iso2, "AB"))
  check(() =>
    assert.equal(schemas.countrySchema.parse(country).official_name, null)
  )
  check(() =>
    assert(!schemas.countrySchema.safeParse({ ...country, iso2: "A" }).success)
  )
  check(() =>
    assert(
      !schemas.countrySchema.safeParse({ ...country, numeric_code: "7" })
        .success
    )
  )
  const area = {
    country_id: countryId,
    location_type_id: typeId,
    parent_id: null,
    name: "Town",
    local_name: "",
    code: "",
    latitude: "",
    longitude: "",
    sort_order: "0",
    is_active: true,
  }
  check(() => assert.equal(schemas.locationSchema.parse(area).latitude, null))
  check(() =>
    assert.equal(
      schemas.locationSchema.parse({ ...area, latitude: "-27.123456" })
        .latitude,
      -27.123456
    )
  )
  check(() =>
    assert(
      !schemas.locationSchema.safeParse({ ...area, latitude: "91" }).success
    )
  )
  check(() =>
    assert(
      !schemas.locationSchema.safeParse({ ...area, longitude: "Infinity" })
        .success
    )
  )
  check(() =>
    assert(
      !schemas.locationSchema.safeParse({ ...area, latitude: "27.1234567" })
        .success
    )
  )
  check(() =>
    assert(
      !schemas.locationSchema.safeParse({ ...area, sort_order: "1.2" }).success
    )
  )
  check(() =>
    assert(
      !schemas.parentRuleSchema.safeParse({
        parent_type_id: typeId,
        child_type_id: typeId,
      }).success
    )
  )
  const types = [
    { id: "a", country_id: countryId, level_order: 10 },
    { id: "b", country_id: countryId, level_order: 20 },
    { id: "c", country_id: countryId, level_order: 20 },
    { id: "d", country_id: countryId, level_order: 30 },
  ]
  const rules = [
    { parent_type_id: "a", child_type_id: "b" },
    { parent_type_id: "a", child_type_id: "c" },
    { parent_type_id: "b", child_type_id: "d" },
    { parent_type_id: "c", child_type_id: "d" },
  ]
  check(() =>
    assert.deepEqual(
      utils.allowedParentTypes(types[3], types, rules).map((row) => row.id),
      ["b", "c"]
    )
  )
  check(() =>
    assert.deepEqual(
      utils.allowedParentTypes(types[3], types, []).map((row) => row.id),
      ["a", "b", "c"]
    )
  )
  check(() => assert.equal(utils.canBeRoot("b", rules), false))
  check(() => assert.equal(utils.canBeRoot("a", rules), true))
  check(() =>
    assert.deepEqual(utils.nextCascadePath(["a", "b", "d"], 1, "c"), ["a", "c"])
  )
  check(() =>
    assert.deepEqual(utils.nextCascadePath(["a", "b", "d"], 0, null), [])
  )
  check(() =>
    assert.equal(
      utils.queryString({ q: "A & B", is_active: false, parent_id: undefined }),
      "?q=A+%26+B&is_active=false"
    )
  )
  check(() =>
    assert.notDeepEqual(keys.publicAreas(countryId), keys.adminAreas(countryId))
  )
  const hooks = load("features/locations/hooks/use-public-locations.ts")
  check(() =>
    assert.equal(
      hooks.useLocationChildren(countryId, "", {}, true).enabled,
      false
    )
  )
  check(() =>
    assert.notDeepEqual(
      hooks.useLocationChildren(countryId, "a").queryKey,
      hooks.useLocationChildren(countryId, "b").queryKey
    )
  )
  await publicApi.searchLocations({
    q: "Thimphu",
    country_id: countryId,
    location_type_code: "STATE",
  })
  check(() =>
    assert(
      requests
        .at(-1)
        .url.includes("/api/v1/locations/search?q=Thimphu&country_id=")
    )
  )
  await adminApi.moveLocation("node", "new-parent")
  check(() =>
    assert.deepEqual(JSON.parse(requests.at(-1).options.body), {
      parent_id: "new-parent",
    })
  )
  await adminApi.setRecordActive("areas", "node", false, true)
  check(() =>
    assert.equal(
      requests.at(-1).url,
      "/api/v1/admin/locations/node/deactivate?cascade=true"
    )
  )
  await adminApi.updateCountry("country", { name: "Changed" })
  check(() => assert.equal(requests.at(-1).options.method, "PATCH"))
  const mutation = load(
    "features/locations/hooks/use-location-mutations.ts"
  ).useLocationMutation()
  await mutation.onSuccess(null, {
    kind: "move",
    id: "node",
    countryId,
    parentId: "new-parent",
  })
  check(() =>
    assert(
      invalidations.some(
        (key) =>
          JSON.stringify(key) === JSON.stringify(keys.adminAreas(countryId))
      )
    )
  )
  check(() =>
    assert(
      invalidations.every(
        (key) =>
          key[0] === "locations" ||
          (key[0] === "registration" &&
            ["directory", "location-children"].includes(key[1]))
      )
    )
  )
  for (const family of ["directory", "location-children"]) {
    check(() =>
      assert(
        invalidations.some(
          (key) => key[0] === "registration" && key[1] === family
        )
      )
    )
  }
  invalidations.length = 0
  await mutation.onSuccess(null, {
    kind: "rule",
    countryId,
    parentId: "a",
    childId: "b",
  })
  check(() =>
    assert(
      invalidations.some(
        (key) =>
          JSON.stringify(key) ===
          JSON.stringify(keys.publicStructure(countryId))
      )
    )
  )
  console.log(
    `${checks} location contract, validation, hierarchy, query and invalidation checks passed.`
  )
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
