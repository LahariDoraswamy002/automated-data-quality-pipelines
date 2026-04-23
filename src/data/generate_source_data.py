"""Generate healthcare style source CSVs for the demo pipeline.

Writes four files to ``data/raw/``:

  members.csv     one row per member (enrollment, demographics)
  claims.csv      one row per claim line
  providers.csv   provider dimension
  encounters.csv  one row per encounter

A small, tunable fraction of rows are intentionally "dirty" so that the
Great Expectations gates and dbt tests catch real problems end to end.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_MEMBERS = 5_000
N_PROVIDERS = 250
N_CLAIMS = 60_000
N_ENCOUNTERS = 25_000
DIRTY_RATE = 0.015  # intentional defect rate

OUT = Path("data/raw")

REGIONS = ["Northeast", "Midwest", "South", "West"]
LOB = ["Commercial", "Medicare", "Medicaid", "Dual_Eligible"]
SPECIALTIES = ["Primary Care", "Cardiology", "Endocrinology", "Oncology",
               "Behavioral Health", "Orthopedics", "Pulmonology"]
ENC_TYPES = ["ED", "Inpatient", "Outpatient", "PCP", "Specialist"]


def _rng() -> np.random.Generator:
    return np.random.default_rng(SEED)


def _inject_dirty(df: pd.DataFrame, r: np.random.Generator, columns: list[str]) -> pd.DataFrame:
    """Corrupt a small random fraction of rows in the given columns."""
    n_dirty = int(len(df) * DIRTY_RATE)
    if n_dirty == 0:
        return df
    idx = r.choice(len(df), size=n_dirty, replace=False)
    for col in columns:
        if col not in df.columns:
            continue
        # Introduce nulls for roughly half, invalid values for the rest
        half = n_dirty // 2
        df.loc[df.index[idx[:half]], col] = None
        if df[col].dtype.kind in "iuf":
            df.loc[df.index[idx[half:]], col] = -999
        else:
            df.loc[df.index[idx[half:]], col] = "UNKNOWN_VALUE"
    return df


def _members(r: np.random.Generator) -> pd.DataFrame:
    ids = [f"M{str(i).zfill(7)}" for i in range(1, N_MEMBERS + 1)]
    df = pd.DataFrame({
        "member_id": ids,
        "age": np.clip(r.normal(48, 22, N_MEMBERS), 0, 105).astype(int),
        "sex": r.choice(["F", "M"], size=N_MEMBERS, p=[0.52, 0.48]),
        "region": r.choice(REGIONS, size=N_MEMBERS, p=[0.22, 0.21, 0.38, 0.19]),
        "line_of_business": r.choice(LOB, size=N_MEMBERS, p=[0.48, 0.28, 0.17, 0.07]),
        "enrollment_start": pd.to_datetime(
            r.choice(pd.date_range("2023-01-01", "2025-09-01", freq="MS"), size=N_MEMBERS)
        ),
        "enrollment_end": pd.to_datetime(
            r.choice(pd.date_range("2025-09-01", "2026-03-01", freq="MS"), size=N_MEMBERS)
        ),
        "email": [f"m{i}@example.com" for i in range(N_MEMBERS)],
    })
    # A few cases of enrollment_end before enrollment_start so dbt can catch
    swap_idx = r.choice(N_MEMBERS, size=int(N_MEMBERS * 0.01), replace=False)
    df.loc[swap_idx, ["enrollment_start", "enrollment_end"]] = df.loc[swap_idx, ["enrollment_end", "enrollment_start"]].values
    # Seed a few duplicate member_ids (uniqueness failure)
    dup_idx = r.choice(N_MEMBERS - 1, size=max(1, int(N_MEMBERS * 0.002)), replace=False)
    df.loc[dup_idx + 1, "member_id"] = df.loc[dup_idx, "member_id"].values

    df = _inject_dirty(df, r, ["age", "region", "email"])
    return df


def _providers(r: np.random.Generator) -> pd.DataFrame:
    ids = [f"P{str(i).zfill(5)}" for i in range(1, N_PROVIDERS + 1)]
    df = pd.DataFrame({
        "provider_id": ids,
        "provider_name": [f"Provider {i}" for i in range(1, N_PROVIDERS + 1)],
        "specialty": r.choice(SPECIALTIES, size=N_PROVIDERS),
        "region": r.choice(REGIONS, size=N_PROVIDERS),
        "quality_tier": r.choice(["Top 10", "Top 25", "Above Median", "Below Median"],
                                 size=N_PROVIDERS, p=[0.10, 0.20, 0.40, 0.30]),
    })
    df = _inject_dirty(df, r, ["specialty"])
    return df


def _claims(members: pd.DataFrame, providers: pd.DataFrame, r: np.random.Generator) -> pd.DataFrame:
    member_pool = members["member_id"].dropna().unique().tolist()
    provider_pool = providers["provider_id"].tolist()
    service_dates = pd.date_range("2023-01-01", "2025-12-31", freq="D")

    df = pd.DataFrame({
        "claim_id": [f"C{str(i).zfill(9)}" for i in range(1, N_CLAIMS + 1)],
        "member_id": r.choice(member_pool, size=N_CLAIMS),
        "provider_id": r.choice(provider_pool, size=N_CLAIMS),
        "service_date": r.choice(service_dates, size=N_CLAIMS),
        "paid_amount": np.clip(r.gamma(2.0, 120, size=N_CLAIMS), 1, None).round(2),
        "billed_amount": np.clip(r.gamma(2.0, 220, size=N_CLAIMS), 1, None).round(2),
        "claim_type": r.choice(["Medical", "Pharmacy"], size=N_CLAIMS, p=[0.78, 0.22]),
        "diagnosis_code": r.choice(["E11.9", "I10", "J45.909", "F33.1", "E78.5", "N18.3", "J44.9"],
                                   size=N_CLAIMS),
    })
    df = _inject_dirty(df, r, ["paid_amount", "billed_amount", "diagnosis_code"])
    return df


def _encounters(members: pd.DataFrame, providers: pd.DataFrame, r: np.random.Generator) -> pd.DataFrame:
    member_pool = members["member_id"].dropna().unique().tolist()
    provider_pool = providers["provider_id"].tolist()
    service_dates = pd.date_range("2023-01-01", "2025-12-31", freq="D")

    enc_type = r.choice(ENC_TYPES, size=N_ENCOUNTERS, p=[0.08, 0.04, 0.30, 0.38, 0.20])
    los = np.where(enc_type == "Inpatient",
                   np.clip(r.gamma(2.0, 2.0, size=N_ENCOUNTERS), 1, 30).astype(int),
                   0)
    df = pd.DataFrame({
        "encounter_id": [f"E{str(i).zfill(9)}" for i in range(1, N_ENCOUNTERS + 1)],
        "member_id": r.choice(member_pool, size=N_ENCOUNTERS),
        "provider_id": r.choice(provider_pool, size=N_ENCOUNTERS),
        "encounter_type": enc_type,
        "service_date": r.choice(service_dates, size=N_ENCOUNTERS),
        "los_days": los,
        "paid_amount": np.clip(r.gamma(2.0, 400, size=N_ENCOUNTERS), 5, None).round(2),
    })
    df = _inject_dirty(df, r, ["encounter_type", "los_days"])
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/raw")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    r = _rng()
    print("Generating source tables with ~1.5% intentional defects")

    members = _members(r); members.to_csv(out / "members.csv", index=False)
    print(f"  members.csv     rows={len(members):,}")
    providers = _providers(r); providers.to_csv(out / "providers.csv", index=False)
    print(f"  providers.csv   rows={len(providers):,}")
    claims = _claims(members, providers, r); claims.to_csv(out / "claims.csv", index=False)
    print(f"  claims.csv      rows={len(claims):,}")
    encounters = _encounters(members, providers, r); encounters.to_csv(out / "encounters.csv", index=False)
    print(f"  encounters.csv  rows={len(encounters):,}")

    print("Done.")


if __name__ == "__main__":
    main()
