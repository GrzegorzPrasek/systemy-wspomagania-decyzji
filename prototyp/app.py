"""RoomRadar - interfejs prototypu (Streamlit).

Uruchomienie:  streamlit run app.py
"""

from __future__ import annotations

from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

from roomradar import Preferencje, analizuj, dzis_zbioru, przygotuj, wczytaj_oferty
from roomradar.config import KODY, NAZWY, WAGI_DOMYSLNE, wagi_roc

st.set_page_config(page_title="RoomRadar", page_icon="🏠", layout="wide")

KOLORY_DECYZJI = {
    "REZERWUJ TERAZ": "#087E8B",
    "OBEJRZYJ SZYBKO": "#E0A030",
    "MOŻESZ POCZEKAĆ": "#5B6B7A",
    "NAJPIERW ZWERYFIKUJ": "#C0392B",
    "BRAK OFERT": "#5B6B7A",
}
EDYTOWALNE = ["stan", "obejrzana", "status"]
PALETA = ["#087E8B", "#17324D", "#F28F6B", "#5B9AA0", "#E0A030", "#8C6BB1", "#B8C4CE"]


# ------------------------------------------------------------------ dane w sesji
DZIS = dzis_zbioru()
if "oferty" not in st.session_state:
    st.session_state.oferty = wczytaj_oferty()

# ------------------------------------------------------------------ panel boczny
with st.sidebar:
    st.header("Twoje warunki")
    budzet = st.slider("Maksymalny koszt miesięczny [zł]", 1000, 3000, 2000, 50)
    max_dojazd = st.slider("Maksymalny dojazd na uczelnię [min]", 15, 90, 50, 5)
    termin = st.date_input("Od kiedy potrzebujesz pokoju", DZIS + timedelta(days=21), min_value=DZIS)
    st.caption(f"Uczelnia: PW, kampus główny · data analizy: {DZIS:%d.%m.%Y}")

    st.header("Co jest dla Ciebie ważne")
    tryb = st.radio("Sposób ustalania wag", ["Suwaki", "Kolejność kryteriów"], horizontal=True)
    if tryb == "Suwaki":
        surowe = {k: st.slider(NAZWY[k], 0, 100, int(WAGI_DOMYSLNE[k] * 100), 5) for k in KODY}
        if sum(surowe.values()) == 0:
            st.error("Ustaw co najmniej jedną wagę większą od zera.")
            st.stop()
        wagi = {k: v / sum(surowe.values()) for k, v in surowe.items()}
    else:
        st.caption("Wybierz kryteria od najważniejszego. Wagi zostaną policzone metodą ROC.")
        kolejnosc = st.multiselect("Kolejność ważności", KODY, default=KODY, format_func=lambda k: NAZWY[k])
        if not kolejnosc:
            st.error("Wybierz co najmniej jedno kryterium.")
            st.stop()
        wagi = {k: 0.0 for k in KODY} | wagi_roc(kolejnosc)
    st.dataframe(
        pd.DataFrame({"kryterium": [NAZWY[k] for k in KODY], "waga": [f"{wagi[k]:.0%}" for k in KODY]}),
        hide_index=True, width="stretch",
    )

p = Preferencje(budzet=budzet, max_dojazd=max_dojazd, termin_najmu=termin, dzis=DZIS, wagi=wagi)
dane = przygotuj(st.session_state.oferty, DZIS)
w = analizuj(dane, p, n_mc=1500)
rek = w.rekomendacja

# ------------------------------------------------------------------ naglowek i rekomendacja
st.title("RoomRadar")
st.caption("Zanim dobry pokój zniknie · system wspomagania decyzji przy wyborze pokoju dla studenta")

kolor = KOLORY_DECYZJI.get(rek.decyzja, "#5B6B7A")
c1, c2 = st.columns([1, 2])
with c1:
    st.markdown(
        f"<div style='background:{kolor};color:white;border-radius:12px;padding:18px 20px'>"
        f"<div style='font-size:14px;opacity:.85'>Rekomendacja</div>"
        f"<div style='font-size:28px;font-weight:700;line-height:1.2'>{rek.decyzja}</div>"
        f"<div style='font-size:16px;margin-top:6px'>oferta {rek.oferta_id or '–'}</div></div>",
        unsafe_allow_html=True,
    )
    if rek.percentyl == rek.percentyl:  # nie NaN
        m1, m2 = st.columns(2)
        m1.metric("Lepsza od ofert z historii", f"{rek.percentyl:.0%}")
        m2.metric("Szansa na lepszą", f"{rek.p_lepszej:.0%}" if rek.p_lepszej == rek.p_lepszej else "–")
with c2:
    st.markdown("**Dlaczego?**")
    for u in rek.uzasadnienie:
        st.markdown(f"- {u}")
    st.caption("System nie podejmuje decyzji za Ciebie – ostateczny wybór i kontakt z wynajmującym należą do Ciebie.")

# ------------------------------------------------------------------ zakladki
t_rank, t_why, t_unc, t_sens, t_market, t_edit, t_rej = st.tabs([
    "Ranking", "Wkład kryteriów", "Niepewność", "Wrażliwość na wagi", "Rynek", "Moje oferty", "Odrzucone",
])

with t_rank:
    r = w.ranking.copy()
    r["koszt"] = [f"≈{k:.0f}" if s else f"{k:.0f}" for k, s in zip(r["koszt"], r["oplaty_szacowane"])]
    r["ostrzeżenia"] = [
        "; ".join((["⚠ RYZYKO: " + ", ".join(f)] if ryz == "wysokie" else [f"! {', '.join(f)}"] if f else []) + u)
        for f, ryz, u in zip(r["flagi_ryzyka"], r["ryzyko"], r["uwagi"])
    ]
    st.dataframe(
        r[["miejsce", "id", "dzielnica", "koszt", "dojazd", "m2", "kaucja", "stan", "wspollokatorzy", "umowa",
           "wynik", "ostrzeżenia"]].rename(columns={
            "dojazd": "dojazd [min]", "m2": "m²", "wspollokatorzy": "współlok.", "koszt": "koszt [zł]"}),
        hide_index=True, width="stretch",
        column_config={"wynik": st.column_config.ProgressColumn("wynik", min_value=0, max_value=1, format="%.2f")},
    )
    st.caption("„≈” – koszt zawiera szacowane opłaty. Wynik 0–1: suma ważona ocen kryteriów na stałych skalach.")

with t_why:
    rr = w.ranking.head(10)
    dl = rr.melt(id_vars=["id"], value_vars=[f"c_{k}" for k in KODY], var_name="kryterium", value_name="wkład")
    dl["kryterium"] = dl["kryterium"].str[2:].map(NAZWY)
    st.altair_chart(
        alt.Chart(dl).mark_bar().encode(
            y=alt.Y("id:N", sort=list(rr["id"]), title="oferta"),
            x=alt.X("wkład:Q", title="wkład do wyniku", stack="zero"),
            color=alt.Color("kryterium:N", sort=[NAZWY[k] for k in KODY],
                            scale=alt.Scale(domain=[NAZWY[k] for k in KODY], range=PALETA)),
            tooltip=["id", "kryterium", alt.Tooltip("wkład:Q", format=".3f")],
        ).properties(height=360),
        width="stretch",
    )
    from roomradar.model import wyjasnij
    for _, row in rr.head(5).iterrows():
        st.markdown(f"**{row['id']}** ({row['dzielnica']}, wynik {row['wynik']:.2f}): {wyjasnij(row, w.sredni_wklad)}")
    st.caption("Mocne i słabe strony liczone względem przeciętnej oferty z rynku.")

with t_unc:
    if w.mc.empty:
        st.info("Brak ofert do analizy.")
    else:
        m = w.mc.copy()
        m["P(1. miejsce)"] = m["p_pierwsze"].map("{:.0%}".format)
        m["zakres miejsc (90%)"] = m["miejsce_p05"].astype(str) + "–" + m["miejsce_p95"].astype(str)
        m["zakres wyniku (90%)"] = m["wynik_p05"].map("{:.2f}".format) + "–" + m["wynik_p95"].map("{:.2f}".format)
        m["P(przekroczenia budżetu)"] = m["p_przekroczenia_budzetu"].map("{:.0%}".format)
        st.dataframe(m[["id", "P(1. miejsce)", "zakres miejsc (90%)", "zakres wyniku (90%)",
                        "P(przekroczenia budżetu)"]], hide_index=True, width="stretch")
        st.caption("1500 symulacji: losowane nieznane opłaty, wahania czasu dojazdu i ±1 pkt stanu "
                   "dla pokoi nieobejrzanych. Oferty z wysokim ryzykiem oszustwa pominięte.")

with t_sens:
    if w.wrazliwosc.empty:
        st.info("Za mało ofert do analizy wrażliwości.")
    else:
        s = w.wrazliwosc.copy()
        s["kryterium"] = s["kryterium"].map(NAZWY)
        s["zwiększenie wagi zmienia lidera o"] = [
            f"+{a:.0f} pp → {b}" if pd.notna(a) else "nie zmienia" for a, b in zip(s["zmiana_w_gore_pp"], s["nowy_lider_w_gore"])]
        s["zmniejszenie wagi zmienia lidera o"] = [
            f"−{a:.0f} pp → {b}" if pd.notna(a) else "nie zmienia" for a, b in zip(s["zmiana_w_dol_pp"], s["nowy_lider_w_dol"])]
        st.dataframe(s[["kryterium", "waga_pp", "zwiększenie wagi zmienia lidera o",
                        "zmniejszenie wagi zmienia lidera o"]].rename(columns={"waga_pp": "waga [pp]"}),
                     hide_index=True, width="stretch")
        st.caption("Im mniejsza zmiana wagi zmienia lidera, tym bardziej rekomendacja zależy od tej preferencji.")

with t_market:
    rynek = w.rynek[["id", "wynik", "status"]].copy()
    lid = rek.oferta_id
    rynek["oferta"] = "historyczna"
    if lid is not None and (w.ranking["id"] == lid).any():
        rek_w = w.ranking[w.ranking["id"] == lid][["id", "wynik", "status"]].assign(oferta="rekomendowana")
        rynek = pd.concat([rynek, rek_w], ignore_index=True)
    st.altair_chart(
        alt.Chart(rynek).mark_bar().encode(
            x=alt.X("wynik:Q", bin=alt.Bin(step=0.05), title="wynik oferty dla Twoich preferencji"),
            y=alt.Y("count():Q", title="liczba ofert"),
            color=alt.Color("oferta:N", scale=alt.Scale(domain=["historyczna", "rekomendowana"],
                                                        range=["#B8C4CE", "#F28F6B"])),
        ).properties(height=300),
        width="stretch",
    )
    st.caption(f"{len(w.rynek)} wiarygodnych ofert z ostatnich 6 tygodni, które spełniały Twoje warunki "
               "i już zniknęły z rynku – na ich podstawie system ocenia, czy warto czekać.")

with t_edit:
    st.markdown("Po obejrzeniu pokoju popraw ocenę stanu i oznacz go jako obejrzany; nieaktualne oferty oznacz "
                "statusem „nieaktualna”. Ranking przelicza się od razu.")
    biezace = st.session_state.oferty[st.session_state.oferty["status"] == "aktualna"]
    edyt = st.data_editor(
        biezace[["id", "dzielnica", "czynsz", "oplaty", "dojazd_min"] + EDYTOWALNE],
        disabled=["id", "dzielnica", "czynsz", "oplaty", "dojazd_min"], hide_index=True,
        column_config={
            "stan": st.column_config.NumberColumn("stan (1–5)", min_value=1, max_value=5, step=1),
            "obejrzana": st.column_config.CheckboxColumn("obejrzana"),
            "status": st.column_config.SelectboxColumn("status", options=["aktualna", "nieaktualna"]),
        },
        key="edytor",
    )
    if st.button("Zapisz zmiany i przelicz"):
        df = st.session_state.oferty.set_index("id")
        e = edyt.set_index("id")
        e["obejrzana"] = e["obejrzana"].astype(int)
        df.update(e[EDYTOWALNE])
        st.session_state.oferty = df.reset_index()
        st.rerun()

    with st.expander("Dodaj nową ofertę"):
        with st.form("nowa"):
            a, b, c = st.columns(3)
            dz = a.text_input("Dzielnica", "Ochota")
            czynsz = b.number_input("Czynsz [zł]", 300, 5000, 1500, 50)
            oplaty_znane = c.checkbox("Opłaty podane w ogłoszeniu", True)
            oplaty = a.number_input("Opłaty [zł]", 0, 1000, 200, 10)
            m2 = b.number_input("Powierzchnia [m²]", 5, 40, 12)
            kaucja = c.number_input("Kaucja [zł]", 0, 10000, 1500, 100)
            stan = a.slider("Stan (1–5)", 1, 5, 3)
            wsp = b.number_input("Współlokatorzy", 0, 8, 2)
            dojazd = c.number_input("Dojazd [min]", 1, 120, 30)
            przes = a.number_input("Przesiadki", 0, 4, 0)
            pis = b.checkbox("Umowa pisemna", True)
            wyp = c.number_input("Wypowiedzenie [mies.]", 0, 6, 1)
            mino = a.number_input("Minimalny okres najmu [mies.]", 0, 24, 0)
            dost = b.date_input("Dostępny od", DZIS)
            przedplata = c.checkbox("Wynajmujący chce przelewu przed obejrzeniem", False)
            if st.form_submit_button("Dodaj"):
                nowy = {
                    "id": f"U{len(st.session_state.oferty) + 1}", "dzielnica": dz, "czynsz": czynsz,
                    "oplaty": oplaty if oplaty_znane else float("nan"), "m2": m2, "kaucja": kaucja, "stan": stan,
                    "wspollokatorzy": wsp, "umowa_pisemna": int(pis), "wypowiedzenie_mies": wyp,
                    "min_okres_mies": mino, "dojazd_min": dojazd, "przesiadki": przes, "umeblowany": 1,
                    "jednoosobowy": 1, "dostepny_od": dost, "data_zebrania": DZIS, "data_wycofania": None,
                    "status": "aktualna", "obejrzana": 0, "przedplata_przed_obejrzeniem": int(przedplata),
                    "mozliwosc_obejrzenia": int(not przedplata), "zrodlo": "dodana ręcznie",
                }
                st.session_state.oferty = pd.concat([st.session_state.oferty, pd.DataFrame([nowy])],
                                                    ignore_index=True)
                st.rerun()

with t_rej:
    odrz = w.oferty[(w.oferty["status"] == "aktualna") & ~w.oferty["dopuszczalna"]]
    st.dataframe(
        pd.DataFrame({"id": odrz["id"], "dzielnica": odrz["dzielnica"],
                      "powód": ["; ".join(x) for x in odrz["powody_odrzucenia"]]}),
        hide_index=True, width="stretch",
    )
    st.caption("Oferty niespełniające ograniczeń nie konkurują w rankingu.")
