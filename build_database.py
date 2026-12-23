#!/usr/bin/env python3
"""Build the full World Development Indicators (WDI) release as a native
DuckDB file, from the World Bank's official bulk CSV release.

SCOPE. The complete WDI database (World Bank API "source 2"), edition
"lastupdated 2026-12-16" (bulk file generated 2026-12-18): all 266 reporting
entities (217 countries/economies + 49 aggregates) x full published year
range 1960-2025, with the full series catalog (1,497 series), country
metadata, country-series metadata, per-cell footnotes and series-time notes.

PUBLIC SUBSET (rights). The World Bank publishes a per-series "License Type"
in the series catalog. 1,491 of the 1,497 series are CC BY-4.0 and their
observations are shipped in full. The remaining 6 series
(MS.MIL.MPRT.KD, MS.MIL.XPND.CD, MS.MIL.XPND.CN, MS.MIL.XPND.GD.ZS,
MS.MIL.XPND.ZS, MS.MIL.XPRT.KD) are published by the World Bank under
"SIPRI terms and conditions" (Stockholm International Peace Research
Institute), which is not an open redistribution license: their observations,
footnotes and country-series notes are EXCLUDED from this artifact. Their
series-catalog rows are retained (World Bank catalog metadata) flagged
``in_public_subset = false`` with ``exclusion_reason``, so the exclusion is
visible in-dataset and the series remain discoverable. Retrieval path for
the excluded values (direct from the World Bank, subject to SIPRI's terms):
``https://api.worldbank.org/v2/country/all/indicator/<code>?source=2&format=json&per_page=20000``
or the bulk file below.

GRID SEMANTICS (lossless reconstruction of the published cell grid). The
source bulk file publishes a DENSE grid: one row per (series x entity) with
all 66 year columns, empty cell = "not reported". ``observations`` preserves
that grid exactly for the 1,491 public series: every (series_code,
country_code, year) triple in 1,491 x 266 x 66 is present as a row
(26,175,996 rows); ``value`` is SQL NULL where the source cell is empty and
0.0 only where the source publishes a true zero. There are NO absent
series-entity pairs within the public subset -- the only observation rows
missing from the full 1,497-series grid are the 6 excluded SIPRI series
(series.in_public_subset = false). Within this artifact, source (=2, WDI)
and release (=2026-12-16) are constants recorded in ``source_release``; the
observation key is therefore (series_code, country_code, year), unique by
construction and verified at build time.

Source (pinned): https://databank.worldbank.org/data/download/WDI_CSV.zip
(redirects to databankfiles.worldbank.org/public/ddpext_download/WDI_CSV.zip),
283,702,710 bytes, SHA-256
f7354ba43bff804fcaf52592c6847b843501e6042cfdf7ae23f30dffd33a5ccb,
Last-Modified 2026-12-18 12:20:43 GMT, retrieved 2026-12-22. The World Bank
regenerates this file each release; the pinned hash freezes this edition.

Usage:
    python build_database.py --zip <path>/WDI_CSV.zip --out data/wdi.duckdb \
        [--slice-db <pinned wdi-slice.duckdb>] [--validation-out <json>]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

SOURCE_PAGE = "https://datatopics.worldbank.org/world-development-indicators/"
BULK_URL = "https://databank.worldbank.org/data/download/WDI_CSV.zip"
TERMS_URL = "https://www.worldbank.org/ext/en/legal/terms-conditions/datasets"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
ATTRIBUTION = ("World Development Indicators, The World Bank "
               "(CC BY 4.0, https://creativecommons.org/licenses/by/4.0/)")

WDI_EDITION = "2026-12-16"      # API source-2 "lastupdated" for this release
BULK_GENERATED = "2026-12-18"   # Last-Modified of the bulk zip
RETRIEVED = "2026-12-22"
YEAR_MIN, YEAR_MAX = 1960, 2025
N_YEARS = YEAR_MAX - YEAR_MIN + 1

ZIP_SHA256 = "f7354ba43bff804fcaf52592c6847b843501e6042cfdf7ae23f30dffd33a5ccb"
ZIP_BYTES = 283702710
MEMBERS = {
    "WDICSV.csv": "756fa7fd1a0e1077c04372a60de4dd6732db109e4d1258448ac8b637154886ad",
    "WDICountry.csv": "a9d409e0566bcf4699f6a927074ef0c24ab8705b799264c455b24a6a40f6b942",
    "WDISeries.csv": "574c4f6eb558778f71c01f6235d16543e69efd52b4160df2d272d3e4d900acf5",
    "WDIcountry-series.csv": "a3a6a27a4a6708e6cb8cddf1a480b02c9f3b7efe46cd1cd35c89355a2b0903ef",
    "WDIfootnote.csv": "75641a28590554c3a303caaf740931ab8c53340742ab37948689fa07dc4ae209",
    "WDIseries-time.csv": "34842bf3e14050cd34f6792ba63d64fc559a7ab83eafaab68fad1ae8e8901dc8",
}

# WDICSV.csv carries ASCII-folded / shortened display names for these 9
# entities; WDICountry.csv's Table Name is authoritative and is what the
# entities table stores. Any OTHER divergence fails the build.
KNOWN_NAME_VARIANTS = {
    "TEA": "East Asia & Pacific (IDA & IBRD countries)",
    "TEC": "Europe & Central Asia (IDA & IBRD countries)",
    "TLA": "Latin America & the Caribbean (IDA & IBRD countries)",
    "TSS": "Sub-Saharan Africa (IDA & IBRD countries)",
    "CIV": "Cote d'Ivoire",
    "CUW": "Curacao",
    "STP": "Sao Tome and Principe",
    "TUR": "Turkiye",
    "VIR": "Virgin Islands (U.S.)",
}

SIPRI_SERIES = ("MS.MIL.MPRT.KD", "MS.MIL.XPND.CD", "MS.MIL.XPND.CN",
                "MS.MIL.XPND.GD.ZS", "MS.MIL.XPND.ZS", "MS.MIL.XPRT.KD")
SIPRI_REASON = ("World Bank License Type 'SIPRI terms and conditions' (not CC BY-4.0); "
                "observations/footnotes/country-series notes not redistributed here. "
                "Retrieve directly from the World Bank, subject to SIPRI's terms: "
                "https://api.worldbank.org/v2/country/all/indicator/<series_code>"
                "?source=2&format=json&per_page=20000 or the bulk file "
                "https://databank.worldbank.org/data/download/WDI_CSV.zip")

BASELINE = {
    "entities": 266,
    "aggregates": 49,          # 48 empty-Region metadata rows + INX ("Not classified")
    "countries": 217,
    "series_catalog": 1497,
    "series_public": 1491,
    "observations": 1491 * 266 * N_YEARS,   # 26,175,996
    "slice_view_rows": 266 * 2 * 25,        # original_scope_2000_2024: 13,300
}

COUNTRY_COLS = [
    ("Country Code", "country_code"), ("Short Name", "short_name"),
    ("Table Name", "table_name"), ("Long Name", "long_name"),
    ("2-alpha code", "alpha2_code"), ("Currency Unit", "currency_unit"),
    ("Special Notes", "special_notes"), ("Region", "region"),
    ("Income Group", "income_group"), ("WB-2 code", "wb2_code"),
    ("National accounts base year", "national_accounts_base_year"),
    ("National accounts reference year", "national_accounts_reference_year"),
    ("SNA price valuation", "sna_price_valuation"),
    ("Lending category", "lending_category"), ("Other groups", "other_groups"),
    ("System of National Accounts", "system_of_national_accounts"),
    ("Alternative conversion factor", "alternative_conversion_factor"),
    ("PPP survey year", "ppp_survey_year"),
    ("Balance of Payments Manual in use", "bop_manual_in_use"),
    ("External debt Reporting status", "external_debt_reporting_status"),
    ("System of trade", "system_of_trade"),
    ("Government Accounting concept", "government_accounting_concept"),
    ("IMF data dissemination standard", "imf_data_dissemination_standard"),
    ("Latest population census", "latest_population_census"),
    ("Latest household survey", "latest_household_survey"),
    ("Source of most recent Income and expenditure data", "income_expenditure_data_source"),
    ("Vital registration complete", "vital_registration_complete"),
    ("Latest agricultural census", "latest_agricultural_census"),
    ("Latest industrial data", "latest_industrial_data"),
    ("Latest trade data", "latest_trade_data"),
    ("Latest water withdrawal data", "latest_water_withdrawal_data"),
]

SERIES_COLS = [
    ("Series Code", "series_code"), ("Topic", "topic"),
    ("Indicator Name", "series_name"), ("Short definition", "short_definition"),
    ("Long definition", "long_definition"), ("Unit of measure", "unit_of_measure"),
    ("Periodicity", "periodicity"), ("Base Period", "base_period"),
    ("Other notes", "other_notes"), ("Aggregation method", "aggregation_method"),
    ("Limitations and exceptions", "limitations_and_exceptions"),
    ("Notes from original source", "notes_from_original_source"),
    ("General comments", "general_comments"), ("Source", "source"),
    ("Statistical concept and methodology", "statistical_concept_and_methodology"),
    ("Development relevance", "development_relevance"),
    ("Related source links", "related_source_links"),
    ("Other web links", "other_web_links"),
    ("Related indicators", "related_indicators"),
    ("License Type", "license_type"),
]


class BuildError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv_rows(z: zipfile.ZipFile, member: str) -> list[list[str]]:
    csv.field_size_limit(16_000_000)
    return list(csv.reader(io.TextIOWrapper(z.open(member), encoding="utf-8-sig",
                                            newline="")))


def verify_zip(zip_path: Path) -> zipfile.ZipFile:
    got = sha256_file(zip_path)
    if zip_path.stat().st_size != ZIP_BYTES or got != ZIP_SHA256:
        raise BuildError(
            f"{zip_path.name}: got {zip_path.stat().st_size} B sha256 {got}; expected "
            f"{ZIP_BYTES} B sha256 {ZIP_SHA256}. The World Bank regenerates this file; "
            "re-pin the source edition before building.")
    z = zipfile.ZipFile(zip_path)
    names = set(z.namelist())
    if names != set(MEMBERS):
        raise BuildError(f"zip member list changed: {sorted(names)}")
    for m, want in MEMBERS.items():
        h = hashlib.sha256()
        with z.open(m) as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != want:
            raise BuildError(f"zip member {m}: sha256 {h.hexdigest()} != pinned {want}")
    return z


def parse_year_label(raw: str) -> int:
    m = re.fullmatch(r"YR(\d{4})", raw.strip().upper())
    if not m:
        raise BuildError(f"unparseable year label {raw!r}")
    return int(m.group(1))


def build(zip_path: Path, out: Path, slice_db: Path | None,
          csv_dir: Path | None) -> dict:
    import duckdb
    from datapond_build.metadata import (build_columns_table, ensure_metadata,
                                         export_dictionary, user_tables)

    z = verify_zip(zip_path)

    # ---- metadata files (small; parsed in Python) -------------------------
    crows = read_csv_rows(z, "WDICountry.csv")
    if [c for c, _ in COUNTRY_COLS] != crows[0]:
        raise BuildError(f"WDICountry.csv layout changed: {crows[0]}")
    countries = {r[0]: r for r in crows[1:] if r and r[0]}
    if len(countries) != len(crows) - 1:
        raise BuildError("duplicate or empty Country Code in WDICountry.csv")

    srows = read_csv_rows(z, "WDISeries.csv")
    if [c for c, _ in SERIES_COLS] != srows[0]:
        raise BuildError(f"WDISeries.csv layout changed: {srows[0]}")
    series = {r[0]: r for r in srows[1:] if r and r[0]}
    if len(series) != len(srows) - 1:
        raise BuildError("duplicate or empty Series Code in WDISeries.csv")
    lic_i = [n for _, n in SERIES_COLS].index("license_type")
    sipri_found = sorted(c for c, r in series.items() if r[lic_i] != "CC BY-4.0")
    if sipri_found != sorted(SIPRI_SERIES):
        raise BuildError(f"non-CC-BY series set changed: {sipri_found}; "
                         "re-audit the rights ledger before building")

    csrows = read_csv_rows(z, "WDIcountry-series.csv")
    if csrows[0] != ["CountryCode", "SeriesCode", "DESCRIPTION"]:
        raise BuildError("WDIcountry-series.csv layout changed")
    strows = read_csv_rows(z, "WDIseries-time.csv")
    if strows[0] != ["SeriesCode", "Year", "DESCRIPTION"]:
        raise BuildError("WDIseries-time.csv layout changed")

    # ---- the big files go through DuckDB's CSV reader ---------------------
    # (extract to csv_dir so read_csv can stream them)
    csv_dir = csv_dir or out.parent / "wdi_csv_extract"
    csv_dir.mkdir(parents=True, exist_ok=True)
    for m in ("WDICSV.csv", "WDIfootnote.csv"):
        p = csv_dir / m
        if not p.exists() or sha256_file(p) != MEMBERS[m]:
            z.extract(m, csv_dir)
            if sha256_file(p) != MEMBERS[m]:
                raise BuildError(f"extracted {m} does not match the pinned hash")

    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    wal = out.with_suffix(out.suffix + ".wal")
    if wal.exists():
        wal.unlink()
    con = duckdb.connect(str(out))
    con.execute("SET memory_limit='4GB'")
    con.execute("SET threads=4")
    con.execute(f"SET temp_directory='{csv_dir}/duckdb_tmp'")

    # entities ---------------------------------------------------------------
    ent_cols_sql = ",\n            ".join(
        f"{n} VARCHAR" for _, n in COUNTRY_COLS[1:])
    con.execute(f"""
        CREATE TABLE entities (
            country_code VARCHAR PRIMARY KEY,
            {ent_cols_sql},
            is_aggregate BOOLEAN NOT NULL
        )""")
    # Every WDICountry field is kept verbatim (empty -> NULL). INX ("Not
    # classified") ships data but no metadata row; it is synthesized as an
    # aggregate-like residual bucket, exactly as published.
    def ent_row(code: str, r: list[str] | None) -> list:
        if r is None:  # INX
            vals = [code, "Not classified", "Not classified", "Not classified"]
            vals += [None] * (len(COUNTRY_COLS) - 4)
            return vals + [True]
        vals = [x.strip() if x.strip() else None for x in r]
        region_i = [n for _, n in COUNTRY_COLS].index("region")
        return vals + [vals[region_i] is None]

    wide_codes = {r[0] for r in con.execute(
        f"SELECT DISTINCT \"Country Code\" FROM read_csv('{csv_dir}/WDICSV.csv', header=true, all_varchar=true)").fetchall()}
    missing_meta = sorted(wide_codes - set(countries))
    if missing_meta != ["INX"]:
        raise BuildError(f"entities without metadata changed: {missing_meta}")
    extra_meta = sorted(set(countries) - wide_codes)
    if extra_meta:
        raise BuildError(f"metadata entities missing from the data grid: {extra_meta}")
    ent_rows = [ent_row(c, countries.get(c)) for c in sorted(wide_codes)]
    con.executemany(
        f"INSERT INTO entities VALUES ({','.join('?' * (len(COUNTRY_COLS) + 1))})",
        ent_rows)

    # series ------------------------------------------------------------------
    ser_cols_sql = ",\n            ".join(f"{n} VARCHAR" for _, n in SERIES_COLS[1:])
    con.execute(f"""
        CREATE TABLE series (
            series_code VARCHAR PRIMARY KEY,
            {ser_cols_sql},
            in_public_subset BOOLEAN NOT NULL,
            exclusion_reason VARCHAR
        )""")
    ser_rows = []
    for code in sorted(series):
        vals = [x.strip() if x.strip() else None for x in series[code]]
        pub = code not in SIPRI_SERIES
        ser_rows.append(vals + [pub, None if pub else SIPRI_REASON])
    con.executemany(
        f"INSERT INTO series VALUES ({','.join('?' * (len(SERIES_COLS) + 2))})",
        ser_rows)

    # source release + files --------------------------------------------------
    con.execute("""
        CREATE TABLE source_release (
            source_id INTEGER, source_name VARCHAR, edition DATE,
            bulk_generated DATE, retrieved DATE, bulk_url VARCHAR,
            zip_sha256 VARCHAR, zip_bytes BIGINT, terms_url VARCHAR,
            license VARCHAR, attribution VARCHAR)""")
    con.execute("INSERT INTO source_release VALUES (2, 'World Development Indicators', "
                "?, ?, ?, ?, ?, ?, ?, 'CC BY 4.0 (per-series License Type; see series.license_type)', ?)",
                [WDI_EDITION, BULK_GENERATED, RETRIEVED, BULK_URL, ZIP_SHA256,
                 ZIP_BYTES, TERMS_URL, ATTRIBUTION])
    con.execute("CREATE TABLE source_files (file_name VARCHAR PRIMARY KEY, sha256 VARCHAR)")
    con.executemany("INSERT INTO source_files VALUES (?,?)", sorted(MEMBERS.items()))

    # observations ------------------------------------------------------------
    year_cols = [str(y) for y in range(YEAR_MIN, YEAR_MAX + 1)]
    wide_cols = {"Country Name": "VARCHAR", "Country Code": "VARCHAR",
                 "Indicator Name": "VARCHAR", "Indicator Code": "VARCHAR",
                 **{y: "DOUBLE" for y in year_cols}}
    cols_arg = "{" + ", ".join(f"'{k}': '{v}'" for k, v in wide_cols.items()) + "}"
    hdr = con.execute(f"SELECT * FROM read_csv('{csv_dir}/WDICSV.csv', header=true, "
                      f"columns={cols_arg}) LIMIT 0").description
    if [c[0] for c in hdr] != list(wide_cols):
        raise BuildError("WDICSV.csv column layout changed")
    con.execute("""
        CREATE TABLE observations (
            series_code VARCHAR NOT NULL,
            country_code VARCHAR NOT NULL,
            year SMALLINT NOT NULL,
            value DOUBLE)""")
    vals_list = ", ".join(f'"{y}"' for y in year_cols)
    sipri_list = ", ".join(f"'{c}'" for c in SIPRI_SERIES)
    con.execute(f"""
        INSERT INTO observations
        SELECT series_code, country_code, ({YEAR_MIN - 1} + i)::SMALLINT AS year,
               vals[i] AS value
        FROM (
            SELECT "Indicator Code" AS series_code, "Country Code" AS country_code,
                   [{vals_list}] AS vals
            FROM read_csv('{csv_dir}/WDICSV.csv', header=true, columns={cols_arg})
            WHERE "Indicator Code" NOT IN ({sipri_list})
        ), range(1, {N_YEARS + 1}) t(i)
        ORDER BY series_code, country_code, year""")

    # name agreement + wide-grid shape checks
    pairs = con.execute(f"""
        SELECT DISTINCT "Country Code", "Country Name"
        FROM read_csv('{csv_dir}/WDICSV.csv', header=true, all_varchar=true)""").fetchall()
    if len(pairs) != len(ent_rows):
        raise BuildError(f"WDICSV carries {len(pairs)} distinct code/name pairs, "
                         f"expected {len(ent_rows)}")
    bad = []
    for code, name in pairs:
        want = ("Not classified" if code == "INX"
                else KNOWN_NAME_VARIANTS.get(code, countries[code][2]))
        if name != want:
            bad.append((code, name, want))
    if bad:
        raise BuildError(f"WDICSV names disagree with entities beyond the known "
                         f"variants: {bad[:5]} ({len(bad)} total)")
    wide_pairs, wide_series = con.execute(
        f"SELECT count(*), count(DISTINCT \"Indicator Code\") FROM "
        f"read_csv('{csv_dir}/WDICSV.csv', header=true, all_varchar=true)").fetchone()
    if wide_series != len(series) or wide_pairs != len(series) * len(ent_rows):
        raise BuildError(f"wide grid not dense: {wide_pairs} rows, {wide_series} series")

    # footnotes ---------------------------------------------------------------
    con.execute("""
        CREATE TABLE footnotes (
            country_code VARCHAR NOT NULL,
            series_code VARCHAR NOT NULL,
            year SMALLINT NOT NULL,
            footnote VARCHAR NOT NULL)""")
    fn_label_bad = con.execute(f"""
        SELECT count(*) FROM read_csv('{csv_dir}/WDIfootnote.csv', header=true,
            all_varchar=true, quote='"')
        WHERE NOT regexp_matches(upper(trim(Year)), '^YR[0-9]{{4}}$')""").fetchone()[0]
    if fn_label_bad:
        raise BuildError(f"{fn_label_bad} footnote year labels unparseable")
    # A few published footnote rows carry case variants of valid codes (313
    # entity codes like 'aze', 2 series codes like 'sh.STA.BFED.ZS'). Codes
    # are case-insensitively unique in both catalogs (verified for series
    # below; entity codes are all upper-case), so footnote codes are
    # normalized to the catalog's canonical form. NOTE: 27 catalog series
    # codes are legitimately lower-case (ASPIRE 'per_*'), so series codes map
    # through a case-insensitive join, never a blanket upper().
    n_coll = con.execute("SELECT count(*) - count(DISTINCT upper(series_code)) "
                         "FROM series").fetchone()[0]
    if n_coll:
        raise BuildError("series codes are not case-insensitively unique")
    con.execute(f"""
        INSERT INTO footnotes
        SELECT upper(f.CountryCode) AS country_code, s.series_code,
               CAST(substr(upper(trim(f.Year)), 3) AS SMALLINT) AS year,
               f.DESCRIPTION
        FROM read_csv('{csv_dir}/WDIfootnote.csv', header=true, all_varchar=true) f
        JOIN series s ON upper(f.SeriesCode) = upper(s.series_code)
        WHERE s.series_code NOT IN ({sipri_list})
        ORDER BY s.series_code, country_code, year""")
    fn_total, fn_sipri = con.execute(f"""
        SELECT count(*), count(*) FILTER (upper(SeriesCode) IN ({sipri_list}))
        FROM read_csv('{csv_dir}/WDIfootnote.csv', header=true, all_varchar=true)
        """).fetchone()
    fn_kept = con.execute("SELECT count(*) FROM footnotes").fetchone()[0]
    if fn_kept != fn_total - fn_sipri:
        raise BuildError(f"footnote rows lost in the canonical-code join: kept "
                         f"{fn_kept}, expected {fn_total} - {fn_sipri}")

    # country_series + series_time -------------------------------------------
    con.execute("""
        CREATE TABLE country_series (
            country_code VARCHAR NOT NULL,
            series_code VARCHAR NOT NULL,
            description VARCHAR NOT NULL)""")
    con.executemany("INSERT INTO country_series VALUES (?,?,?)",
                    [r for r in csrows[1:] if r and r[1] not in SIPRI_SERIES])
    con.execute("""
        CREATE TABLE series_time (
            series_code VARCHAR NOT NULL,
            year SMALLINT NOT NULL,
            description VARCHAR NOT NULL)""")
    con.executemany("INSERT INTO series_time VALUES (?,?,?)",
                    [(r[0], parse_year_label(r[1]), r[2])
                     for r in strows[1:] if r and r[0] not in SIPRI_SERIES])

    # views (compatibility with the wdi-slice artifact) ------------------------
    con.execute("""
        CREATE VIEW original_scope_2000_2024 AS
        SELECT series_code, country_code AS wb_code, year::INTEGER AS year, value
        FROM observations
        WHERE series_code IN ('NY.GDP.PCAP.CD', 'NY.GDP.MKTP.KD.ZG')
          AND year BETWEEN 2000 AND 2024""")
    con.execute("""
        CREATE VIEW wdi_slice_scope AS
        SELECT series_code, country_code AS wb_code, year::INTEGER AS year, value
        FROM observations
        WHERE series_code IN ('SP.DYN.LE00.IN', 'NY.GDP.PCAP.CD', 'NY.GDP.MKTP.KD.ZG')""")

    # ---- reconciliation -----------------------------------------------------
    obs = {}
    (obs["observations"], obs["null_values"], obs["true_zero_values"],
     obs["distinct_keys"]) = con.execute("""
        SELECT count(*), count(*) FILTER (value IS NULL),
               count(*) FILTER (value = 0.0),
               count(DISTINCT series_code || '|' || country_code || '|' || year)
        FROM observations""").fetchone()
    if obs["distinct_keys"] != obs["observations"]:
        raise BuildError("duplicate observation keys")
    obs["entities"] = con.execute("SELECT count(*) FROM entities").fetchone()[0]
    obs["aggregates"] = con.execute(
        "SELECT count(*) FROM entities WHERE is_aggregate").fetchone()[0]
    obs["countries"] = obs["entities"] - obs["aggregates"]
    obs["series_catalog"] = con.execute("SELECT count(*) FROM series").fetchone()[0]
    obs["series_public"] = con.execute(
        "SELECT count(*) FROM series WHERE in_public_subset").fetchone()[0]
    obs["slice_view_rows"], obs["slice_view_nulls"], obs["slice_view_zeros"] = con.execute(
        "SELECT count(*), count(*) FILTER (value IS NULL), count(*) FILTER (value = 0.0) "
        "FROM original_scope_2000_2024").fetchone()
    obs["empty_series"] = con.execute("""
        SELECT count(*) FROM (SELECT series_code FROM observations
        GROUP BY 1 HAVING count(value) = 0)""").fetchone()[0]
    obs["empty_series_entity_pairs"] = con.execute("""
        SELECT count(*) FROM (SELECT series_code, country_code FROM observations
        GROUP BY 1, 2 HAVING count(value) = 0)""").fetchone()[0]
    # referential closure
    for t, col in (("observations", "country_code"), ("footnotes", "country_code"),
                   ("country_series", "country_code")):
        n = con.execute(f"SELECT count(*) FROM {t} a LEFT JOIN entities e USING ({col}) "
                        "WHERE e.country_code IS NULL").fetchone()[0]
        if n:
            raise BuildError(f"{t}: {n} rows with unknown {col}")
    for t in ("observations", "footnotes", "country_series", "series_time"):
        n = con.execute(f"SELECT count(*) FROM {t} a LEFT JOIN series s USING (series_code) "
                        "WHERE s.series_code IS NULL").fetchone()[0]
        if n:
            raise BuildError(f"{t}: {n} rows with unknown series_code")
    # footnote cells that point at absent (NULL) grid cells are allowed but counted
    obs["footnote_rows"] = con.execute("SELECT count(*) FROM footnotes").fetchone()[0]
    obs["footnotes_on_null_cells"] = con.execute("""
        SELECT count(*) FROM footnotes f JOIN observations o
        ON (f.series_code = o.series_code AND f.country_code = o.country_code
            AND f.year = o.year)
        WHERE o.value IS NULL""").fetchone()[0]
    obs["footnotes_outside_grid_years"] = con.execute(
        f"SELECT count(*) FROM footnotes WHERE year NOT BETWEEN {YEAR_MIN} AND {YEAR_MAX}"
    ).fetchone()[0]

    mism = {k: (BASELINE[k], obs[k]) for k in BASELINE if obs[k] != BASELINE[k]}
    if mism:
        raise BuildError(f"baseline reconciliation failed: {mism}")

    # per-topic-group partition summary
    obs["partition_summary"] = [
        {"topic_group": r[0], "series": r[1], "cells": r[2], "non_null": r[3],
         "true_zeros": r[4], "empty_series": r[5]}
        for r in con.execute("""
            WITH per_series AS (
                SELECT o.series_code,
                       coalesce(split_part(s.topic, ':', 1), '(no topic)') AS tg,
                       count(*) AS cells, count(o.value) AS non_null,
                       count(*) FILTER (o.value = 0.0) AS zeros
                FROM observations o JOIN series s USING (series_code)
                GROUP BY 1, 2)
            SELECT tg, count(*), sum(cells)::BIGINT, sum(non_null)::BIGINT,
                   sum(zeros)::BIGINT, count(*) FILTER (non_null = 0)
            FROM per_series GROUP BY 1 ORDER BY 1""").fetchall()]

    # slice revision comparison (same pinned vintage expected) ----------------
    if slice_db is not None:
        con.execute(f"ATTACH '{slice_db}' AS slice (READ_ONLY)")
        # The slice was built from the per-indicator CSV zips, this artifact
        # from the one-file bulk release -- the same 2026-12-16 vintage via
        # the alternate official delivery route. The two routes print decimal
        # values with slightly different digit counts, so cells are compared
        # both exactly and at 1e-12 relative tolerance; only the latter would
        # indicate a genuine revision.
        comp = con.execute("""
            SELECT count(*) AS slice_rows,
                   count(*) FILTER (o.series_code IS NULL) AS missing_in_new,
                   count(*) FILTER ((o.value IS NULL) <> (s.value IS NULL)) AS null_pattern_diffs,
                   count(*) FILTER (o.value IS DISTINCT FROM s.value) AS differing_exact,
                   count(*) FILTER (abs(o.value - s.value) >
                       1e-12 * greatest(abs(o.value), abs(s.value))) AS differing_beyond_1e12_rel,
                   max(abs(o.value - s.value) /
                       nullif(greatest(abs(o.value), abs(s.value)), 0)) AS max_rel_diff
            FROM slice.observations s
            LEFT JOIN observations o
              ON (s.series_code = o.series_code AND s.wb_code = o.country_code
                  AND s.year = o.year)""").fetchone()
        obs["slice_comparison"] = {
            "slice_rows": comp[0], "slice_cells_missing_in_new": comp[1],
            "null_pattern_diffs": comp[2],
            "differing_cells_exact_decimal_repr": comp[3],
            "differing_cells_beyond_1e-12_rel": comp[4],
            "max_rel_diff": comp[5],
            "note": ("exact-decimal differences reflect digit-count printing "
                     "between the two official delivery routes at the same "
                     "2026-12-16 vintage; genuine revisions would appear in "
                     "differing_cells_beyond_1e-12_rel"),
        }
        if comp[1] or comp[2] or comp[4]:
            raise BuildError(f"slice comparison found real divergence: {obs['slice_comparison']}")
        con.execute("DETACH slice")

    # ---- metadata, dictionary ----------------------------------------------
    descriptions = {
        "entities": ("All 266 WDI reporting entities: 217 countries/economies and 49 "
                     "aggregates (is_aggregate = true: empty Region in the source country "
                     "metadata, plus the residual 'Not classified' bucket INX). Carries "
                     "every WDICountry.csv field verbatim (economy descriptors and history: "
                     "national-accounts base/reference years, latest censuses and surveys, "
                     "lending category, income group). country_code is the World Bank "
                     "3-letter code, not guaranteed ISO 3166-1 alpha-3 (e.g. XKX, CHI)"),
        "series": ("The full WDI series catalog (1,497 series) with definitions, units, "
                   "topics, sources, aggregation methods and the World Bank's per-series "
                   "License Type. in_public_subset = false flags the 6 SIPRI-licensed "
                   "military series whose observations are not redistributed in this "
                   "artifact (see exclusion_reason)"),
        "observations": ("Dense series x entity x year grid, 1960-2025, for the 1,491 "
                         "CC BY-4.0 series: every (series_code, country_code, year) cell "
                         "is present; NULL value = published empty cell (not reported), "
                         "0.0 = true reported zero. The 6 series with "
                         "series.in_public_subset = false have no rows here. Source "
                         "(WDI, id 2) and release (2026-12-16) are constants; see "
                         "source_release"),
        "footnotes": ("World Bank cell-level footnotes (country x series x year) for the "
                      "public subset, year parsed from the published YRnnnn label; codes "
                      "normalized to upper case (313 entity + 2 series source rows were "
                      "lower-case variants)"),
        "country_series": ("World Bank country x series metadata notes (sources and "
                           "methodology specific to an entity-series pair), public subset"),
        "series_time": "World Bank series x year notes (mostly reference-period notes)",
        "source_release": ("The single pinned source release this artifact was built "
                           "from: WDI (source id 2), edition 2026-12-16, official bulk "
                           "CSV, with hash, URL, terms and attribution"),
        "source_files": "SHA-256 of each member of the pinned WDI_CSV.zip",
    }
    join_hints = {"country_code": "entities.country_code",
                  "wb_code": "entities.country_code",
                  "series_code": "series.series_code"}
    tables = user_tables(con)
    ensure_metadata(con, descriptions=descriptions, tables=tables,
                    source_url=SOURCE_PAGE,
                    license="CC BY 4.0 (World Bank WDI; 6 SIPRI-licensed series excluded)",
                    replace=True)
    tables_and_views = tables + ["original_scope_2000_2024", "wdi_slice_scope"]
    build_columns_table(con, join_hints=join_hints, tables=tables_and_views, quiet=True)
    export_dictionary(con, Path(__file__).resolve().parent / "DICTIONARY.md",
                      title="World Development Indicators (full release) Data Dictionary",
                      intro=[
                          "Seven base tables and two views over `observations`:",
                          "",
                          "`original_scope_2000_2024` (13,300 rows): GDP per capita",
                          "(NY.GDP.PCAP.CD) + GDP growth (NY.GDP.MKTP.KD.ZG), 2000-2024 --",
                          "the original datapond WDI slice's scope, column-compatible with",
                          "the wdi-slice artifact's view of the same name (wb_code =",
                          "country_code).",
                          "",
                          "`wdi_slice_scope` (52,668 rows): the three wdi-slice series",
                          "(SP.DYN.LE00.IN, NY.GDP.PCAP.CD, NY.GDP.MKTP.KD.ZG), 1960-2025,",
                          "column-compatible with wdi-slice's observations table. Both",
                          "views add no rows and are not counted in `_metadata` totals.",
                          "",
                          "Rights: 1,491 of 1,497 series are CC BY-4.0 and shipped in",
                          "full; the 6 'SIPRI terms and conditions' military series",
                          "(series.in_public_subset = false) carry catalog metadata only --",
                          "their observations, footnotes and country-series notes are not",
                          "redistributed here.",
                      ],
                      tables=tables_and_views, style="registry")
    counts = {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
              for t in tables_and_views}
    con.execute("CHECKPOINT")
    con.close()
    return {"table_rows": counts, "observed": obs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", type=Path, required=True, help="pinned WDI_CSV.zip")
    ap.add_argument("--out", type=Path, default=Path("data/wdi.duckdb"))
    ap.add_argument("--csv-dir", type=Path, default=None,
                    help="where the two big members are (or get) extracted")
    ap.add_argument("--slice-db", type=Path, default=None,
                    help="pinned wdi-slice.duckdb for the revision comparison")
    ap.add_argument("--validation-out", type=Path, default=None)
    args = ap.parse_args(argv)

    res = build(args.zip, args.out, args.slice_db, args.csv_dir)
    try:
        from datapond_build.publish import detect_build_provenance
        prov = detect_build_provenance(" ".join(sys.argv))
        bp = Path(__file__).resolve().parent / "evidence" / "build-receipt.json"
        bp.parent.mkdir(parents=True, exist_ok=True)
        bp.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    except Exception as e:  # provenance must never break a finished build
        print(f"warning: build receipt not written: {e}", file=sys.stderr)
    receipt = {
        "baseline": BASELINE,
        "observed": res["observed"],
        "table_rows": res["table_rows"],
        "edition": {"wdi_lastupdated": WDI_EDITION, "bulk_generated": BULK_GENERATED,
                    "retrieved": RETRIEVED},
        "source": {"url": BULK_URL, "zip_sha256": ZIP_SHA256, "zip_bytes": ZIP_BYTES,
                   "member_sha256": MEMBERS},
        "rights": {"license": "CC BY 4.0 (1,491 of 1,497 series)",
                   "excluded_series": list(SIPRI_SERIES),
                   "excluded_license": "SIPRI terms and conditions",
                   "terms_url": TERMS_URL, "license_url": LICENSE_URL,
                   "attribution": ATTRIBUTION, "date_checked": RETRIEVED},
        "reconciled": True,
    }
    if args.validation_out:
        args.validation_out.parent.mkdir(parents=True, exist_ok=True)
        args.validation_out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
