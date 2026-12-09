"""Ocena oferty na tle rynku i rekomendacja 'rezerwuj teraz / obejrzyj szybko / mozesz czekac'.

Regula decyzyjna (wariant problemu optymalnego stopu):
  F(s)  - odsetek ofert historycznych (dopuszczalnych, wiarygodnych) gorszych od oferty o wyniku s
          (z poprawka na mala probe: (k + 1/2) / (N + 1)),
  lam   - liczba takich ofert pojawiajacych sie na dzien (z okna historii),
  n     - oczekiwana liczba nowych ofert do terminu przeprowadzki = lam * dni,
  q     - szansa, ze lepsza oferta zostanie skutecznie zarezerwowana (konkurencja innych chetnych),
  P(lepsza) = 1 - (1 - q * (1 - F(s)))^n
Jesli P(lepsza) jest male, czekanie sie nie oplaca -> rezerwuj teraz.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import OKNO_RYNKU_DNI, PROG_CZEKAJ, PROG_REZERWUJ, SKUTECZNOSC_REZERWACJI, Preferencje


def percentyl_rynku(wynik: float, wyniki_rynku: np.ndarray) -> float:
    """Odsetek ofert historycznych ocenionych nizej niz dana oferta (0..1)."""
    if len(wyniki_rynku) == 0:
        return float("nan")
    return float((np.asarray(wyniki_rynku) < wynik).mean())


def percentyl_wygladzony(wynik: float, wyniki_rynku: np.ndarray) -> float:
    """F(s) z poprawka na mala probe: (k + 1/2) / (N + 1).

    Bez poprawki oferta lepsza od wszystkich ~20 ofert z historii dostalaby P(lepsza) = 0,
    choc przy tak malej probie lepsza oferta jest wciaz mozliwa.
    """
    n = len(wyniki_rynku)
    if n == 0:
        return float("nan")
    k = float((np.asarray(wyniki_rynku) < wynik).sum())
    return (k + 0.5) / (n + 1)


def p_lepszej_oferty(percentyl: float, n_ofert: float, q: float = SKUTECZNOSC_REZERWACJI) -> float:
    """Prawdopodobienstwo, ze przed terminem pojawi sie i uda sie zdobyc lepsza oferte."""
    if np.isnan(percentyl):
        return float("nan")
    return float(1 - (1 - q * (1 - percentyl)) ** max(n_ofert, 0.0))


@dataclass
class Rekomendacja:
    decyzja: str            # REZERWUJ TERAZ / OBEJRZYJ SZYBKO / MOŻESZ POCZEKAĆ / NAJPIERW ZWERYFIKUJ / BRAK OFERT
    oferta_id: str | None
    percentyl: float        # F(s)
    oczekiwane_oferty: float  # n
    p_lepszej: float        # P(lepsza)
    uzasadnienie: list[str] = field(default_factory=list)


def rekomenduj(
    ranking: pd.DataFrame,
    wyniki_rynku: np.ndarray,
    p: Preferencje,
    mc: pd.DataFrame | None = None,
    okno_dni: int = OKNO_RYNKU_DNI,
) -> Rekomendacja:
    lam = len(wyniki_rynku) / okno_dni
    n = lam * max(p.dni_do_przeprowadzki, 0)
    if ranking.empty:
        return Rekomendacja("BRAK OFERT", None, float("nan"), n, float("nan"),
                            ["Żadna oferta nie spełnia ograniczeń – rozważ zwiększenie budżetu lub limitu dojazdu."])

    ryzykowne = ranking[ranking["ryzyko"] == "wysokie"]
    bezpieczne = ranking[ranking["ryzyko"] != "wysokie"]
    ostrzezenia: list[str] = []
    wyzej = ryzykowne[ryzykowne["wynik"] > (bezpieczne["wynik"].max() if len(bezpieczne) else -1)]
    for _, r in wyzej.iterrows():
        ostrzezenia.append(
            f"Ostrzeżenie: oferta {r['id']} ({r['dzielnica']}) ma wyższy wynik, ale ma flagi typowe dla oszustwa "
            f"({', '.join(r['flagi_ryzyka'])}), więc nie jest rekomendowana. "
            "Nie wpłacaj pieniędzy przed obejrzeniem pokoju i podpisaniem umowy.")
    if bezpieczne.empty:
        return Rekomendacja("NAJPIERW ZWERYFIKUJ", str(ranking.iloc[0]["id"]), float("nan"), n, float("nan"),
                            ostrzezenia + ["Wszystkie oferty spełniające ograniczenia mają flagi wysokiego ryzyka."])

    lider = bezpieczne.iloc[0]
    pct = percentyl_rynku(float(lider["wynik"]), wyniki_rynku)
    p_lep = p_lepszej_oferty(percentyl_wygladzony(float(lider["wynik"]), wyniki_rynku), n)
    uz = [
        f"Najlepsza wiarygodna oferta {lider['id']} ({lider['dzielnica']}) ma wynik {lider['wynik']:.2f} i jest "
        f"lepsza od {pct:.0%} porównywalnych ofert z ostatnich {okno_dni} dni.",
        f"Do przeprowadzki zostało {p.dni_do_przeprowadzki} dni; w tym czasie pojawi się ok. {n:.0f} ofert "
        f"spełniających Twoje warunki. Szansa, że trafi się i uda się zdobyć lepszą: {p_lep:.0%}.",
    ] + ostrzezenia
    if mc is not None and not mc.empty and (mc["id"] == lider["id"]).any():
        wiersz = mc[mc["id"] == lider["id"]].iloc[0]
        uz.append(f"Przy niepewnych danych oferta jest najlepsza spośród wiarygodnych w {wiersz['p_pierwsze']:.0%} "
                  f"symulacji (miejsca {wiersz['miejsce_p05']}–{wiersz['miejsce_p95']}).")

    if np.isnan(p_lep):
        decyzja = "OBEJRZYJ SZYBKO"
        uz.append("Brak danych historycznych do porównania – oceń ofertę samodzielnie.")
    elif p_lep < PROG_REZERWUJ:
        decyzja = "REZERWUJ TERAZ"
        uz.append("Czekanie raczej nie przyniesie lepszej oferty.")
    elif p_lep < PROG_CZEKAJ:
        decyzja = "OBEJRZYJ SZYBKO"
        uz.append("Lepsza oferta może się trafić, ale nie jest to pewne – obejrzyj tę i szukaj równolegle.")
    else:
        decyzja = "MOŻESZ POCZEKAĆ"
        uz.append("Do terminu najpewniej pojawi się lepsza oferta dla Twoich preferencji.")
    if bool(lider.get("ryzyko_budzetu", False)):
        uz.append("Uwaga: opłaty są szacowane i górna granica szacunku przekracza budżet – dopytaj o media.")
    return Rekomendacja(decyzja, str(lider["id"]), pct, n, p_lep, uz)
