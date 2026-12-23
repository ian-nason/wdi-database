"""Unit tests for the full-WDI build's parsing/validation logic (no network)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_database as b  # noqa: E402


def test_baseline_arithmetic():
    assert b.N_YEARS == 66 and b.YEAR_MIN == 1960 and b.YEAR_MAX == 2025
    assert b.BASELINE["aggregates"] + b.BASELINE["countries"] == b.BASELINE["entities"]
    assert b.BASELINE["series_public"] + len(b.SIPRI_SERIES) == b.BASELINE["series_catalog"]
    assert b.BASELINE["observations"] == 1491 * 266 * 66
    assert b.BASELINE["slice_view_rows"] == 266 * 2 * 25


def test_source_pins():
    assert len(b.ZIP_SHA256) == 64 and b.ZIP_BYTES == 283702710
    assert set(b.MEMBERS) == {"WDICSV.csv", "WDICountry.csv", "WDISeries.csv",
                              "WDIcountry-series.csv", "WDIfootnote.csv",
                              "WDIseries-time.csv"}
    for h in b.MEMBERS.values():
        assert len(h) == 64 and int(h, 16) >= 0


def test_sipri_exclusion_is_exact():
    # The rights gate must break the build if the licensing landscape moves.
    assert sorted(b.SIPRI_SERIES) == [
        "MS.MIL.MPRT.KD", "MS.MIL.XPND.CD", "MS.MIL.XPND.CN",
        "MS.MIL.XPND.GD.ZS", "MS.MIL.XPND.ZS", "MS.MIL.XPRT.KD"]
    assert "SIPRI" in b.SIPRI_REASON and "api.worldbank.org" in b.SIPRI_REASON


def test_year_label_parsing():
    assert b.parse_year_label("YR2004") == 2004
    assert b.parse_year_label("yr2004") == 2004          # observed lower-case variant
    assert b.parse_year_label("YR2000    ") == 2000      # observed padded variant
    with pytest.raises(b.BuildError):
        b.parse_year_label("YR20")
    with pytest.raises(b.BuildError):
        b.parse_year_label("2004")


def test_column_maps_cover_published_layouts():
    assert [c for c, _ in b.COUNTRY_COLS][0] == "Country Code"
    assert len(b.COUNTRY_COLS) == 31
    assert [c for c, _ in b.SERIES_COLS][0] == "Series Code"
    assert len(b.SERIES_COLS) == 20
    assert [n for _, n in b.SERIES_COLS].count("license_type") == 1
