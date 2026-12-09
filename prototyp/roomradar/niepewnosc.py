"""Analiza niepewnosci (Monte Carlo) i wrazliwosci rankingu na wagi."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import KODY, Preferencje
from .model import Zakres, wartosc


def monte_carlo(
    ranking: pd.DataFrame,
    p: Preferencje,
    zakresy: dict[str, Zakres],
    oplaty_znane: np.ndarray,
    n: int = 2000,
    seed: int = 7,
) -> pd.DataFrame:
    """Losuje niepewne wartosci ofert i sprawdza, jak stabilny jest ranking.

    Zrodla niepewnosci:
    * nieznane oplaty   -> losowane z rozkladu empirycznego znanych oplat,
    * czas dojazdu      -> mnoznik z rozkladu trojkatnego (0.9; 1.0; 1.2), z 2+ przesiadkami do 1.35,
    * stan nieobejrzany -> stan ze zdjec +-1 pkt (P = 0.25 / 0.5 / 0.25).
    Zwraca dla kazdej oferty: P(1. miejsce), przedzial miejsc (5.-95. percentyl), P(przekroczenia budzetu).
    """
    rng = np.random.default_rng(seed)
    m = len(ranking)
    if m == 0:
        return pd.DataFrame()
    w = p.wagi_znormalizowane()
    r = ranking.reset_index(drop=True)

    szac = r["oplaty_szacowane"].to_numpy()
    oplaty = np.where(szac[None, :], rng.choice(oplaty_znane, size=(n, m)), r["oplaty_przyjete"].to_numpy()[None, :])
    koszt = r["czynsz"].to_numpy()[None, :] + oplaty

    gorna = np.where(r["przesiadki"].to_numpy() >= 2, 1.35, 1.2)
    mn = rng.triangular(0.9, 1.0, 1.2, size=(n, m))
    mn = np.where(gorna[None, :] > 1.2, rng.triangular(0.9, 1.0, 1.35, size=(n, m)), mn)
    dojazd = r["dojazd"].to_numpy()[None, :] * mn

    obejrz = r["obejrzana"].to_numpy().astype(bool)
    delta = rng.choice([-1, 0, 1], p=[0.25, 0.5, 0.25], size=(n, m))
    stan = np.clip(r["stan"].to_numpy()[None, :] + np.where(obejrz[None, :], 0, delta), 1, 5)

    wynik = np.zeros((n, m))
    wartosci = {"koszt": koszt, "dojazd": dojazd, "stan": stan}
    for k in KODY:
        x = wartosci.get(k, np.broadcast_to(r[k].to_numpy(dtype=float)[None, :], (n, m)))
        wynik += w[k] * wartosc(x, zakresy[k])

    miejsca = (-wynik).argsort(axis=1).argsort(axis=1) + 1
    return pd.DataFrame({
        "id": r["id"],
        "p_pierwsze": (miejsca == 1).mean(axis=0),
        "miejsce_p05": np.percentile(miejsca, 5, axis=0).astype(int),
        "miejsce_p95": np.percentile(miejsca, 95, axis=0).astype(int),
        "wynik_p05": np.percentile(wynik, 5, axis=0),
        "wynik_p95": np.percentile(wynik, 95, axis=0),
        "p_przekroczenia_budzetu": (koszt > p.budzet).mean(axis=0),
    })


def wrazliwosc_wag(
    df_dopuszczalne: pd.DataFrame,
    p: Preferencje,
    zakresy: dict[str, Zakres],
    krok: float = 0.01,
) -> pd.DataFrame:
    """Dla kazdego kryterium: o ile punktow proc. trzeba zmienic jego wage, aby zmienil sie lider.

    Zmieniana jest waga jednego kryterium, pozostale skalowane proporcjonalnie (suma = 1).
    """
    w0 = p.wagi_znormalizowane()
    v = {k: wartosc(df_dopuszczalne[k], zakresy[k]) for k in KODY}
    ids = df_dopuszczalne["id"].to_numpy()

    def lider(w: dict[str, float]) -> str:
        s = sum(w[k] * v[k] for k in KODY)
        return str(ids[int(np.argmax(s))])

    lider0 = lider(w0)
    wyniki = []
    for k in KODY:
        znalezione = {"w_gore": None, "w_dol": None}
        for kierunek, znak in (("w_gore", 1), ("w_dol", -1)):
            d = krok
            while True:
                nowa = w0[k] + znak * d
                if nowa < 0 or nowa > 1:
                    break
                reszta = 1 - w0[k]
                w = {j: (nowa if j == k else (w0[j] / reszta * (1 - nowa) if reszta > 0 else 0)) for j in KODY}
                l = lider(w)
                if l != lider0:
                    znalezione[kierunek] = (round(d * 100), l)
                    break
                d += krok
        wyniki.append({
            "kryterium": k,
            "waga_pp": round(w0[k] * 100),
            "zmiana_w_gore_pp": znalezione["w_gore"][0] if znalezione["w_gore"] else None,
            "nowy_lider_w_gore": znalezione["w_gore"][1] if znalezione["w_gore"] else None,
            "zmiana_w_dol_pp": znalezione["w_dol"][0] if znalezione["w_dol"] else None,
            "nowy_lider_w_dol": znalezione["w_dol"][1] if znalezione["w_dol"] else None,
        })
    return pd.DataFrame(wyniki)
