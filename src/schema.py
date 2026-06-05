"""
src/schema.py — Canonical schema and name normalization.

This is the most important module. Every data source normalizes into the
CanonicalRecord dataclass defined here. The normalize_name and normalize_domain
functions are called during ingestion AND during blocking — they must be
deterministic and idempotent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Legal-suffix patterns — order matters: strip in order from longest to shortest
# ---------------------------------------------------------------------------
LEGAL_SUFFIXES: list[str] = [
    r"\bincorporated\.?$",
    r"\bcorporation\.?$",
    r"\binternational\.?$",
    r"\btechnologies\.?$",
    r"\btechnology\.?$",
    r"\benterprises\.?$",
    r"\bsolutions\.?$",
    r"\bservices\.?$",
    r"\bholdings\.?$",
    r"\bsystems\.?$",
    r"\bglobal\.?$",
    r"\bcompany\.?$",
    r"\blimited\.?$",
    r"\bgroup\.?$",
    r"\binc\.?$",
    r"\bcorp\.?$",
    r"\bllc\.?$",
    r"\bltd\.?$",
    r"\bplc\.?$",
    r"\bgmbh\.?$",
    r"\bs\.a\.?$",
    r"\bb\.v\.?$",
    r"\bn\.v\.?$",
    r"\bse\.?$",
    r"\bsa\.?$",
    r"\bspa\.?$",
    r"\bsrl\.?$",
    r"\bag\.?$",
    r"\bco\.?$",
]

# Pre-compile all suffix patterns once at module load.
_SUFFIX_RE: list[re.Pattern[str]] = [
    re.compile(p, flags=re.IGNORECASE) for p in LEGAL_SUFFIXES
]


def normalize_name(raw: str) -> str:
    """
    Normalize a company name for comparison and blocking.

    Steps:
      1. Lower-case and strip surrounding whitespace.
      2. Replace all punctuation with a single space.
      3. Collapse multiple spaces.
      4. Iteratively strip known legal suffixes (e.g. Inc, LLC, Corp).
      5. Final whitespace collapse and strip.

    This function is idempotent: normalize_name(normalize_name(x)) == normalize_name(x).

    Args:
        raw: The raw company name string (any encoding).

    Returns:
        Normalized name string, suitable for MinHash / Jaro-Winkler comparison.
    """
    if not raw:
        return ""

    s: str = raw.lower().strip()
    # Replace all punctuation with space
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()

    # Strip legal suffixes — iterate until no more can be stripped
    changed = True
    while changed:
        changed = False
        for pattern in _SUFFIX_RE:
            new_s = pattern.sub("", s).strip()
            if new_s != s:
                s = re.sub(r"\s+", " ", new_s).strip()
                changed = True

    return s


def normalize_domain(url_or_domain: str) -> Optional[str]:
    """
    Extract a bare domain from a URL or raw domain string.

    Rules:
      - Strips protocol (http/https).
      - Strips leading ``www.``.
      - Strips path, query string, and fragment.
      - Returns None for empty, malformed, or trivially short strings.

    Args:
        url_or_domain: A URL like ``https://www.apple.com/products`` or a
            bare domain like ``apple.com``.

    Returns:
        Normalised domain string (e.g. ``apple.com``) or None.
    """
    if not url_or_domain:
        return None

    s: str = url_or_domain.strip().lower()
    if s.startswith("http"):
        parsed = urlparse(s)
        s = parsed.netloc

    # Strip leading www.
    if s.startswith("www."):
        s = s[4:]

    # Remove any trailing path / query / fragment
    s = s.split("/")[0].split("?")[0].split("#")[0]

    # Basic sanity checks
    if "." not in s or len(s) < 4:
        return None

    return s


# ---------------------------------------------------------------------------
# Canonical record dataclass
# ---------------------------------------------------------------------------
@dataclass
class CanonicalRecord:
    """
    The central data model. Every source (EDGAR, GLEIF, Wikidata) normalizes
    its raw data into a CanonicalRecord before writing to DuckDB.

    Attributes:
        record_id:        Unique identifier, format ``"{source}_{source_native_id}"``.
        source:           One of ``"edgar"``, ``"gleif"``, ``"wikidata"``.
        name_raw:         Original company name, never modified.
        name_normalized:  Result of :func:`normalize_name` applied to ``name_raw``.
        source_id:        Native identifier in the originating system
                          (CIK for EDGAR, LEI for GLEIF, QID for Wikidata).
        domain:           Bare website domain, no protocol, no path (e.g. ``apple.com``).
        country:          ISO 3166-1 alpha-2 country code (e.g. ``"US"``).
        city:             City name as a raw string.
        sic_code:         SIC code string (e.g. ``"3571"``), or NACE-prefixed for
                          non-EDGAR sources where no mapping exists (e.g. ``"NACE:C26"``).
        founded_year:     4-digit founding year integer.
        employee_count:   Most recent known headcount as an integer.
        ticker:           Primary exchange stock ticker, upper-cased.
        description:      Short company description, max 500 characters.
        state:            US state abbreviation (e.g. ``"CA"``), if applicable.
    """

    # Required fields
    record_id: str
    source: str
    name_raw: str
    name_normalized: str
    source_id: str

    # Optional fields — default to None
    domain: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    sic_code: Optional[str] = None
    founded_year: Optional[int] = None
    employee_count: Optional[int] = None
    ticker: Optional[str] = None
    description: Optional[str] = None
    state: Optional[str] = None

    def __post_init__(self) -> None:
        """
        Validate and coerce field values on construction.

        Raises:
            ValueError: If any required field is empty or source is unrecognised.
        """
        if not self.record_id:
            raise ValueError("record_id must not be empty")
        if not self.source:
            raise ValueError("source must not be empty")
        if self.source not in {"edgar", "gleif", "wikidata", "test"}:
            # Allow "test" source for unit tests
            raise ValueError(
                f"source must be one of edgar/gleif/wikidata/test, got: {self.source!r}"
            )
        if not self.name_raw:
            raise ValueError("name_raw must not be empty")
        if not self.source_id:
            raise ValueError("source_id must not be empty")

        # Truncate description to 500 chars
        if self.description and len(self.description) > 500:
            self.description = self.description[:497] + "..."

        # Upper-case country and ticker
        if self.country:
            self.country = self.country.upper()
        if self.ticker:
            self.ticker = self.ticker.upper()
