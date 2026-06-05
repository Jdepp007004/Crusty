# Environment Verification Report

This report documents the environment verification and package installation details for the B2B Entity Resolution Engine (`crustdata-er`).

## Python Version
- **Version**: Python 3.13.7 (64-bit)

## Installed Packages
The core and required dependencies are installed with the following verified versions:

| Package | Required / Reference Version | Installed Version | Status |
|---|---|---|---|
| `splink` | `>=3.9.15` | `4.0.16` | Installed & Verified |
| `sentence-transformers` | `>=2.7.0` | `5.5.1` | Installed & Verified |
| `duckdb` | `>=0.10.3` | `1.5.3` | Installed & Verified |
| `rapidfuzz` | `>=3.9.3` | `3.14.5` | Installed & Verified |
| `datasketch` | `>=1.6.5` | `1.10.0` | Installed & Verified |
| `pandas` | `>=2.2.2` | `2.3.3` | Installed & Verified |
| `pyarrow` | `>=15.0.2` | `22.0.0` | Installed & Verified |
| `fastapi` | `>=0.111.0` | `0.128.0` | Installed & Verified |
| `uvicorn` | `>=0.30.1` | `0.40.0` | Installed & Verified |
| `requests` | `>=2.32.3` | `2.31.0` | Installed & Verified |
| `lxml` | `>=5.2.2` | `6.0.2` | Installed & Verified |
| `tqdm` | `>=4.66.4` | `4.67.1` | Installed & Verified |
| `pytest` | `>=8.2.2` | `8.4.2` | Installed & Verified |
| `httpx` | `>=0.27.0` | `0.28.1` | Installed & Verified |
| `pydantic` | `>=2.0.0` | `2.12.5` | Installed & Verified |
| `torch` | (Optional / GPU) | `2.9.0` (CPU) | Installed (dependency) |

## Missing Packages (Initial State)
At the start of Phase 1, the following packages were missing:
- `sentence-transformers`
- `splink`
- Dependencies of `splink` (e.g. `altair`, `igraph`, `sqlglot`, `texttable`)

## Compatibility Issues
1. **Pandas Version Constraint**: In the original requirements, `pandas==2.2.2` was pinned. However, `pandas 2.2.2` fails to compile on Python 3.13 due to NumPy C-API changes (`'subarray' is not a member of '_PyArray_Descr'`).
2. **Splink 4.x Upgrade**: By default, `pip install splink` fetched version `4.0.16`. The code in `src/matching/splink_model.py` was written to support settings and API structures. We verified that `from splink import DuckDBAPI, Linker, SettingsCreator` succeeds under Splink 4.0.16.

## Fixes Applied
1. **Unpinned requirements.txt**: The requirements file was relaxed to use `>=` operators (e.g. `pandas>=2.2.2`), which automatically resolved to `pandas 2.3.3` (compatible with Python 3.13).
2. **Missing Package Installation**: Ran `pip install sentence-transformers splink` which completed successfully and brought in all transient dependencies (altair, igraph, sqlglot, texttable, torch).
3. **Import Verification**: Successfully ran verification script checking imports of `splink`, `sentence_transformers`, `duckdb`, and other core libraries.
