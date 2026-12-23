# Changelog

## 2026-12-22 — initial full release (edition 2026-12-16)

- First full World Development Indicators artifact (`wdi`), built from the
  official World Bank bulk CSV release `WDI_CSV.zip` (generated 2026-12-18,
  SHA-256 `f7354ba4…`, retrieved 2026-12-22), WDI edition 2026-12-16 (API
  source-2 `lastupdated`, confirmed identical before and after the harvest).
- 7 base tables: `source_release`, `source_files`, `series` (1,497),
  `entities` (266), `observations` (26,175,996 dense cells, 1,491 CC BY-4.0
  series × 266 entities × 1960–2025), `footnotes`, `country_series`,
  `series_time`; 2 views reproducing the `wdi-slice` artifact's scopes
  (`original_scope_2000_2024`, `wdi_slice_scope`).
- Rights: per-series License Type ledger. The 6 series labeled "SIPRI terms
  and conditions" (MS.MIL.\*) are excluded from `observations`, `footnotes`
  and `country_series`; their catalog rows remain with
  `in_public_subset = false` and the direct World Bank retrieval path.
- The existing `wdi-slice` artifact is untouched; this artifact does not
  replace it. At the shared 2026-12-16 edition, every `wdi-slice`
  observation cell is reproduced: 0 missing, identical NULL/zero patterns,
  0 cells beyond 1e-12 relative difference (32,888 cells differ only in the
  ~15th significant digit — decimal printing between the two delivery
  routes, max rel 5.0e-15). The slice's control figures (13,300 rows / 490
  nulls / 6 true zeros on the GDP pair view) reproduce exactly.
- Catalog note: the API source-2 catalog lists 1,498 indicators; one
  (`SH.DTH.OCVD.ZS`) carries no data via the API and is absent from the
  bulk release, so this artifact ships the 1,497-series bulk catalog.
