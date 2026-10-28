# Catalog list controls and sorting

Categories & Frameworks uses one frontend status menu and column-header sorting.
The status menu does not contain ordering options. List permissions, status-write
permissions and the geography `locations.read_inactive` guard are unchanged.

| List                                                                          | Name ordering                                                                                                                       |
| ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Event Types, Skills, Occupations, SDGs, GNH Pillars, Focus Areas, Badge Rules | `sort_by=name&sort_order=asc` or `desc`                                                                                             |
| Admin Qualifications                                                          | `sort_order=asc` or `desc`; defaults to ascending name                                                                              |
| Admin Countries and location-area table                                       | `sort=name` or `sort=-name`                                                                                                         |
| Admin Location Types                                                          | optional `sort=name` or `sort=-name`; omission retains level / display order / name hierarchy                                       |
| Organization Types, Resource Categories, Volunteer Terms                      | Existing full-reference-list consumers sort before client pagination; Organization Types also supports its existing sequence number |

`GET /api/v1/admin/qualifications` accepts the new optional `sort_order` query
parameter. `GET /api/v1/admin/locations/types` accepts the new optional `sort`
parameter. Both use Literal allowlists, return 422 for unsupported values and
apply SQLAlchemy column ordering before pagination, with a deterministic ID
tie-breaker. Search, active-state restrictions and permission checks remain in
the same query/request path. No schema migration is required.

Tree/location hierarchy traversal retains its existing display order. Parent rules
have no active-status field, so no status filter is invented for that view.

From `server/`, isolated checks without a database:

```sh
uv run pytest tests/unit/catalogs/test_catalog_sorting.py tests/integration/catalogs/test_catalog_sort_http.py -q
```

These cover query validation/forwarding, pre-pagination order, search/status
predicates, deterministic ties and the default location-type hierarchy. Actual
database integration and browser API fixtures are separate verification layers.
