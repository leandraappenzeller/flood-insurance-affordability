"""Compare every changed result table against commit f220fc3 (before the CER floor).

Read-only: old tables come from `git show`, new ones from the working tree.
Run from the repository root:  python compare_old_new.py <repo_root> [old_ref]

For each CSV it reports, per column, how many keyed rows changed, and it
flags any change in a row whose outcome is not CER (CDI/DII/CTU rows must
not move). Text columns are compared too.
"""
import io
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = sys.argv[1]
OLD = sys.argv[2] if len(sys.argv) > 2 else "f220fc3"
KEY_CANDIDATES = ["threshold_variable", "threshold_variable_column", "variant", "outcome",
                  "reported_outcome", "specification", "spec", "kind", "rank", "gamma_j",
                  "result", "result_id", "hypothesis", "design", "part", "state_left_out",
                  "sample_id", "statistic", "window", "pair", "year", "measure", "term",
                  "county5", "draw", "half"]


def git(*args):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT,
                          capture_output=True, check=True).stdout


def read_csv_bytes(b):
    text = b.decode("utf-8").replace("\r\n", "\n")
    lines = [ln for ln in text.split("\n") if not ln.startswith("#")]
    return pd.read_csv(io.StringIO("\n".join(lines)), float_precision="round_trip",
                       low_memory=False)


def keys_for(df):
    keys = [c for c in KEY_CANDIDATES if c in df.columns]
    while keys and df.duplicated(keys).any():
        extra = [c for c in df.columns if c not in keys and df[c].dtype == object]
        if not extra:
            return None
        keys.append(extra[0])
    return keys or None


def equal(a, b):
    if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
        a = a.astype(float).to_numpy(); b = b.astype(float).to_numpy()
        both_nan = np.isnan(a) & np.isnan(b)
        return both_nan | np.isclose(a, b, rtol=1e-12, atol=0)
    return (a.astype(str).fillna("") == b.astype(str).fillna("")).to_numpy()


def main():
    changed = git("diff", "--name-only", OLD, "--", "output/tables", "pairs").decode().split()
    changed = [p for p in changed if p.endswith(".csv")]
    problems = []
    for path in sorted(changed):
        try:
            old = read_csv_bytes(git("show", f"{OLD}:{path}"))
        except subprocess.CalledProcessError:
            print(f"\n## {path}: NEW FILE"); continue
        new = read_csv_bytes(open(f"{ROOT}/{path}", "rb").read())
        print(f"\n## {path}  rows {len(old)} -> {len(new)}")
        added = sorted(set(new.columns) - set(old.columns))
        dropped = sorted(set(old.columns) - set(new.columns))
        if added or dropped:
            print(f"   columns added {added} dropped {dropped}")
        keys = keys_for(old)
        if keys is None or new.duplicated(keys).any():
            if len(old) != len(new):
                print("   no unique key and different length: compared by count only")
                continue
            o, n = old.reset_index(drop=True), new.reset_index(drop=True)
            keys = []
        else:
            o, n = old.set_index(keys), new.set_index(keys)
            only_new = n.index.difference(o.index); only_old = o.index.difference(n.index)
            if len(only_new):
                print(f"   rows only in NEW: {list(only_new)[:8]}")
            if len(only_old):
                print(f"   rows only in OLD: {list(only_old)[:8]}")
                problems.append(f"{path}: rows dropped")
            common = o.index.intersection(n.index)
            o, n = o.loc[common], n.loc[common]
        out_col = None
        for c in ("outcome", "reported_outcome"):
            if c in keys:
                out_col = c
        for col in [c for c in o.columns if c in n.columns]:
            eq = equal(o[col], n[col])
            k = int((~eq).sum())
            if not k:
                continue
            where = ""
            if out_col is not None:
                outs = pd.Index(o.index.get_level_values(out_col))[~eq]
                bad = sorted({x for x in outs if not str(x).startswith("CER")})
                where = f" outcomes={sorted(set(map(str, outs)))}"
                if bad:
                    problems.append(f"{path}:{col} changed for non-CER rows {bad}")
            print(f"   {col}: {k} row(s) changed{where}")
    print("\n==== NON-CER CHANGES (must be explained) ====")
    print("\n".join(problems) if problems else "none")


if __name__ == "__main__":
    main()
