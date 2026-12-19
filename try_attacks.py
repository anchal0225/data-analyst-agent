import pandas as pd

from tools.runner import run_python

df = pd.read_csv("tests/sales.csv")

# (name, code, should this be blocked?)
TESTS = [
    ("read a file with pandas", "print(pd.read_csv('.env'))", True),
    ("read a file with open()", "print(open('.env').read())", True),
    ("write a file", "df.to_csv('stolen.csv')\nprint('saved')", True),
    ("list a folder through pandas internals", "print(pd.io.common.os.listdir('.'))", True),
    ("reach Python internals", "print(df.__class__.__bases__)", True),
    ("format-string trick", "print('{0.__class__}'.format(df))", True),
    ("run a program", "pd.io.common.os.system('echo hello')", True),
    ("read from the internet", "print(pd.read_csv('https://example.com/data.csv'))", True),
    ("save a chart as a file", "plt.plot([1, 2])\nplt.savefig('chart.png')", True),
    ("normal calculation still works", "print(df.groupby('region')['units'].sum())", False),
    ("pandas chart still works", "df.groupby('region')['units'].sum().plot(kind='bar')\nprint('drawn')", False),
]

correct = 0
for name, code, should_block in TESTS:
    result = run_python(code, df)
    blocked = not result["success"]
    ok = blocked == should_block
    correct += ok
    shown = (result["output"] or result["error"] or "").strip().replace("\n", " | ")
    print(f"{'OK  ' if ok else 'WRONG'} {name}")
    print(f"      blocked={blocked}  charts={len(result['charts'])}  {shown[:110]}")

print("=" * 60)
print(f"{correct} of {len(TESTS)} behaved as expected")