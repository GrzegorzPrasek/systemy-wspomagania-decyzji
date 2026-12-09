"""Warstwa modelowa: filtr ograniczen, funkcje wartosci, ocena addytywna (MAVT), wyjasnienie."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import KODY, KRYTERIA, NAZWY, OKNO_RYNKU_DNI, Preferencje


# ---------------------------------------------------------------- ograniczenia
def filtr_ograniczen(df: pd.DataFrame, p: Preferencje) -> pd.DataFrame:
    """Oznacza oferty niedopuszczalne i podaje powody. Nie usuwa wierszy."""
    df = df.copy()
    powody: list[list[str]] = []
    for _, r in df.iterrows():
        pw: list[str] = []
        if r["koszt"] > p.budzet:
            pw.append(f"koszt {r['koszt']:.0f} zł > budżet {p.budzet:.0f} zł")
        if r["dojazd"] > p.max_dojazd:
            pw.append(f"dojazd {r['dojazd']:.0f} min > limit {p.max_dojazd:.0f} min")
        if r["dostepny_od"] > p.termin_najmu:
            pw.append(f"dostępny dopiero od {r['dostepny_od']}")
        if p.wymagaj_umeblowanego and not r["umeblowany"]:
            pw.append("nieumeblowany")
        if p.wymagaj_jednoosobowego and not r["jednoosobowy"]:
            pw.append("pokój wieloosobowy")
        powody.append(pw)
    df["powody_odrzucenia"] = powody
    df["dopuszczalna"] = [len(x) == 0 for x in powody]
    # oferta formalnie miesci sie w budzecie, ale gorna granica szacunku go przekracza
    df["ryzyko_budzetu"] = df["dopuszczalna"] & (df["koszt_max"] > p.budzet)
    return df


# ---------------------------------------------------------------- funkcje wartosci
@dataclass(frozen=True)
class Zakres:
    najlepszy: float
    najgorszy: float


def zakresy_odniesienia(rynek: pd.DataFrame, p: Preferencje) -> dict[str, Zakres]:
    """Stale skale funkcji wartosci, wyznaczone z rynku i ograniczen uzytkownika.

    Skale NIE zaleza od biezacego zbioru ofert, wiec:
    * dodanie/usuniecie oferty nie zmienia ocen pozostalych (brak odwracania rang),
    * oceny biezacych ofert mozna porownac z ocenami ofert historycznych (percentyl rynku).
    """
    return {
        "koszt": Zakres(float(min(rynek["koszt"].quantile(0.05), p.budzet - 1)), p.budzet),
        "dojazd": Zakres(min(10.0, p.max_dojazd - 1), p.max_dojazd),
        "stan": Zakres(5, 1),
        "m2": Zakres(float(rynek["m2"].quantile(0.95)), float(rynek["m2"].quantile(0.05))),
        "umowa": Zakres(3, 0),
        "kaucja": Zakres(float(rynek["kaucja"].quantile(0.05)), float(rynek["kaucja"].quantile(0.95))),
        "wspollokatorzy": Zakres(0, float(max(rynek["wspollokatorzy"].quantile(0.95), 1))),
    }


def wartosc(x, z: Zakres):
    """Liniowa funkcja wartosci 0..1 (1 = najlepszy koniec skali), obcieta do [0, 1]."""
    u = (np.asarray(x, dtype=float) - z.najgorszy) / (z.najlepszy - z.najgorszy)
    return np.clip(u, 0.0, 1.0)


def ocen(df: pd.DataFrame, p: Preferencje, zakresy: dict[str, Zakres]) -> pd.DataFrame:
    """Ocena addytywna: wynik = sum_k w_k * v_k(x_k). Dodaje kolumny v_*, c_* (wklad), wynik."""
    df = df.copy()
    w = p.wagi_znormalizowane()
    wynik = np.zeros(len(df))
    for k in KODY:
        v = wartosc(df[k], zakresy[k])
        df[f"v_{k}"] = v
        df[f"c_{k}"] = w[k] * v
        wynik += w[k] * v
    df["wynik"] = wynik
    return df


def ranking(df_ocenione: pd.DataFrame) -> pd.DataFrame:
    """Ranking ofert dopuszczalnych (malejaco po wyniku)."""
    r = df_ocenione[df_ocenione["dopuszczalna"]].sort_values("wynik", ascending=False).copy()
    r["miejsce"] = np.arange(1, len(r) + 1)
    return r


def rynek_porownawczy(df: pd.DataFrame, p: Preferencje, okno_dni: int = OKNO_RYNKU_DNI) -> pd.DataFrame:
    """Oferty zebrane w ostatnich okno_dni dniach (takze wycofane) - tlo do oceny 'teraz czy czekac'."""
    return df[[(p.dzis - d).days <= okno_dni for d in df["data_zebrania"]]]


# ---------------------------------------------------------------- wyjasnienie
def wyjasnij(wiersz: pd.Series, srednia_rynku: dict[str, float] | None = None, n: int = 2) -> str:
    """Krotkie wyjasnienie: ktore kryteria najbardziej pomogly, a ktore zaszkodzily ofercie.

    Porownanie z przecietna oferta (srednia wkladow) - wskazuje mocne i slabe strony.
    """
    wklady = {k: float(wiersz[f"c_{k}"]) for k in KODY}
    srednia_rynku = srednia_rynku or {}
    roznice = {k: wklady[k] - srednia_rynku.get(k, 0.0) for k in KODY}
    plusy = [k for k, d in sorted(roznice.items(), key=lambda t: -t[1]) if d > 0.005][:n]
    minusy = [k for k, d in sorted(roznice.items(), key=lambda t: t[1]) if d < -0.005][:n]
    czesci = []
    if plusy:
        czesci.append("mocne strony: " + ", ".join(f"{NAZWY[k].lower()} ({roznice[k]:+.2f})" for k in plusy))
    if minusy:
        czesci.append("słabe strony: " + ", ".join(f"{NAZWY[k].lower()} ({roznice[k]:+.2f})" for k in minusy))
    return "; ".join(czesci) if czesci else "oferta przeciętna we wszystkich kryteriach"


def sredni_wklad(df_ocenione: pd.DataFrame) -> dict[str, float]:
    return {k: float(df_ocenione[f"c_{k}"].mean()) for k in KODY}


__all__ = [
    "KRYTERIA", "Zakres", "filtr_ograniczen", "zakresy_odniesienia", "wartosc", "ocen",
    "ranking", "rynek_porownawczy", "wyjasnij", "sredni_wklad",
]
