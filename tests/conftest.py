import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyst import synthetic  # noqa: E402
from analyst.clean import clean_pos_export  # noqa: E402


@pytest.fixture(scope="session")
def raw_pos() -> pd.DataFrame:
    """The synthetic POS export, generated in memory (about 2 seconds)."""
    return synthetic.generate(seed=42).astype(str)


@pytest.fixture(scope="session")
def clean_sales(raw_pos) -> pd.DataFrame:
    df, _ = clean_pos_export(raw_pos)
    return df
