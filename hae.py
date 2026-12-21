"""Hakee StatFin-taulukon 156f (rakennus- ja asuntotuotanto) ja tallentaa sen CSV:ksi."""
import csv
import itertools
import os
import time
 
import requests
 
URL = "https://pxdata.stat.fi/PxWeb/api/v1/fi/StatFin/raku/156f.px"
TIEDOSTO = "data/raku_156f.csv"
 
VAIHE = "rakennusvaihe_1_20250101"
ALUE = "alue_23_20260101"
KUUKAUSI = "timeperiod_m"
LUOKKA = "rakennus_6_20180101"
TIEDOT = "contentscode"
 
VAIHEET = ["1", "2", "3"]  # 1 = luvat, 2 = aloitetut, 3 = valmistuneet
LUOKAT = [
    "SSS", "01", "011", "012", "013", "014", "02T19", "02", "03T05", "03",
    "04", "05", "06T08_13", "06", "07", "08", "09T12", "09", "10", "11",
    "12", "13", "14", "19",
]
# Tietokoodi -> sarakkeen nimi
MITTARIT = {
    "raku-tilavuusToimenpide": "TILAVUUS_M3",
    "raku-kerrosalaToimenpide": "KERROSALA_M2",
    "raku-uusiAsuntoLkm": "UUDET_ASUNNOT_KPL",
    "raku-rakentamistoimenpideLkm": "RAKENTAMISTOIMENPITEET_KPL",
}
 
 
def ehto(koodi, arvot, suodatin="item"):
    return {"code": koodi, "selection": {"filter": suodatin, "values": arvot}}
 
 
def hae(vaihe):
    kysely = {
        "query": [
            ehto(VAIHE, [vaihe]),
            ehto(ALUE, ["SSS"]),
            ehto(KUUKAUSI, ["*"], "all"),
            ehto(LUOKKA, LUOKAT),
            ehto(TIEDOT, list(MITTARIT)),
        ],
        "response": {"format": "json-stat2"},
    }
    r = requests.post(URL, json=kysely, timeout=120)
    if not r.ok:
        raise SystemExit(f"Haku epäonnistui ({r.status_code}): {r.text[:500]}")
    return r.json()
 
 
def riveiksi(js):
    """Purkaa json-stat2-vastauksen: yksi rivi per vaihe, alue, kuukausi ja luokka."""
    koodit, nimet = [], {}
    for dim in js["id"]:
        kat = js["dimension"][dim]["category"]
        nimet[dim] = kat.get("label", {})
        indeksi = kat.get("index", list(nimet[dim]))
        if isinstance(indeksi, dict):
            indeksi = sorted(indeksi, key=indeksi.get)
        koodit.append(indeksi)
 
    arvot = js["value"]
    if isinstance(arvot, dict):  # json-stat2 sallii myös harvan muodon
        hae_arvo = lambda i: arvot.get(str(i))
    else:
        hae_arvo = lambda i: arvot[i]
 
    rivit = {}
    for i, yhdistelma in enumerate(itertools.product(*koodit)):
        d = dict(zip(js["id"], yhdistelma))
        avain = (d[VAIHE], d[ALUE], d[KUUKAUSI], d[LUOKKA])
        if avain not in rivit:
            rivit[avain] = {
                "KUUKAUSI": d[KUUKAUSI].replace("M", "-") + "-01",
                "ALUE": d[ALUE],
                "VAIHE_KOODI": d[VAIHE],
                "VAIHE": nimet[VAIHE].get(d[VAIHE], ""),
                "LUOKKA_KOODI": d[LUOKKA],
                "LUOKKA": nimet[LUOKKA].get(d[LUOKKA], ""),
            }
        rivit[avain][MITTARIT[d[TIEDOT]]] = hae_arvo(i)  # None -> tyhjä
    return list(rivit.values())
 
 
def main():
    rivit = []
    for vaihe in VAIHEET:  # vaihe kerrallaan, jotta yksittäinen haku pysyy pienenä
        osa = riveiksi(hae(vaihe))
        if not osa:
            raise SystemExit(f"Vaihe {vaihe}: ei rivejä")
        print(f"Vaihe {vaihe}: {len(osa)} riviä")
        rivit += osa
        time.sleep(1)
 
    os.makedirs(os.path.dirname(TIEDOSTO), exist_ok=True)
    with open(TIEDOSTO, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rivit[0]))
        w.writeheader()
        w.writerows(rivit)
    print(f"Tallennettu {len(rivit)} riviä, viimeisin kuukausi "
          f"{max(r['KUUKAUSI'] for r in rivit)}")
 
 
if __name__ == "__main__":
    main()
 
