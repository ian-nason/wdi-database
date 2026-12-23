# World Development Indicators — full release

The World Bank's **World Development Indicators** (WDI, API source 2),
edition **2026-12-16**, as a single queryable DuckDB database built from the
official bulk CSV release: the full series catalog, all 266 reporting
entities (217 countries/economies + 49 aggregates), the dense published
observation grid 1960–2025, cell-level footnotes, country-series notes and
series-time notes.

| Database table | Rows | Contents |
|---|---:|---|
| `series` | 1,497 | Full WDI series catalog: definitions, units, topics, sources, aggregation methods, per-series License Type, `in_public_subset` |
| `entities` | 266 | Every WDI reporting entity with the complete World Bank country metadata (region, income group, lending category, national-accounts base years, latest censuses/surveys), `is_aggregate` |
| `observations` | 26,175,996 | Dense series × entity × year grid for the 1,491 CC BY-4.0 series; `value` NULL = not reported, 0.0 = true zero |
| `footnotes` | 837,534 | World Bank cell-level footnotes (country × series × year), public subset |
| `country_series` | 7,538 | Country × series metadata notes (entity-specific sources/methodology), public subset |
| `series_time` | 146 | Series × year notes (reference-period notes) |
| `source_release` | 1 | The pinned source release: edition, bulk URL, SHA-256, terms, attribution |
| `source_files` | 6 | SHA-256 of each member of the pinned `WDI_CSV.zip` |
| `original_scope_2000_2024` | 13,300 | **View** (adds no rows): GDP per capita + GDP growth, 2000–2024 — the original datapond WDI slice scope, column-compatible with `wdi-slice` |
| `wdi_slice_scope` | 52,668 | **View** (adds no rows): the three `wdi-slice` series, 1960–2025, column-compatible with `wdi-slice.observations` |

## Scope: the complete CC BY-4.0 subset (not "full WDI")

The 2026-12-16 bulk release carries **1,497 series**. The World Bank's
dataset terms grant CC BY 4.0 "unless specifically labeled otherwise"; the
series catalog's **License Type** column is that label. 1,491 series are
labeled `CC BY-4.0` and are shipped **in full**. The 6 series labeled
**"SIPRI terms and conditions"** — `MS.MIL.MPRT.KD`, `MS.MIL.XPND.CD`,
`MS.MIL.XPND.CN`, `MS.MIL.XPND.GD.ZS`, `MS.MIL.XPND.ZS`, `MS.MIL.XPRT.KD`
(SIPRI military expenditure / arms transfers) — are **not redistributed**:
their observations, footnotes and country-series notes are excluded. Their
catalog rows remain with `series.in_public_subset = false` and the direct
World Bank retrieval path in `series.exclusion_reason`, so the exclusion is
visible inside the dataset. One further indicator (`SH.DTH.OCVD.ZS`) is
listed in the API catalog (1,498 entries) but carries no data anywhere and
is absent from the bulk release.

## Grid semantics (deliberate)

- **Dense, lossless grid.** Within the public subset, one `observations` row
  exists for every series × entity × year cell (1,491 × 266 × 66). A
  published empty cell is a row with `value NULL` ("not reported"); `0.0` is
  a true reported zero. Nothing is imputed or dropped, and **no
  series-entity pair is absent**: the only cells missing from the full
  1,497-series grid are the 6 excluded SIPRI series, identifiable via
  `series.in_public_subset`.
- **Keying.** The WDI data model keys observations by source × release ×
  series × entity × period. This artifact pins a single source (WDI, id 2)
  and a single release (2026-12-16), both recorded in `source_release`, so
  the observation key is `(series_code, country_code, year)` — verified
  unique at build time.
- **Aggregates are distinguishable.** `entities.is_aggregate` is `true` for
  the 48 World Bank groupings with empty `Region` in the source country
  metadata and for `INX` ("Not classified"), which ships data but no
  metadata row. Filter `NOT is_aggregate` for country-level analysis.
- **`country_code` is the World Bank 3-letter code**, not guaranteed
  ISO 3166-1 alpha-3 (Kosovo `XKX`, Channel Islands `CHI`; aggregate codes
  like `WLD` are not ISO codes). No ISO mapping is invented.
- **Observation status / decimals.** The bulk release publishes no per-cell
  observation-status or decimals fields; the API's `obs_status` is empty and
  `decimal` is a constant display hint on the sampled vintage. Cell-level
  qualification ships as `footnotes`.

## Relationship to `wdi-slice`

The existing
[`wdi-slice`](https://huggingface.co/datasets/Nason/wdi-slice-database)
artifact is untouched and remains functional; this artifact does not replace
it. Both are pinned to WDI edition 2026-12-16. The views
`original_scope_2000_2024` (GDP per capita + GDP growth, 2000–2024; 13,300
rows, 490 nulls, 6 true zeros — the slice's recorded control figures) and
`wdi_slice_scope` (the slice's three series, 1960–2025; 52,668 rows)
reproduce the slice's scopes column-for-column (`wb_code` = `country_code`).
At build time every cell of the pinned slice was compared against this
artifact (same edition via the alternate official delivery route —
per-indicator zips there, the one-file bulk release here): 0 missing cells,
identical NULL/zero patterns, 0 cells differing beyond 1e-12 relative. The
two routes print decimals with different digit counts, so 32,888 of 52,668
cells differ in the ~15th significant digit only (max relative difference
5.0e-15); none is a genuine revision.

## Source edition (pinned)

`https://databank.worldbank.org/data/download/WDI_CSV.zip` (served from
`databankfiles.worldbank.org/public/ddpext_download/WDI_CSV.zip`),
283,702,710 bytes, SHA-256
`f7354ba43bff804fcaf52592c6847b843501e6042cfdf7ae23f30dffd33a5ccb`,
Last-Modified 2026-12-18 12:20:43 GMT, retrieved 2026-12-22. WDI edition
2026-12-16 (API source-2 `lastupdated`), confirmed unchanged at both ends of
the harvest. Per-member SHA-256 are pinned in `build_database.py` and stored
in `source_files`. The World Bank regenerates this file each release:
rebuilding against a newer edition requires re-pinning.

## Build

```bash
python build_database.py --zip <path>/WDI_CSV.zip --out data/wdi.duckdb \
    [--slice-db <pinned wdi-slice.duckdb>] [--validation-out evidence/validation.json]
python -m pytest tests/
```

The build fails closed on: source hash drift, catalog layout drift, a change
in the set of non-CC-BY series, non-dense source grid, duplicate observation
keys, referential breaks, or any baseline count mismatch.

## Rights

CC BY 4.0 for everything shipped
([terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets),
checked 2026-12-22). Required attribution: **World Development Indicators,
The World Bank. License: CC BY 4.0.** This redistribution is not endorsed by
The World Bank. SIPRI-licensed series are excluded as described above.
