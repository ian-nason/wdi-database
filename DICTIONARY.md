# World Development Indicators (full release) Data Dictionary

Seven base tables and two views over `observations`:

`original_scope_2000_2024` (13,300 rows): GDP per capita
(NY.GDP.PCAP.CD) + GDP growth (NY.GDP.MKTP.KD.ZG), 2000-2024 --
the original datapond WDI slice's scope, column-compatible with
the wdi-slice artifact's view of the same name (wb_code =
country_code).

`wdi_slice_scope` (52,668 rows): the three wdi-slice series
(SP.DYN.LE00.IN, NY.GDP.PCAP.CD, NY.GDP.MKTP.KD.ZG), 1960-2025,
column-compatible with wdi-slice's observations table. Both
views add no rows and are not counted in `_metadata` totals.

Rights: 1,491 of 1,497 series are CC BY-4.0 and shipped in
full; the 6 'SIPRI terms and conditions' military series
(series.in_public_subset = false) carry catalog metadata only --
their observations, footnotes and country-series notes are not
redistributed here.

## country_series

World Bank country x series metadata notes (sources and methodology specific to an entity-series pair), public subset

Rows: 7,538

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| country_code | VARCHAR | 0.0% | ABW | entities.country_code |
| series_code | VARCHAR | 0.0% | BM.KLT.DINV.CD.WD | series.series_code |
| description | VARCHAR | 0.0% | 2001 and 2011 represent census data, while the modeled estimates follow linea... |  |

## entities

All 266 WDI reporting entities: 217 countries/economies and 49 aggregates (is_aggregate = true: empty Region in the source country metadata, plus the residual 'Not classified' bucket INX). Carries every WDICountry.csv field verbatim (economy descriptors and history: national-accounts base/reference years, latest censuses and surveys, lending category, income group). country_code is the World Bank 3-letter code, not guaranteed ISO 3166-1 alpha-3 (e.g. XKX, CHI)

Rows: 266

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| country_code | VARCHAR | 0.0% | ABW | entities.country_code |
| short_name | VARCHAR | 0.0% | Afghanistan |  |
| table_name | VARCHAR | 0.0% | Afghanistan |  |
| long_name | VARCHAR | 0.0% | Africa Eastern and Southern |  |
| alpha2_code | VARCHAR | 0.8% | 1A |  |
| currency_unit | VARCHAR | 18.4% | Afghan afghani |  |
| special_notes | VARCHAR | 49.2% | 22 countries, stretching from the westernmost point of Africa, across the equ... |  |
| region | VARCHAR | 18.4% | East Asia & Pacific |  |
| income_group | VARCHAR | 18.4% | High income |  |
| wb2_code | VARCHAR | 0.4% | 1A |  |
| national_accounts_base_year | VARCHAR | 19.5% | 1990 |  |
| national_accounts_reference_year | VARCHAR | 62.8% | - |  |
| sna_price_valuation | VARCHAR | 19.5% | Value Added at Purchasers’ Prices (VAP) |  |
| lending_category | VARCHAR | 45.5% | Blend |  |
| other_groups | VARCHAR | 77.4% | Euro area |  |
| system_of_national_accounts | VARCHAR | 19.9% | Country uses the 1968 System of National Accounts methodology |  |
| alternative_conversion_factor | VARCHAR | 100.0% |  |  |
| ppp_survey_year | VARCHAR | 100.0% |  |  |
| bop_manual_in_use | VARCHAR | 26.3% | BPM5 (Converted into BPM6 by IMF) |  |
| external_debt_reporting_status | VARCHAR | 54.9% | Actual |  |
| system_of_trade | VARCHAR | 35.3% | General trade system |  |
| government_accounting_concept | VARCHAR | 40.6% | Budgetary central government |  |
| imf_data_dissemination_standard | VARCHAR | 29.3% | Enhanced General Data Dissemination System (e-GDDS) |  |
| latest_population_census | VARCHAR | 19.5% | 1943 |  |
| latest_household_survey | VARCHAR | 32.7% | COVID-19 MENA Monitor Household Survey, 2021 |  |
| income_expenditure_data_source | VARCHAR | 36.8% | 1-2-3 survey (1-2-3), 2012/13 |  |
| vital_registration_complete | VARCHAR | 54.9% | Yes |  |
| latest_agricultural_census | VARCHAR | 41.4% | 2000 |  |
| latest_industrial_data | VARCHAR | 44.7% | 1973 |  |
| latest_trade_data | VARCHAR | 28.2% | 1995 |  |
| latest_water_withdrawal_data | VARCHAR | 100.0% |  |  |
| is_aggregate | BOOLEAN | 0.0% | false |  |

## footnotes

World Bank cell-level footnotes (country x series x year) for the public subset, year parsed from the published YRnnnn label; codes normalized to upper case (313 entity + 2 series source rows were lower-case variants)

Rows: 837,534

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| country_code | VARCHAR | 0.0% | ABW | entities.country_code |
| series_code | VARCHAR | 0.0% | AG.LND.AGRI.K2 | series.series_code |
| year | SMALLINT | 0.0% | 1960 |  |
| footnote | VARCHAR | 0.0% | 
Covers air carriers designated by the U.S Department of Transportation as ma... |  |

## observations

Dense series x entity x year grid, 1960-2025, for the 1,491 CC BY-4.0 series: every (series_code, country_code, year) cell is present; NULL value = published empty cell (not reported), 0.0 = true reported zero. The 6 series with series.in_public_subset = false have no rows here. Source (WDI, id 2) and release (2026-12-16) are constants; see source_release

Rows: 26,175,996

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | AG.CON.FERT.PT.ZS | series.series_code |
| country_code | VARCHAR | 0.0% | ABW | entities.country_code |
| year | SMALLINT | 0.0% | 1960 |  |
| value | DOUBLE | 65.3% | -0.0001 |  |

## series

The full WDI series catalog (1,497 series) with definitions, units, topics, sources, aggregation methods and the World Bank's per-series License Type. in_public_subset = false flags the 6 SIPRI-licensed military series whose observations are not redistributed in this artifact (see exclusion_reason)

Rows: 1,497

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | AG.CON.FERT.PT.ZS | series.series_code |
| topic | VARCHAR | 0.0% | Economic Policy & Debt: Balance of payments: Capital & financial account |  |
| series_name | VARCHAR | 0.0% | ARI treatment (% of children under 5 taken to a health provider) |  |
| short_definition | VARCHAR | 100.0% |  |  |
| long_definition | VARCHAR | 0.0% | A composite index representing coverage of essential health services based on... |  |
| unit_of_measure | VARCHAR | 19.6% | % |  |
| periodicity | VARCHAR | 2.5% | Ad hoc [adhoc] |  |
| base_period | VARCHAR | 100.0% |  |  |
| other_notes | VARCHAR | 77.0% | 1. Reference period: In the WDI and Gender Databases, the reference period re... |  |
| aggregation_method | VARCHAR | 23.2% | Aggregate values are computed by UNODC. For additional information, please se... |  |
| limitations_and_exceptions | VARCHAR | 40.5% | A common perception is that most of the available freshwater resources are vi... |  |
| notes_from_original_source | VARCHAR | 99.5% | Use and distribution of these data are subject to Stockholm International Pea... |  |
| general_comments | VARCHAR | 96.9% | Statistical concept(s): Although the lack of sufficiently detailed data makes... |  |
| source | VARCHAR | 0.0% | 2009-2011 Progress Reports, UN Office for Disaster Risk Reduction (UNDRR), ur... |  |
| statistical_concept_and_methodology | VARCHAR | 0.0% | Methodology: "This indicator presents the total value of all merchandise expo... |  |
| development_relevance | VARCHAR | 12.2% | "In developing economies growth in energy use is closely related to growth in... |  |
| related_source_links | VARCHAR | 100.0% |  |  |
| other_web_links | VARCHAR | 100.0% |  |  |
| related_indicators | VARCHAR | 100.0% |  |  |
| license_type | VARCHAR | 0.0% | CC BY-4.0 |  |
| in_public_subset | BOOLEAN | 0.0% | false |  |
| exclusion_reason | VARCHAR | 99.6% | World Bank License Type 'SIPRI terms and conditions' (not CC BY-4.0); observa... |  |

## series_time

World Bank series x year notes (mostly reference-period notes)

Rows: 146

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | DT.DOD.PVLX.CD | series.series_code |
| year | SMALLINT | 0.0% | 1990 |  |
| description | VARCHAR | 0.0% | Averages for regions/groups are based on country-level data around 1990. |  |

## source_files

SHA-256 of each member of the pinned WDI_CSV.zip

Rows: 6

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| file_name | VARCHAR | 0.0% | WDICSV.csv |  |
| sha256 | VARCHAR | 0.0% | 34842bf3e14050cd34f6792ba63d64fc559a7ab83eafaab68fad1ae8e8901dc8 |  |

## source_release

The single pinned source release this artifact was built from: WDI (source id 2), edition 2026-12-16, official bulk CSV, with hash, URL, terms and attribution

Rows: 1

| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| source_id | INTEGER | 0.0% | 2 |  |
| source_name | VARCHAR | 0.0% | World Development Indicators |  |
| edition | DATE | 0.0% | 2026-12-16 |  |
| bulk_generated | DATE | 0.0% | 2026-12-18 |  |
| retrieved | DATE | 0.0% | 2026-12-22 |  |
| bulk_url | VARCHAR | 0.0% | https://databank.worldbank.org/data/download/WDI_CSV.zip |  |
| zip_sha256 | VARCHAR | 0.0% | f7354ba43bff804fcaf52592c6847b843501e6042cfdf7ae23f30dffd33a5ccb |  |
| zip_bytes | BIGINT | 0.0% | 283702710 |  |
| terms_url | VARCHAR | 0.0% | https://www.worldbank.org/ext/en/legal/terms-conditions/datasets |  |
| license | VARCHAR | 0.0% | CC BY 4.0 (per-series License Type; see series.license_type) |  |
| attribution | VARCHAR | 0.0% | World Development Indicators, The World Bank (CC BY 4.0, https://creativecomm... |  |

## original_scope_2000_2024


| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.MKTP.KD.ZG | series.series_code |
| wb_code | VARCHAR | 0.0% | ABW | entities.country_code |
| year | INTEGER | 0.0% | 2000 |  |
| value | DOUBLE | 3.7% | -0.003925316607464424 |  |

## wdi_slice_scope


| Column | Type | Nulls | Example | Join |
|--------|------|-------|---------|------|
| series_code | VARCHAR | 0.0% | NY.GDP.MKTP.KD.ZG | series.series_code |
| wb_code | VARCHAR | 0.0% | ABW | entities.country_code |
| year | INTEGER | 0.0% | 1960 |  |
| value | DOUBLE | 11.9% | -0.000867174831171269 |  |
