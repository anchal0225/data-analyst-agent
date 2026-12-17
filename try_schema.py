import json

import pandas as pd

from tools.schema import get_schema

df = pd.read_csv("tests/sales.csv")
print(json.dumps(get_schema(df), indent=2))