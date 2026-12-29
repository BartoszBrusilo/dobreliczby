#!/usr/bin/env python3
"""PKB per capita PPP — dane do kalkulatora /pkb/ (Dobre Liczby).

Główny szereg: Bank Światowy WDI NY.GDP.PCAP.PP.KD — PKB per capita PPP
w stałych dolarach międzynarodowych 2021 (bez inflacji, porównania w czasie).
Uzupełnienie poziomu bieżącego: Bank Światowy ceny bieżące
(NY.GDP.PCAP.PP.CD), IMF WEO PPPPC (bieżące dol. międzynarodowe, z prognozą),
Eurostat tec00114 (PPS, UE=100). OECD i CIA: wartości ręczne w stałych
tabeli źródeł (OECD Economic Surveys: Poland 2025; CIA World Factbook) —
brak stabilnego API, przegląd raz w roku.

Wynik: src/data/pkb.json. Walidacja: Polska ma dane, co najmniej 150 krajów,
najnowszy rok Polski >= 2023; przy porażce plik zostaje bez zmian.
"""
import json
import pathlib
import sys
import urllib.request
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "src" / "data" / "pkb.json"

# Polskie nazwy krajów (reszta: nazwa angielska z Banku Światowego).
PL_NAMES = {
    "POL": "Polska", "DEU": "Niemcy", "FRA": "Francja", "GBR": "Wielka Brytania",
    "ITA": "Włochy", "ESP": "Hiszpania", "CZE": "Czechy", "SVK": "Słowacja",
    "HUN": "Węgry", "AUT": "Austria", "CHE": "Szwajcaria", "NLD": "Holandia",
    "BEL": "Belgia", "LUX": "Luksemburg", "IRL": "Irlandia", "DNK": "Dania",
    "SWE": "Szwecja", "NOR": "Norwegia", "FIN": "Finlandia", "ISL": "Islandia",
    "PRT": "Portugalia", "GRC": "Grecja", "HRV": "Chorwacja", "SVN": "Słowenia",
    "EST": "Estonia", "LVA": "Łotwa", "LTU": "Litwa", "ROU": "Rumunia",
    "BGR": "Bułgaria", "MLT": "Malta", "CYP": "Cypr", "UKR": "Ukraina",
    "BLR": "Białoruś", "RUS": "Rosja", "TUR": "Turcja", "USA": "Stany Zjednoczone",
    "CAN": "Kanada", "MEX": "Meksyk", "BRA": "Brazylia", "ARG": "Argentyna",
    "CHL": "Chile", "COL": "Kolumbia", "PER": "Peru", "JPN": "Japonia",
    "KOR": "Korea Południowa", "CHN": "Chiny", "IND": "Indie", "IDN": "Indonezja",
    "THA": "Tajlandia", "VNM": "Wietnam", "MYS": "Malezja", "SGP": "Singapur",
    "AUS": "Australia", "NZL": "Nowa Zelandia", "ISR": "Izrael",
    "SAU": "Arabia Saudyjska", "ARE": "Zjednoczone Emiraty Arabskie",
    "QAT": "Katar", "KWT": "Kuwejt", "ZAF": "Republika Południowej Afryki",
    "EGY": "Egipt", "NGA": "Nigeria", "KEN": "Kenia", "MAR": "Maroko",
    "DZA": "Algieria", "IRN": "Iran", "IRQ": "Irak", "PAK": "Pakistan",
    "BGD": "Bangladesz", "PHL": "Filipiny", "SRB": "Serbia", "BIH": "Bośnia i Hercegowina",
    "MNE": "Czarnogóra", "MKD": "Macedonia Północna", "ALB": "Albania",
    "MDA": "Mołdawia", "GEO": "Gruzja", "ARM": "Armenia", "AZE": "Azerbejdżan",
    "KAZ": "Kazachstan", "UZB": "Uzbekistan",
    "GTM": "Gwatemala",
    "TUN": "Tunezja",
    "NRU": "Nauru",
    "SLV": "Salwador",
    "GNQ": "Gwinea Równikowa",
    "FJI": "Fidżi",
    "JAM": "Jamajka",
    "BOL": "Boliwia",
    "ECU": "Ekwador",
    "LKA": "Sri Lanka",
    "LBY": "Libia",
    "JOR": "Jordania",
    "CPV": "Republika Zielonego Przylądka",
    "BLZ": "Belize",
    "CRI": "Kostaryka",
    "PAN": "Panama",
    "DOM": "Dominikana",
    "PRY": "Paragwaj",
    "URY": "Urugwaj",
    "VEN": "Wenezuela",
    "CUB": "Kuba",
    "HTI": "Haiti",
    "HND": "Honduras",
    "NIC": "Nikaragua",
    "GUY": "Gujana",
    "SUR": "Surinam",
    "TTO": "Trynidad i Tobago",
    "BHS": "Bahamy",
    "BRB": "Barbados",
    "ATG": "Antigua i Barbuda",
    "DMA": "Dominika",
    "GRD": "Grenada",
    "KNA": "Saint Kitts i Nevis",
    "LCA": "Saint Lucia",
    "VCT": "Saint Vincent i Grenadyny",
    "ABW": "Aruba",
    "CUW": "Curaçao",
    "SYR": "Syria",
    "YEM": "Jemen",
    "LBN": "Liban",
    "AFG": "Afganistan",
    "NPL": "Nepal",
    "BTN": "Bhutan",
    "MDV": "Malediwy",
    "KHM": "Kambodża",
    "LAO": "Laos",
    "MMR": "Mjanma",
    "MNG": "Mongolia",
    "PRK": "Korea Północna",
    "BRN": "Brunei",
    "TLS": "Timor Wschodni",
    "PNG": "Papua-Nowa Gwinea",
    "SLB": "Wyspy Salomona",
    "VUT": "Vanuatu",
    "WSM": "Samoa",
    "TON": "Tonga",
    "KIR": "Kiribati",
    "FSM": "Mikronezja",
    "MHL": "Wyspy Marshalla",
    "PLW": "Palau",
    "TUV": "Tuvalu",
    "ETH": "Etiopia",
    "GHA": "Ghana",
    "CIV": "Wybrzeże Kości Słoniowej",
    "CMR": "Kamerun",
    "AGO": "Angola",
    "ZMB": "Zambia",
    "ZWE": "Zimbabwe",
    "MOZ": "Mozambik",
    "MDG": "Madagaskar",
    "TZA": "Tanzania",
    "UGA": "Uganda",
    "RWA": "Rwanda",
    "SEN": "Senegal",
    "MLI": "Mali",
    "BFA": "Burkina Faso",
    "NER": "Niger",
    "TCD": "Czad",
    "SDN": "Sudan",
    "SSD": "Sudan Południowy",
    "SOM": "Somalia",
    "ERI": "Erytrea",
    "DJI": "Dżibuti",
    "MRT": "Mauretania",
    "GIN": "Gwinea",
    "GNB": "Gwinea Bissau",
    "SLE": "Sierra Leone",
    "LBR": "Liberia",
    "TGO": "Togo",
    "BEN": "Benin",
    "GAB": "Gabon",
    "COG": "Kongo",
    "COD": "Demokratyczna Republika Konga",
    "CAF": "Republika Środkowoafrykańska",
    "BWA": "Botswana",
    "LSO": "Lesotho",
    "SWZ": "Eswatini",
    "MWI": "Malawi",
    "MUS": "Mauritius",
    "SYC": "Seszele",
    "COM": "Komory",
    "STP": "Wyspy Świętego Tomasza i Książęca",
    "TJK": "Tadżykistan",
    "KGZ": "Kirgistan",
    "TKM": "Turkmenistan",
    "OMN": "Oman",
    "BHR": "Bahrajn",
    "PSE": "Palestyna",
    "AND": "Andora",
    "LIE": "Liechtenstein",
    "MCO": "Monako",
    "SMR": "San Marino",
}


def fetch_json(url):
    import subprocess
    import time
    last = None
    for attempt in range(4):
        try:
            out = subprocess.run(
                ["curl", "-sfL", "--max-time", "60", "-A", "dobreliczby.pl data updater", url],
                capture_output=True, text=True, timeout=70)
            if out.returncode != 0:
                raise RuntimeError(f"curl {out.returncode}: {out.stderr[:200]}")
            return json.loads(out.stdout)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (attempt + 1))
    raise last


def wb_series(indicator, codes):
    """Pobiera szereg partiami krajów — jedno zapytanie country/all bywa
    odrzucane/timeoutowane przez API Banku Światowego."""
    series, names, updated = {}, {}, None
    codes = sorted(codes)
    for i in range(0, len(codes), 40):
        batch = ";".join(codes[i:i + 40])
        url = (f"https://api.worldbank.org/v2/country/{batch}/indicator/{indicator}"
               f"?date=1990:2030&per_page=5000&format=json")
        meta, rows = fetch_json(url)
        updated = meta.get("lastupdated")
        for r in rows or []:
            if r.get("value") is None or not r.get("countryiso3code"):
                continue
            code = r["countryiso3code"]
            series.setdefault(code, {})[int(r["date"])] = round(r["value"])
            names[code] = r["country"]["value"]
    return series, names, updated


def wb_countries():
    """Kody prawdziwych krajów (bez agregatów regionalnych/dochodowych)."""
    _, rows = fetch_json("https://api.worldbank.org/v2/country/all?per_page=400&format=json")
    return {r["id"] for r in rows if r["region"]["id"] != "NA"}


def imf_poland():
    d = fetch_json("https://www.imf.org/external/datamapper/api/v1/PPPPC/POL")
    s = d["values"]["PPPPC"]["POL"]
    return {int(y): round(v) for y, v in s.items() if int(y) >= 2015}


def eurostat_pps():
    url = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/tec00114"
           "?format=JSON&lang=EN&geo=PL&geo=DE&geo=CZ&geo=ES&geo=IT&geo=FR&geo=EU27_2020")
    d = fetch_json(url)
    dims, sizes = d["id"], d["size"]
    out = {}
    geos = d["dimension"]["geo"]["category"]["index"]
    times = d["dimension"]["time"]["category"]["index"]
    for geo, gi in geos.items():
        out[geo] = {}
        for t, ti in times.items():
            pos = [gi if x == "geo" else ti if x == "time" else 0 for x in dims]
            flat = 0
            for p, s in zip(pos, sizes):
                flat = flat * s + p
            v = d["value"].get(str(flat))
            if v is not None:
                out[geo][int(t)] = v
    return out


def main():
    countries = wb_countries()
    const, names, wb_updated = wb_series("NY.GDP.PCAP.PP.KD", countries)
    current, _, _ = wb_series("NY.GDP.PCAP.PP.CD", {"POL"})
    const = {c: s for c, s in const.items() if c in countries and len(s) >= 10}
    pol = const.get("POL", {})
    if not pol or max(pol) < 2023 or len(const) < 150:
        print("Walidacja nie przeszła — plik bez zmian", file=sys.stderr)
        return 1
    latest = max(pol)
    data = {
        "updated": date.today().isoformat(),
        "wbLastUpdated": wb_updated,
        "unit": "stałe dolary międzynarodowe 2021, PPP",
        "polandLatestYear": latest,
        "polandLatest": pol[latest],
        "countries": [
            {"code": c, "name": PL_NAMES.get(c, names.get(c, c)),
             "series": {str(y): v for y, v in sorted(s.items())}}
            for c, s in sorted(const.items())
        ],
        "sources": {
            "worldBankConstant": {"label": "Bank Światowy (stałe dol. międzynarodowe 2021)",
                                  "year": latest, "poland": pol[latest]},
            "worldBankCurrent": {"label": "Bank Światowy (bieżące dol. międzynarodowe)",
                                 "year": max(current["POL"]), "poland": current["POL"][max(current["POL"])]},
        },
    }
    try:
        imf = imf_poland()
        data["sources"]["imf"] = {
            "label": "IMF WEO PPPPC (bieżące dol. międzynarodowe, z prognozą)",
            "series": {str(y): v for y, v in sorted(imf.items())},
        }
    except Exception as e:  # noqa: BLE001
        print(f"IMF pominięty: {e}", file=sys.stderr)
    try:
        data["sources"]["eurostat"] = {
            "label": "Eurostat tec00114 (PPS, UE = 100)",
            "pps": {g: {str(y): v for y, v in sorted(s.items())}
                    for g, s in eurostat_pps().items()},
        }
    except Exception as e:  # noqa: BLE001
        print(f"Eurostat pominięty: {e}", file=sys.stderr)
    # OECD i CIA — brak stabilnego API; wartości ręczne, przegląd raz w roku.
    data["sources"]["oecd"] = {
        "label": "OECD Economic Surveys: Poland 2025 (tys. USD PPP)",
        "year": 2023, "poland": 46600, "oecdAverage": 59000,
    }
    data["sources"]["cia"] = {
        "label": "CIA World Factbook (realne PKB per capita, dolary 2021)",
        "year": 2024, "poland": 45100,
    }
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(OUT)
    print(f"OK: {len(const)} krajów, Polska {latest} = {pol[latest]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
