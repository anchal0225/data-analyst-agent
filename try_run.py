import pandas as pd

from tools.runner import run_python

df = pd.read_csv("tests/sales.csv")

tests = {
    "describe": "print(df.describe())",
    "average price": "print(df['price'].mean())",
    "units by region": "print(df.groupby('region')['units'].sum())",
    "wrong column": "print(df['salary'].mean())",
    "blocked import": "import os\nprint(os.listdir('.'))",
    "blocked open": "print(open('.env').read())",
    "original stays safe": "df.drop(columns=['price'], inplace=True)\nprint(df.shape)",
}

for name, code in tests.items():
    print("=" * 60)
    print("TEST:", name)
    print("CODE:", repr(code))
    print("RESULT:", run_python(code, df))

print("=" * 60)
print("Original df shape is still:", df.shape)