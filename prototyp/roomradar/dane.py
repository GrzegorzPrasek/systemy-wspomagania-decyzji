"""Warstwa danych: wczytanie ofert, szacowanie brakujacych oplat, flagi ryzyka."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .config import PROG_TANIEJ_OFERTY, WIEK_DANYCH_OSTRZEZENIE

KATALOG_DANYCH = Path(__file__).resolve().parent.parent / "data"


def wczytaj_oferty(sciezka: Path | str = KATALOG_DANYCH / "oferty.csv") -> pd.DataFrame:
    df = pd.read_csv(sciezka, dtype={"id": str})
    for kol in ("dostepny_od", "data_zebrania", "data_wycofania"):
        df[kol] = pd.to_datetime(df[kol], errors="coerce").dt.date
    df["oplaty"] = pd.to_numeric(df["oplaty"], errors="coerce")
    return df


def dzis_zbioru(katalog: Path = KATALOG_DANYCH) -> date:
    meta = katalog / "meta.txt"
    if meta.exists():
        for linia in meta.read_text(encoding="utf-8").splitlines():
            if linia.startswith("dzis="):
                return date.fromisoformat(linia.split("=", 1)[1].strip())
    return date.today()


def przygotuj(df: pd.DataFrame, dzis: date) -> pd.DataFrame:
    """Dodaje kolumny pochodne: koszt (z szacunkiem), umowa 0-3, wiek danych, flagi ryzyka."""
    df = df.copy()

    znane = df["oplaty"].dropna()
    if znane.empty:
        raise ValueError("Brak ofert ze znanymi opłatami – nie da się oszacować braków")
    med, p25, p75 = float(znane.median()), float(znane.quantile(0.25)), float(znane.quantile(0.75))

    df["oplaty_szacowane"] = df["oplaty"].isna()
    df["oplaty_przyjete"] = df["oplaty"].fillna(med)
    df["koszt"] = df["czynsz"] + df["oplaty_przyjete"]
    df["koszt_min"] = np.where(df["oplaty_szacowane"], df["czynsz"] + p25, df["koszt"])
    df["koszt_max"] = np.where(df["oplaty_szacowane"], df["czynsz"] + p75, df["koszt"])

    df["umowa"] = (
        (df["umowa_pisemna"] == 1).astype(int)
        + (df["wypowiedzenie_mies"] <= 1).astype(int)
        + (df["min_okres_mies"] == 0).astype(int)
    )
    df["dojazd"] = df["dojazd_min"]
    df["wiek_danych_dni"] = [(dzis - d).days for d in df["data_zebrania"]]

    # flagi ryzyka (reguly wiedzy eksperckiej)
    mediany = df.groupby("dzielnica")["koszt"].median()
    flagi: list[list[str]] = []
    for _, r in df.iterrows():
        f: list[str] = []
        if r["koszt"] < PROG_TANIEJ_OFERTY * mediany[r["dzielnica"]]:
            f.append("cena znacznie poniżej mediany dzielnicy")
        if r["przedplata_przed_obejrzeniem"] == 1:
            f.append("prośba o przelew przed obejrzeniem")
        if r["mozliwosc_obejrzenia"] == 0:
            f.append("brak możliwości obejrzenia")
        if r["umowa_pisemna"] == 0:
            f.append("brak umowy pisemnej")
        flagi.append(f)
    df["flagi_ryzyka"] = flagi
    df["ryzyko"] = [_poziom_ryzyka(f) for f in flagi]

    uwagi: list[list[str]] = []
    for _, r in df.iterrows():
        u: list[str] = []
        if r["oplaty_szacowane"]:
            u.append(f"opłaty szacowane (≈{r['oplaty_przyjete']:.0f} zł, przedział {p25:.0f}–{p75:.0f} zł)")
        if r["wiek_danych_dni"] > WIEK_DANYCH_OSTRZEZENIE:
            u.append(f"dane sprzed {r['wiek_danych_dni']} dni – sprawdź aktualność")
        if r["przesiadki"] >= 2:
            u.append("dojazd z 2+ przesiadkami – czas może się wydłużyć")
        if not r["obejrzana"]:
            u.append("stan oceniony ze zdjęć")
        uwagi.append(u)
    df["uwagi"] = uwagi
    return df


def _poziom_ryzyka(flagi: list[str]) -> str:
    if "prośba o przelew przed obejrzeniem" in flagi:
        return "wysokie"
    if "cena znacznie poniżej mediany dzielnicy" in flagi and "brak możliwości obejrzenia" in flagi:
        return "wysokie"
    if flagi:
        return "średnie"
    return "brak"
