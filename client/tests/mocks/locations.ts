import { http, HttpResponse } from "msw/http"

const origin = "https://api.vmis.test/api/v1"

export const dzongkhagType = {
  id: "20000000-0000-4000-8000-000000000001",
  code: "DZONGKHAG",
  name: "Dzongkhag",
  is_active: true,
}

export const thimphu = {
  id: "20000000-0000-4000-8000-000000000002",
  location_type_id: dzongkhagType.id,
  parent_id: null,
  code: "THIMPHU",
  name: "Thimphu",
  is_active: true,
}

const page = (data: unknown[]) =>
  HttpResponse.json({
    data,
    meta: {
      page: 1,
      page_size: 100,
      total_items: data.length,
      total_pages: 1,
      has_next: false,
      has_previous: false,
    },
  })

/** One Dzongkhag with nothing below it, enough for most address fields. */
export const locationHandlers = [
  http.get(`${origin}/locations/hierarchy`, () =>
    HttpResponse.json({ data: { types: [dzongkhagType], parent_rules: [] } })
  ),
  http.get(`${origin}/locations/roots`, () => page([thimphu])),
  http.get(`${origin}/locations/areas`, () => page([thimphu])),
  http.get(`${origin}/locations/:id/children`, () => page([])),
  http.get(`${origin}/locations/:id/path`, () =>
    HttpResponse.json({ data: { locations: [thimphu] } })
  ),
]
