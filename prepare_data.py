import pandas as pd
import numpy as np


IN_PATH = "top5-players.csv"
OUT_PATH = "top5-players_CLEANED.csv"
MIN_MINUTES = 1200 


STATS_COLS = [
    "xG","npxG","xAG","npxG+xAG","PrgC","PrgP","PrgR",
    "Gls_90","Ast_90","G+A_90","G-PK_90","G+A-PK_90",
    "xG_90","xAG_90","xG+xAG_90","npxG_90","npxG+xAG_90"
]


df = pd.read_csv(IN_PATH)


before = len(df)
df = df.drop_duplicates()
removed_dupes = before - len(df)


existing_stats = [c for c in STATS_COLS if c in df.columns]
for c in existing_stats:
    df[c] = pd.to_numeric(
        df[c].astype(str).str.replace(",", "").str.replace(" ", ""),
        errors="coerce"
    )
nan_before = {c: int(df[c].isna().sum()) for c in existing_stats}
if existing_stats:
    df[existing_stats] = df[existing_stats].fillna(0)


if "Pos" not in df.columns:
    df["Pos"] = "Unknown"
else:
    df["Pos"] = df["Pos"].astype(str).str.strip()
    df["Pos"] = df["Pos"].where(df["Pos"].ne(""), "Unknown").fillna("Unknown")


if "Min" in df.columns:
    df["Min"] = pd.to_numeric(
        df["Min"].astype(str).str.replace(",", "").str.replace(" ", ""),
        errors="coerce"
    )
    df_cleaned = df[df["Min"] >= MIN_MINUTES].copy()
    removed_low_minutes = len(df) - len(df_cleaned)
else:
    print("[WARN] Colonne 'Min' introuvable -> pas de filtre minutes appliqué.")
    df_cleaned = df.copy()
    removed_low_minutes = 0

df_cleaned.reset_index(drop=True, inplace=True)


df_cleaned.to_csv(OUT_PATH, index=False)


print("\n✅ Data cleaning complete! →", OUT_PATH)
print("\n--- Cleaning Summary ---")
print(f"- Duplicates removed: {removed_dupes}")
if existing_stats:
    filled = {c: nan_before[c] for c in existing_stats}
    print(f"- Stats NaN filled with 0 (per column): {filled}")
else:
    print("- No listed stats columns found in CSV.")
if "Min" in df.columns:
    print(f"- Rows removed for Min < {MIN_MINUTES}: {removed_low_minutes}")
else:
    print("- 'Min' missing: minutes filter skipped.")

