import json

import pandas as pd


def get_schema(df: pd.DataFrame, sample_rows: int = 5) -> dict:
    """Return a small, JSON-safe summary of a DataFrame."""
    columns = []
    for col in df.columns:
        columns.append(
            {
                "name": str(col),
                "dtype": str(df[col].dtype),
                "null_count": int(df[col].isna().sum()),
                "unique_count": int(df[col].nunique()),
            }
        )

    numeric_df = df.select_dtypes(include="number")
    if numeric_df.empty:
        numeric_stats = {}
    else:
        numeric_stats = json.loads(numeric_df.describe().to_json())

    sample = json.loads(df.head(sample_rows).to_json(orient="records", date_format="iso"))

    return {
        "rows": int(df.shape[0]),
        "columns_count": int(df.shape[1]),
        "columns": columns,
        "sample_rows": sample,
        "numeric_stats": numeric_stats,
    }