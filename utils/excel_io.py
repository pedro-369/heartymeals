"""Excel import and export helpers."""

from pathlib import Path

import pandas as pd

from utils.config import EXPORTS_DIR, IMPORTS_DIR


def list_import_files() -> list[Path]:
    """Return Excel files available in data/imports."""
    return sorted(IMPORTS_DIR.glob("*.xlsx")) + sorted(IMPORTS_DIR.glob("*.xls"))


def read_excel(path: Path | str, sheet_name: str | int = 0) -> pd.DataFrame:
    """Read an Excel file into a DataFrame."""
    return pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")


def export_dataframe(df: pd.DataFrame, filename: str) -> Path:
    """Write a DataFrame to data/exports and return the output path."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = EXPORTS_DIR / filename
    df.to_excel(out, index=False, engine="openpyxl")
    return out


def export_workbook(sheets: dict[str, pd.DataFrame], filename: str) -> Path:
    """Write multiple DataFrames to sheet tabs in one Excel file."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = EXPORTS_DIR / filename
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
    return out