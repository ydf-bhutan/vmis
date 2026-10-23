# Bhutan dzongkhag boundaries

The map uses the Dzongkhag Boundary layer published by Bhutan's National Spatial Data Infrastructure (NSDI), National Land Commission Secretariat. The source is listed as open data at <https://nsdi.systems.gov.bt/data/Boundaries?keyword=dzongkhag>.

Source layer: <https://nsdi.systems.gov.bt/server/rest/services/Hosted/Dzongkhag_Boundary/FeatureServer/0>

Snapshot downloaded on 2026-10-01 with:

```text
https://nsdi.systems.gov.bt/server/rest/services/Hosted/Dzongkhag_Boundary/FeatureServer/0/query?where=1%3D1&outFields=dzongkhag%2Cdzo_code&returnGeometry=true&outSR=4326&f=geojson
```

The source contains 20 dzongkhags. `scripts/prepare-dzongkhags.py` retains their names and stable district codes, rounds coordinates, and simplifies the polygon rings. This produces `public/maps/bhutan-dzongkhags.geojson` for the client to load. To refresh the asset, download the source GeoJSON and run `python scripts/prepare-dzongkhags.py path/to/source.geojson` from `client/`.

The colors on the map identify districts only. Counts are requested from the public VMIS network endpoints and joined to polygons by normalized Dzongkhag names, with two known spelling variants handled in the map component. VMIS uses location UUIDs for detail requests; the NSDI codes stay only in the boundary asset for local polygon identity. No counts are included in the boundary file. The enlarged Dzongkhag outline reprojects the selected polygon from this same file; separate Gewog and Chiwog boundary shapes are not available in this asset.

The endpoint definitions and counting rules are documented in [locations.md](../../../../server/docs/locations.md). The Gewog and Chiwog list shows current volunteer totals from registered profile locations, while the map itself shows the Dzongkhag outline.
