"""Analizy do raportu: przyklad dzialania, walidacja, kalibracja i wrazliwosc.

Uruchomienie:  python analiza.py   ->  zapisuje wykresy i wyniki.json do ../raport_z3/
Wszystkie liczby w raporcie pochodza z tego skryptu.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from roomradar import Preferencje, analizuj, dzis_zbioru, przygotuj, wczytaj_oferty  # noqa: E402
from roomradar import config as cfg  # noqa: E402
from roomradar.config import KODY, NAZWY, WAGI_DOMYSLNE, wagi_roc  # noqa: E402
from roomradar.model import filtr_ograniczen, ocen, zakresy_odniesienia  # noqa: E402
from roomradar.niepewnosc import monte_carlo  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "raport_z3"
FIG = OUT / "fig"
FIG.mkdir(parents=True, exist_ok=True)

INK, TEAL, CORAL, MUTED = "#17324D", "#087E8B", "#F28F6B", "#5B6B7A"
PALETA = ["#087E8B", "#17324D", "#F28F6B", "#5B9AA0", "#E0A030", "#8C6BB1", "#B8C4CE"]
plt.rcParams.update({"font.family": "Arial", "font.size": 9.5, "axes.edgecolor": "#B8C4CE",
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})

DZIS = dzis_zbioru()
DANE = przygotuj(wczytaj_oferty(), DZIS)
WYNIKI: dict = {"dzis": DZIS.isoformat()}


def pref(**kw) -> Preferencje:
    base = dict(budzet=2000, max_dojazd=50, dzis=DZIS, termin_najmu=DZIS + timedelta(days=21))
    base.update(kw)
    return Preferencje(**base)


def r2(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3)


# ====================================================================== 0. dane
biez = DANE[DANE["status"] == "aktualna"]
WYNIKI["dane"] = {
    "liczba_ofert": int(len(DANE)), "biezace": int(len(biez)), "historyczne": int((DANE["status"] != "aktualna").sum()),
    "oplaty_szacowane_proc": r2(DANE["oplaty_szacowane"].mean()),
    "mediana_oplat": r2(DANE["oplaty"].median()), "p25_oplat": r2(DANE["oplaty"].quantile(.25)),
    "p75_oplat": r2(DANE["oplaty"].quantile(.75)),
    "ryzyko_wysokie": int((DANE["ryzyko"] == "wysokie").sum()), "ryzyko_srednie": int((DANE["ryzyko"] == "średnie").sum()),
    "mediana_kosztu": r2(DANE["koszt"].median()),
}

# ====================================================================== 1. scenariusz bazowy
P0 = pref()
W0 = analizuj(DANE, P0, n_mc=2000)
WYNIKI["zakresy"] = {k: [r2(z.najlepszy), r2(z.najgorszy)] for k, z in W0.zakresy.items()}
rk = W0.ranking
WYNIKI["bazowy"] = {
    "dopuszczalne": int(len(rk)), "odrzucone": int(len(biez) - len(rk)), "rynek": int(len(W0.rynek)),
    "decyzja": W0.rekomendacja.decyzja, "oferta": W0.rekomendacja.oferta_id,
    "percentyl": r2(W0.rekomendacja.percentyl), "p_lepszej": r2(W0.rekomendacja.p_lepszej),
    "oczekiwane_oferty": r2(W0.rekomendacja.oczekiwane_oferty),
    "uzasadnienie": W0.rekomendacja.uzasadnienie,
    "ranking": [
        {"miejsce": int(r.miejsce), "id": r.id, "dzielnica": r.dzielnica, "koszt": r2(r.koszt),
         "szac": bool(r.oplaty_szacowane), "dojazd": int(r.dojazd), "m2": int(r.m2), "kaucja": int(r.kaucja),
         "stan": int(r.stan), "wsp": int(r.wspollokatorzy), "umowa": int(r.umowa), "wynik": r2(r.wynik),
         "ryzyko": r.ryzyko, "flagi": r.flagi_ryzyka}
        for r in rk.itertuples()
    ],
    "odrzucone_powody": {
        r.id: r.powody_odrzucenia for r in W0.oferty[(W0.oferty.status == "aktualna") & ~W0.oferty.dopuszczalna].itertuples()
    },
}
from roomradar.model import wyjasnij  # noqa: E402

WYNIKI["bazowy"]["wyjasnienia"] = {r["id"]: wyjasnij(r, W0.sredni_wklad) for _, r in rk.head(5).iterrows()}

# wykres 1: wklad kryteriow (top 8)
top = rk.head(8).iloc[::-1]
fig, ax = plt.subplots(figsize=(7.2, 3.4))
lewo = np.zeros(len(top))
for k, kol in zip(KODY, PALETA):
    ax.barh(top["id"], top[f"c_{k}"], left=lewo, color=kol, label=NAZWY[k], height=0.62)
    lewo += top[f"c_{k}"].to_numpy()
for y, (v, ryz) in enumerate(zip(top["wynik"], top["ryzyko"])):
    ax.text(v + 0.01, y, f"{v:.2f}" + ("  ⚠ ryzyko oszustwa" if ryz == "wysokie" else ""), va="center",
            fontsize=8.5, color="#C0392B" if ryz == "wysokie" else INK)
ax.set_xlim(0, 1.05)
ax.set_xlabel("wynik = suma ważonych ocen kryteriów")
ax.legend(ncol=4, fontsize=7.5, loc="lower center", bbox_to_anchor=(0.45, -0.42), frameon=False)
fig.tight_layout()
fig.savefig(FIG / "1_ranking_wklad.png", bbox_inches="tight")
plt.close(fig)

# wykres 2: niepewnosc miejsc (MC)
mc = W0.mc
fig, ax = plt.subplots(figsize=(7.2, 2.9))
x = np.arange(len(mc))
ax.vlines(x, mc["miejsce_p05"], mc["miejsce_p95"], color=TEAL, lw=6, alpha=.35)
miejsca_bazowe = [int(rk[rk.id == i]["miejsce"].iloc[0]) for i in mc["id"]]
pozycje_wiar = np.arange(1, len(mc) + 1)
ax.scatter(x, pozycje_wiar, color=INK, zorder=3, s=18, label="miejsce dla wartości punktowych")
for xi, pr in zip(x, mc["p_pierwsze"]):
    if pr > 0.005:
        ax.text(xi, 0.35, f"{pr:.0%}", ha="center", fontsize=8, color=CORAL, fontweight="bold")
ax.set_xticks(x, mc["id"])
ax.invert_yaxis()
ax.set_ylim(len(mc) + 0.6, -0.1)
ax.set_ylabel("miejsce (wśród wiarygodnych)")
ax.set_title("Zakres miejsc w 90% symulacji; nad osią: P(1. miejsce)", fontsize=9.5, color=MUTED)
fig.tight_layout()
fig.savefig(FIG / "2_niepewnosc.png", bbox_inches="tight")
plt.close(fig)
WYNIKI["mc"] = [{k: (r2(v) if isinstance(v, float) else (int(v) if isinstance(v, (np.integer,)) else v))
                 for k, v in row.items()} for row in mc.to_dict("records")]

# wykres 3: tlo rynku
fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.hist(W0.rynek["wynik"], bins=np.arange(0.2, 0.81, 0.025), color="#B8C4CE", edgecolor="white")
lid = rk[rk.id == W0.rekomendacja.oferta_id].iloc[0]
ax.axvline(lid["wynik"], color=CORAL, lw=2)
ax.text(lid["wynik"] + 0.01, ax.get_ylim()[1] * 0.85, f"{lid['id']}: lepsza od {W0.rekomendacja.percentyl:.0%} ofert",
        color=CORAL, fontsize=9, fontweight="bold")
ax.set_xlabel("wynik oferty dla preferencji studenta (oferty historyczne z ostatnich 6 tygodni)")
ax.set_ylabel("liczba ofert")
fig.tight_layout()
fig.savefig(FIG / "3_rynek.png", bbox_inches="tight")
plt.close(fig)

# ====================================================================== 2. wrazliwosc na wagi
WYNIKI["wrazliwosc"] = [
    {k: (None if (isinstance(v, float) and np.isnan(v)) else (int(v) if isinstance(v, (np.integer, float)) and k.endswith("pp") else v))
     for k, v in row.items()} for row in W0.wrazliwosc.to_dict("records")
]

# wykres 4: wynik ofert w funkcji wagi kosztu (pozostale proporcjonalnie)
wiar = rk[rk.ryzyko != "wysokie"].head(5)
zak = W0.zakresy
fig, ax = plt.subplots(figsize=(7.2, 2.8))
siatka = np.linspace(0, 0.7, 71)
w0 = P0.wagi_znormalizowane()
for (i, row), kol in zip(wiar.iterrows(), PALETA):
    ys = []
    for wk in siatka:
        w = {j: (wk if j == "koszt" else w0[j] / (1 - w0["koszt"]) * (1 - wk)) for j in KODY}
        ys.append(sum(w[j] * row[f"v_{j}"] for j in KODY))
    ax.plot(siatka * 100, ys, color=kol, lw=1.8, label=row["id"])
ax.axvline(w0["koszt"] * 100, color=MUTED, ls=":", lw=1)
ax.text(w0["koszt"] * 100 + 0.8, ax.get_ylim()[0] + 0.01, "waga domyślna", fontsize=8, color=MUTED)
ax.set_xlabel("waga kryterium „koszt” [%] (pozostałe wagi skalowane proporcjonalnie)")
ax.set_ylabel("wynik")
ax.legend(ncol=5, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22))
fig.tight_layout()
fig.savefig(FIG / "4_wrazliwosc_koszt.png", bbox_inches="tight")
plt.close(fig)

# ====================================================================== 3. profile preferencji
profile = {
    "domyślny": dict(WAGI_DOMYSLNE),
    "oszczędny": {"koszt": .50, "dojazd": .15, "stan": .10, "m2": .05, "umowa": .05, "kaucja": .10, "wspollokatorzy": .05},
    "wygodny": {"koszt": .15, "dojazd": .35, "stan": .20, "m2": .15, "umowa": .05, "kaucja": .05, "wspollokatorzy": .05},
    "bezpieczny najem": {"koszt": .25, "dojazd": .20, "stan": .10, "m2": .05, "umowa": .30, "kaucja": .05, "wspollokatorzy": .05},
    "ROC: dojazd > koszt > stan > …": wagi_roc(["dojazd", "koszt", "stan", "umowa", "m2", "wspollokatorzy", "kaucja"]),
}
WYNIKI["profile"] = []
for nazwa, wagi in profile.items():
    w = analizuj(DANE, pref(wagi=wagi), n_mc=1000)
    wr = w.ranking[w.ranking.ryzyko != "wysokie"]
    WYNIKI["profile"].append({
        "profil": nazwa, "wagi": {k: round(v, 2) for k, v in pref(wagi=wagi).wagi_znormalizowane().items()},
        "top3": list(wr["id"].head(3)), "decyzja": w.rekomendacja.decyzja,
        "percentyl": r2(w.rekomendacja.percentyl), "p_lepszej": r2(w.rekomendacja.p_lepszej),
    })

# ====================================================================== 4. zmiany danych i kontekstu
scen = []


def dodaj(opis, w):
    scen.append({"scenariusz": opis, "oferta": w.rekomendacja.oferta_id, "decyzja": w.rekomendacja.decyzja,
                 "percentyl": r2(w.rekomendacja.percentyl), "n": r2(w.rekomendacja.oczekiwane_oferty),
                 "p_lepszej": r2(w.rekomendacja.p_lepszej)})


dodaj("bazowy (budżet 2000 zł, 50 min, przeprowadzka za 21 dni)", W0)
lider = W0.rekomendacja.oferta_id
d1 = DANE.copy()
d1.loc[d1.id == lider, "status"] = "nieaktualna"
dodaj(f"oferta {lider} zniknęła z rynku", analizuj(d1, P0, n_mc=1000))
d2 = DANE.copy()
d2.loc[d2.id == lider, ["stan", "obejrzana"]] = [max(int(d2.loc[d2.id == lider, "stan"].iloc[0]) - 2, 1), 1]
d2 = przygotuj(d2.drop(columns=[c for c in d2.columns if c not in wczytaj_oferty().columns]), DZIS)
dodaj(f"po obejrzeniu {lider}: stan gorszy o 2 pkt", analizuj(d2, P0, n_mc=1000))
dodaj("przeprowadzka za 45 dni", analizuj(DANE, pref(termin_najmu=DZIS + timedelta(days=45)), n_mc=1000))
dodaj("przeprowadzka za 5 dni", analizuj(DANE, pref(termin_najmu=DZIS + timedelta(days=5)), n_mc=1000))
slabe = DANE.copy()
top3 = list(W0.ranking[W0.ranking.ryzyko != "wysokie"]["id"].head(3))
slabe.loc[slabe.id.isin(top3), "status"] = "nieaktualna"
slabe.loc[slabe.id.isin(top3), "data_zebrania"] = DZIS - timedelta(days=60)  # poza oknem historii
dodaj(f"zniknęły 3 najlepsze oferty ({', '.join(top3)}), przeprowadzka za 21 dni", analizuj(slabe, P0, n_mc=1000))
dodaj("zniknęły 3 najlepsze oferty, przeprowadzka za 45 dni",
      analizuj(slabe, pref(termin_najmu=DZIS + timedelta(days=45)), n_mc=1000))
dodaj("zniknęły 3 najlepsze oferty, przeprowadzka za 5 dni",
      analizuj(slabe, pref(termin_najmu=DZIS + timedelta(days=5)), n_mc=1000))
dodaj("budżet 1700 zł", analizuj(DANE, pref(budzet=1700), n_mc=1000))
dodaj("limit dojazdu 25 min", analizuj(DANE, pref(max_dojazd=25), n_mc=1000))
WYNIKI["scenariusze"] = scen

# ====================================================================== 5. walidacja: przyklad z karty i odwracanie rang
karta = ["A", "B", "E", "F"]
sub = W0.oferty[W0.oferty.id.isin(karta)].set_index("id").loc[karta]
WYNIKI["karta_nowa_metoda"] = {i: r2(sub.loc[i, "wynik"]) for i in karta}


def minmax_saw(df, wagi):
    s = np.zeros(len(df))
    for k in KODY:
        col = df[k].astype(float)
        lo, hi = col.min(), col.max()
        if hi == lo:
            u = np.ones(len(df))
        elif k in ("koszt", "dojazd", "kaucja", "wspollokatorzy"):
            u = (hi - col) / (hi - lo)
        else:
            u = (col - lo) / (hi - lo)
        s += wagi[k] * np.asarray(u)
    return pd.Series(s, index=df["id"])


f0 = filtr_ograniczen(DANE, P0)
biez_dop = f0[(f0.status == "aktualna") & f0.dopuszczalna & (f0.ryzyko != "wysokie")]
wagi0 = P0.wagi_znormalizowane()
mm_pelne = list(minmax_saw(biez_dop, wagi0).sort_values(ascending=False).index)
st_pelne = list(ocen(biez_dop, P0, W0.zakresy).set_index("id")["wynik"].sort_values(ascending=False).index)
przypadki = []
for usun in biez_dop["id"]:
    reszta = biez_dop[biez_dop.id != usun]
    mm_po = list(minmax_saw(reszta, wagi0).sort_values(ascending=False).index)
    st_po = list(ocen(reszta, P0, W0.zakresy).set_index("id")["wynik"].sort_values(ascending=False).index)
    mm_przed = [i for i in mm_pelne if i != usun]
    st_przed = [i for i in st_pelne if i != usun]
    przypadki.append({
        "usunieta": usun,
        "minmax_zmiany": int(sum(a != b for a, b in zip(mm_przed, mm_po))),
        "minmax_lider_zmieniony": mm_przed[0] != mm_po[0],
        "stale_zmiany": int(sum(a != b for a, b in zip(st_przed, st_po))),
        "minmax_przed": mm_przed[:6], "minmax_po": mm_po[:6],
    })
zle = [c for c in przypadki if c["minmax_zmiany"] > 0]
WYNIKI["odwracanie_rang"] = {
    "liczba_prob": len(przypadki), "minmax_proby_ze_zmiana": len(zle),
    "minmax_proby_ze_zmiana_lidera": sum(c["minmax_lider_zmieniony"] for c in przypadki),
    "stale_proby_ze_zmiana": sum(c["stale_zmiany"] > 0 for c in przypadki),
    "przyklad": max(zle, key=lambda c: c["minmax_zmiany"]) if zle else None,
}

# ====================================================================== 6. kalibracja parametrow
# 6a. liczba symulacji MC: stabilnosc P(1. miejsce) lidera
wiar_rank = rk[rk.ryzyko != "wysokie"]
oplaty_znane = DANE["oplaty"].dropna().to_numpy()
kal_mc = []
for n in (100, 250, 500, 1000, 2000, 5000):
    vals = [float(monte_carlo(wiar_rank, P0, W0.zakresy, oplaty_znane, n=n, seed=s)["p_pierwsze"].iloc[0])
            for s in range(10)]
    kal_mc.append({"n": n, "srednia": r2(np.mean(vals)), "odch_std": r2(np.std(vals))})
WYNIKI["kalibracja_mc"] = kal_mc

# 6b. prog "podejrzanie tanio": ile ofert z wzorcem oszustwa (przedplata + brak ogladania) wykrywa sama regula cenowa
wzorzec = (DANE["przedplata_przed_obejrzeniem"] == 1) & (DANE["mozliwosc_obejrzenia"] == 0)
med = DANE.groupby("dzielnica")["koszt"].transform("median")
kal_prog = []
for prog in (0.6, 0.7, 0.8, 0.9):
    flaga = DANE["koszt"] < prog * med
    kal_prog.append({"prog": prog, "oznaczone": int(flaga.sum()), "trafione": int((flaga & wzorzec).sum()),
                     "falszywe_alarmy": int((flaga & ~wzorzec).sum()), "wzorce_ogolem": int(wzorzec.sum())})
WYNIKI["kalibracja_progu_ceny"] = kal_prog

# 6c. zakresy odniesienia: porownanie ze skalami z min-max biezacych ofert
WYNIKI["kalibracja_zakresow"] = {
    k: {"stale": [r2(z.najlepszy), r2(z.najgorszy)],
        "minmax_biezace": [r2(biez_dop[k].min()), r2(biez_dop[k].max())]} for k, z in W0.zakresy.items()
}

# 6d. okno rynku: wplyw dlugosci okna historii na tlo rynku i decyzje
kal_okno = []
for okno in (14, 28, 42, 56):
    for nazwa, dane_s in (("bazowy", DANE), ("bez 3 najlepszych", slabe)):
        w = analizuj(dane_s, P0, n_mc=200, okno_dni=okno)
        kal_okno.append({"okno_dni": okno, "scenariusz": nazwa, "ofert_w_tle": int(len(w.rynek)),
                         "lambda": r2(len(w.rynek) / okno), "percentyl": r2(w.rekomendacja.percentyl),
                         "p_lepszej": r2(w.rekomendacja.p_lepszej), "decyzja": w.rekomendacja.decyzja})
WYNIKI["kalibracja_okna"] = kal_okno

# 6e. skutecznosc rezerwacji q: wplyw na decyzje (scenariusz bez 3 najlepszych, 21 i 45 dni)
from roomradar.rekomendacja import p_lepszej_oferty, percentyl_wygladzony  # noqa: E402

kal_q = []
for dni in (21, 45):
    w = analizuj(slabe, pref(termin_najmu=DZIS + timedelta(days=dni)), n_mc=200)
    for q in (0.25, 0.5, 0.75, 1.0):
        lid_w = float(w.ranking[w.ranking.id == w.rekomendacja.oferta_id]["wynik"].iloc[0])
        pl = p_lepszej_oferty(percentyl_wygladzony(lid_w, w.rynek["wynik"].to_numpy()),
                              w.rekomendacja.oczekiwane_oferty, q)
        dec = ("REZERWUJ TERAZ" if pl < cfg.PROG_REZERWUJ
               else ("OBEJRZYJ SZYBKO" if pl < cfg.PROG_CZEKAJ else "MOŻESZ POCZEKAĆ"))
        kal_q.append({"dni": dni, "q": q, "p_lepszej": r2(pl), "decyzja": dec, "oferta": w.rekomendacja.oferta_id,
                      "percentyl": r2(w.rekomendacja.percentyl), "n": r2(w.rekomendacja.oczekiwane_oferty)})
WYNIKI["kalibracja_q"] = kal_q

# wykres 5: P(lepszej) w funkcji dni do przeprowadzki dla kilku percentyli
fig, ax = plt.subplots(figsize=(7.2, 2.7))
lam0 = len(W0.rynek) / cfg.OKNO_RYNKU_DNI
dni = np.arange(0, 61)
for pc, kol in zip((0.6, 0.8, 0.9, 0.95), PALETA):
    ax.plot(dni, [p_lepszej_oferty(pc, lam0 * d) for d in dni], color=kol, lw=1.8, label=f"oferta lepsza od {pc:.0%}")
ax.axhspan(0, cfg.PROG_REZERWUJ, color=TEAL, alpha=.07)
ax.axhspan(cfg.PROG_CZEKAJ, 1, color=MUTED, alpha=.07)
ax.text(59, 0.06, "REZERWUJ TERAZ", ha="right", fontsize=8, color=TEAL)
ax.text(59, 0.62, "OBEJRZYJ SZYBKO", ha="right", fontsize=8, color="#B07A10")
ax.text(59, 0.88, "MOŻESZ POCZEKAĆ", ha="right", fontsize=8, color=MUTED)
ax.set_xlabel("dni do przeprowadzki")
ax.set_ylabel("P(lepsza i osiągalna oferta)")
ax.set_ylim(0, 1)
ax.legend(ncol=4, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22))
fig.tight_layout()
fig.savefig(FIG / "5_czekac.png", bbox_inches="tight")
plt.close(fig)
WYNIKI["lambda_bazowa"] = r2(lam0)

(OUT / "wyniki.json").write_text(json.dumps(WYNIKI, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(json.dumps({k: WYNIKI[k] for k in ("bazowy",)}, ensure_ascii=False, default=str)[:600])
print("OK ->", OUT)
