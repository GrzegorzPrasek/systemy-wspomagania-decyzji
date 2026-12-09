"""RoomRadar - prototyp systemu wspomagania decyzji przy wyborze pokoju na wynajem."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import OKNO_RYNKU_DNI, Preferencje
from .dane import przygotuj, wczytaj_oferty, dzis_zbioru
from .model import filtr_ograniczen, ocen, ranking, rynek_porownawczy, sredni_wklad, zakresy_odniesienia, Zakres
from .niepewnosc import monte_carlo, wrazliwosc_wag
from .rekomendacja import Rekomendacja, rekomenduj


@dataclass
class Wynik:
    oferty: pd.DataFrame            # wszystkie oferty z ocena i statusem dopuszczalnosci
    ranking: pd.DataFrame           # biezace oferty dopuszczalne, posortowane
    rynek: pd.DataFrame             # oferty porownawcze (okno rynku), dopuszczalne dla uzytkownika
    zakresy: dict[str, Zakres]
    mc: pd.DataFrame
    wrazliwosc: pd.DataFrame
    rekomendacja: Rekomendacja
    sredni_wklad: dict[str, float]


def analizuj(df_przygotowane: pd.DataFrame, p: Preferencje, n_mc: int = 2000, seed: int = 7,
             okno_dni: int = OKNO_RYNKU_DNI) -> Wynik:
    """Pelny proces decyzyjny: filtr -> ocena -> niepewnosc -> tlo rynku -> rekomendacja."""
    df = filtr_ograniczen(df_przygotowane, p)
    rynek_all = rynek_porownawczy(df, p, okno_dni)
    zakresy = zakresy_odniesienia(rynek_all, p)
    df = ocen(df, p, zakresy)

    biezace = df[df["status"] == "aktualna"]
    rank = ranking(biezace)
    # tlo rynku: oferty HISTORYCZNE z okna czasowego, dopuszczalne dla uzytkownika i wiarygodne.
    # Biezace oferty nie wchodza do tla - inaczej najlepsza biezaca oferta zawsze wypadalaby wysoko.
    rynek = df[df.index.isin(rynek_all.index) & df["dopuszczalna"] & (df["ryzyko"] != "wysokie")
               & (df["status"] != "aktualna")]

    # niepewnosc i wrazliwosc liczone dla ofert wiarygodnych (bez wysokiego ryzyka oszustwa)
    wiarygodne = rank[rank["ryzyko"] != "wysokie"]
    oplaty_znane = df_przygotowane["oplaty"].dropna().to_numpy()
    mc = monte_carlo(wiarygodne, p, zakresy, oplaty_znane, n=n_mc, seed=seed)
    wr = wrazliwosc_wag(wiarygodne, p, zakresy) if len(wiarygodne) > 1 else pd.DataFrame()
    rek = rekomenduj(rank, rynek["wynik"].to_numpy(), p, mc, okno_dni)
    return Wynik(df, rank, rynek, zakresy, mc, wr, rek, sredni_wklad(rynek) if len(rynek) else {})


__all__ = ["Preferencje", "Wynik", "analizuj", "przygotuj", "wczytaj_oferty", "dzis_zbioru"]
