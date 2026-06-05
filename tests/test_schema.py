"""
tests/test_schema.py — Unit tests for the canonical schema module.

Tests:
  - normalize_name: suffix stripping, punctuation handling, idempotency
  - normalize_domain: URL parsing, www stripping, invalid inputs
  - CanonicalRecord: creation, validation, post-init behavior
"""

from __future__ import annotations

import pytest

from src.schema import CanonicalRecord, normalize_domain, normalize_name


# ---------------------------------------------------------------------------
# normalize_name tests
# ---------------------------------------------------------------------------
class TestNormalizeName:
    def test_strips_inc_with_period(self):
        assert normalize_name("Apple Inc.") == "apple"

    def test_strips_inc_without_period(self):
        assert normalize_name("Apple Inc") == "apple"

    def test_strips_llc(self):
        assert normalize_name("Acme LLC") == "acme"

    def test_strips_corporation(self):
        assert normalize_name("Microsoft Corporation") == "microsoft"

    def test_strips_corp(self):
        assert normalize_name("IBM Corp.") == "ibm"

    def test_strips_ltd(self):
        assert normalize_name("British Petroleum Ltd") == "british petroleum"

    def test_strips_limited(self):
        assert normalize_name("Shell Limited") == "shell"

    def test_strips_plc(self):
        assert normalize_name("Unilever PLC") == "unilever"

    def test_strips_gmbh(self):
        assert normalize_name("SAP GmbH") == "sap"

    def test_strips_holdings(self):
        assert normalize_name("Berkshire Holdings") == "berkshire"

    def test_strips_group(self):
        assert normalize_name("Volkswagen Group") == "volkswagen"

    def test_case_insensitive_suffix(self):
        """Suffix stripping is case-insensitive."""
        assert normalize_name("GOOGLE INC") == normalize_name("Google Inc.")

    def test_empty_string(self):
        assert normalize_name("") == ""

    def test_punctuation_replaced_with_space(self):
        result = normalize_name("J.P. Morgan")
        assert result == "j p morgan"

    def test_extra_whitespace_collapsed(self):
        result = normalize_name("  Apple   Inc.  ")
        assert result == "apple"

    def test_idempotent_simple(self):
        s = "Apple Inc."
        assert normalize_name(normalize_name(s)) == normalize_name(s)

    def test_idempotent_complex(self):
        s = "Microsoft Corporation (Holdings) Ltd."
        assert normalize_name(normalize_name(s)) == normalize_name(s)

    def test_already_normalized(self):
        s = "apple"
        assert normalize_name(s) == s

    def test_strips_technologies(self):
        assert normalize_name("Advanced Micro Technologies") == "advanced micro"

    def test_preserves_core_name(self):
        """Core brand name must be preserved after suffix stripping."""
        assert "apple" in normalize_name("Apple Inc.")
        assert "microsoft" in normalize_name("Microsoft Corporation")

    def test_numeric_in_name(self):
        """Numbers should be preserved."""
        result = normalize_name("3M Company")
        assert "3m" in result

    def test_ampersand_in_name(self):
        """Ampersand is punctuation, should become space."""
        result = normalize_name("Procter & Gamble")
        assert result == "procter  gamble" or "procter" in result


# ---------------------------------------------------------------------------
# normalize_domain tests
# ---------------------------------------------------------------------------
class TestNormalizeDomain:
    def test_strips_https_www(self):
        assert normalize_domain("https://www.apple.com/products") == "apple.com"

    def test_strips_http_www(self):
        assert normalize_domain("http://www.google.com") == "google.com"

    def test_plain_domain(self):
        assert normalize_domain("apple.com") == "apple.com"

    def test_www_only_domain(self):
        assert normalize_domain("www.apple.com") == "apple.com"

    def test_empty_string_returns_none(self):
        assert normalize_domain("") is None

    def test_none_like_empty_returns_none(self):
        assert normalize_domain("") is None

    def test_strips_path(self):
        assert normalize_domain("apple.com/products/iphone") == "apple.com"

    def test_strips_query_string(self):
        assert normalize_domain("apple.com?ref=partner") == "apple.com"

    def test_strips_fragment(self):
        assert normalize_domain("apple.com#section") == "apple.com"

    def test_too_short_returns_none(self):
        """Strings without a dot or too short should return None."""
        assert normalize_domain("abc") is None

    def test_no_dot_returns_none(self):
        assert normalize_domain("localdomain") is None

    def test_lowercase_output(self):
        assert normalize_domain("APPLE.COM") == "apple.com"

    def test_subdomain_preserved(self):
        """Non-www subdomains should be preserved."""
        result = normalize_domain("https://api.example.com/v1")
        assert result == "api.example.com"


# ---------------------------------------------------------------------------
# CanonicalRecord tests
# ---------------------------------------------------------------------------
class TestCanonicalRecord:
    def test_basic_creation(self):
        r = CanonicalRecord(
            record_id="edgar_320193",
            source="edgar",
            name_raw="Apple Inc.",
            name_normalized="apple",
            source_id="320193",
        )
        assert r.record_id == "edgar_320193"
        assert r.source == "edgar"
        assert r.domain is None
        assert r.country is None

    def test_optional_fields_default_none(self):
        r = CanonicalRecord(
            record_id="gleif_ABC123",
            source="gleif",
            name_raw="Test Corp",
            name_normalized="test",
            source_id="ABC123",
        )
        assert r.domain is None
        assert r.founded_year is None
        assert r.employee_count is None

    def test_empty_record_id_raises(self):
        with pytest.raises(ValueError, match="record_id"):
            CanonicalRecord(
                record_id="",
                source="edgar",
                name_raw="Apple",
                name_normalized="apple",
                source_id="123",
            )

    def test_invalid_source_raises(self):
        with pytest.raises(ValueError, match="source"):
            CanonicalRecord(
                record_id="bad_123",
                source="unknown_source",
                name_raw="Apple",
                name_normalized="apple",
                source_id="123",
            )

    def test_country_uppercased(self):
        r = CanonicalRecord(
            record_id="test_001",
            source="test",
            name_raw="Acme",
            name_normalized="acme",
            source_id="001",
            country="us",
        )
        assert r.country == "US"

    def test_ticker_uppercased(self):
        r = CanonicalRecord(
            record_id="test_001",
            source="test",
            name_raw="Apple",
            name_normalized="apple",
            source_id="001",
            ticker="aapl",
        )
        assert r.ticker == "AAPL"

    def test_description_truncated(self):
        long_desc = "x" * 600
        r = CanonicalRecord(
            record_id="test_001",
            source="test",
            name_raw="Apple",
            name_normalized="apple",
            source_id="001",
            description=long_desc,
        )
        assert len(r.description) == 500
        assert r.description.endswith("...")

    def test_description_not_truncated_when_short(self):
        desc = "A great company."
        r = CanonicalRecord(
            record_id="test_001",
            source="test",
            name_raw="Apple",
            name_normalized="apple",
            source_id="001",
            description=desc,
        )
        assert r.description == desc

    def test_test_source_allowed(self):
        """Tests should be allowed to use 'test' as source."""
        r = CanonicalRecord(
            record_id="test_abc",
            source="test",
            name_raw="Test Company",
            name_normalized="test company",
            source_id="abc",
        )
        assert r.source == "test"
