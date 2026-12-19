#!/usr/bin/env python3
"""Sammelt Wetterprognosen und Messwerte und schreibt data/daten.json.

python sammeln.py             Prognosen (einmal pro Tag und Anbieter) + Messwerte
python sammeln.py messwerte   nur Messwerte
Braucht nur die Python-Standardbibliothek (ab 3.9).
"""
import base64, csv, datetime as dt, io, json, os, sys, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

ZH = ZoneInfo("Europe/Zurich")
DATEI = Path(__file__).parent / "data" / "daten.json"
TAGE_MAX = 7
BEHALTEN = 400
GEO = "https://data.geo.admin.ch/"
LOKAL = "ch.meteoschweiz.ogd-local-forecasting"

DWD_KL = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/recent/"

# Jede Seite des Dashboards zeigt ihre eigenen Orte.
SEITEN = {"schweiz": "Zürich und Greifensee", "muenster": "Münster"}

# Zürich: Koordinaten der Messstation, damit Prognose und Messung denselben Punkt meinen.
# Greifensee hat keine eigene Station. Pfäffikon ZH liegt am nächsten, aber 97 m höher:
# die gemessene Temperatur wird mit 0,65 Grad pro 100 m umgerechnet.
# Münster: die einzige aktive DWD-Klimastation in der Nähe ist der Flughafen Münster/Osnabrück
# in Greven, rund 20 km nördlich und etwa gleich hoch. Prognosen gelten für die Stadtmitte.
# ohne: Anbieter, die für diesen Ort nicht abgefragt werden. ICON-CH rechnet nur für den Alpenraum,
# Harmonie (KNMI) nur für die Niederlande und ihre Nachbargebiete.
ORTE = {
    "zuerich": dict(name="Zürich", seite="schweiz", lat=47.3810, lon=8.5672, hoehe=556, station="SMA",
                    station_name="Zürich/Fluntern", messquelle="MeteoSchweiz", korrektur=0.0,
                    punkt=("station", "SMA", ""), ohne=("dwd", "om_knmi")),
    "greifensee": dict(name="Greifensee", seite="schweiz", lat=47.3667, lon=8.6790, hoehe=440, station="PFA",
                       station_name="Pfäffikon ZH", messquelle="MeteoSchweiz", korrektur=0.6,
                       punkt=("plz", "8606", "Greifensee"),
                       # SRF Freemium erlaubt pro App nur einen Ort, und der ist mit Zürich belegt.
                       ohne=("srf", "dwd", "om_knmi")),
    "muenster": dict(name="Münster", seite="muenster", lat=51.9607, lon=7.6261, hoehe=60, station="01766",
                     station_name="Münster/Osnabrück (Flughafen Greven)", messquelle="Deutscher Wetterdienst", korrektur=0.0,
                     hinweis="Die Station liegt rund 20 km nördlich der Stadt. Schauer können dort anders ausfallen.",
                     ohne=("meteoschweiz", "srf", "om_iconch")),
}


def hole(url, kopf=None, daten=None):
    repo = os.environ.get("GITHUB_REPOSITORY", "lokal")
    k = {"User-Agent": f"wetter-vergleich/1.0 https://github.com/{repo}", **(kopf or {})}
    with urllib.request.urlopen(urllib.request.Request(url, data=daten, headers=k), timeout=90) as r:
        return r.read()


def hole_json(url, kopf=None, daten=None):
    return json.loads(hole(url, kopf, daten))


def schluessel(name):
    wert = os.environ.get(name, "").strip()
    if not wert:
        raise LookupError("Schlüssel fehlt")
    return wert


def zahl(x):
    if isinstance(x, dict):
        x = next((x[k] for k in ("value", "avg", "sum", "max", "min") if x.get(k) is not None), None)
    return None if x in (None, "") else round(float(x), 1)


def eintrag(tmax, tmin, mm, prob=None):
    return [zahl(tmax), zahl(tmin), zahl(mm), zahl(prob)]


# ---------- Anbieter: jede Funktion liefert {"JJJJ-MM-TT": [max, min, mm, wahrscheinlichkeit]} ----------
_zwischen = {}


def ms_werte():
    """MeteoSchweiz: neuester Lauf, einmal laden, für alle Orte verwenden."""
    if _zwischen:
        return _zwischen
    punkte = list(csv.DictReader(io.StringIO(
        hole(f"{GEO}{LOKAL}/ogd-local-forecasting_meta_point.csv").decode("latin-1")), delimiter=";"))
    ids = {}
    for oid, o in ORTE.items():
        if "punkt" not in o:
            continue
        art, wert, name = o["punkt"]
        if art == "station":
            t = [p for p in punkte if p["station_abbr"] == wert and p["point_type_id"] == "1"]
        else:
            t = [p for p in punkte if p["postal_code"].startswith(wert)]
            t = [p for p in t if name.lower() in p["point_name"].lower()] or t
        if t:
            ids[(t[0]["point_id"], t[0]["point_type_id"])] = oid
    heute = dt.datetime.now(dt.timezone.utc).date()
    assets = {}
    for tag in (heute, heute - dt.timedelta(days=1)):
        try:
            assets = hole_json(f"{GEO}api/stac/v1/collections/{LOKAL}/items/{tag:%Y%m%d}-ch")["assets"]
        except urllib.error.HTTPError:
            continue
        if assets:
            break
    erg = {oid: {} for oid in ORTE}
    for i, par in enumerate(("tre200px", "tre200pn", "rka150p0")):
        namen = sorted(k for k in assets if k.endswith(f".{par}.csv"))
        if not namen:
            raise RuntimeError(f"Datei {par} nicht gefunden")
        for z in csv.DictReader(io.StringIO(hole(assets[namen[-1]]["href"]).decode("latin-1")), delimiter=";"):
            oid = ids.get((z["point_id"], z["point_type_id"]))
            if oid:
                d = z["Date"]
                erg[oid].setdefault(f"{d[:4]}-{d[4:6]}-{d[6:8]}", [None] * 4)[i] = zahl(z[par])
    _zwischen.update(erg)
    return erg


def meteoschweiz(oid, o):
    return ms_werte()[oid]


def srf(oid, o):
    cred = base64.b64encode(f"{schluessel('SRF_KEY')}:{schluessel('SRF_SECRET')}".encode()).decode()
    tok = hole_json("https://api.srgssr.ch/oauth/v1/accesstoken?grant_type=client_credentials",
                    {"Authorization": f"Basic {cred}"}, b"")["access_token"]
    k = {"Authorization": f"Bearer {tok}"}
    basis = "https://api.srgssr.ch/srf-meteo/v2"
    orte = hole_json(f"{basis}/geolocations?latitude={o['lat']}&longitude={o['lon']}", k)
    f = hole_json(f"{basis}/forecastpoint/{urllib.parse.quote(orte[0]['id'], safe=',')}", k)
    return {d["date_time"][:10]: eintrag(d["TX_C"], d["TN_C"], d["RRR_MM"], d.get("PROBPCP_PERCENT"))
            for d in f["days"]}


def meteoblue(oid, o):
    d = hole_json("https://my.meteoblue.com/packages/basic-day?" + urllib.parse.urlencode(dict(
        lat=o["lat"], lon=o["lon"], asl=o["hoehe"], tz="Europe/Zurich", format="json",
        apikey=schluessel("METEOBLUE_KEY"))))["data_day"]
    return {t[:10]: eintrag(*w) for t, *w in zip(d["time"], d["temperature_max"], d["temperature_min"],
                                              d["precipitation"], d["precipitation_probability"])}


def aus_schritten(schritte):
    """(Beginn, Stunden, max, min, mm, prob) zu Tageswerten nach Schweizer Zeit; nur fast volle Tage.
    Für Münster gilt dieselbe Zeitzone (MEZ/MESZ)."""
    tage = {}
    for t, h, hi, lo, mm, p in schritte:
        tag = (t + dt.timedelta(hours=h / 2)).astimezone(ZH).date().isoformat()
        e = tage.setdefault(tag, [0, [], [], 0.0, []])
        e[0] += h; e[1].append(hi); e[2].append(lo); e[3] += mm
        if p is not None:
            e[4].append(p)
    return {t: eintrag(max(e[1]), min(e[2]), e[3], max(e[4]) if e[4] else None)
            for t, e in tage.items() if e[0] >= 20}


def yr(oid, o):
    reihe = hole_json("https://api.met.no/weatherapi/locationforecast/2.0/complete?"
                      f"lat={o['lat']}&lon={o['lon']}&altitude={o['hoehe']}")["properties"]["timeseries"]
    aus, bis = [], None
    for e in reihe:
        t = dt.datetime.fromisoformat(e["time"].replace("Z", "+00:00"))
        if bis and t < bis:
            continue
        ist = e["data"]["instant"]["details"]["air_temperature"]
        for h in (1, 6):
            n = e["data"].get(f"next_{h}_hours")
            if n:
                x = n["details"]
                aus.append((t, h, x.get("air_temperature_max", ist), x.get("air_temperature_min", ist),
                            x.get("precipitation_amount", 0), x.get("probability_of_precipitation")))
                bis = t + dt.timedelta(hours=h)
                break
    return aus_schritten(aus)


def openweather(oid, o):
    f = hole_json("https://api.openweathermap.org/data/2.5/forecast?" + urllib.parse.urlencode(dict(
        lat=o["lat"], lon=o["lon"], units="metric", appid=schluessel("OPENWEATHER_KEY"))))
    # Regenmenge gilt für die 3 Stunden vor dem Zeitstempel
    return aus_schritten([(dt.datetime.fromtimestamp(x["dt"], dt.timezone.utc) - dt.timedelta(hours=3), 3,
                           x["main"]["temp_max"], x["main"]["temp_min"],
                           x.get("rain", {}).get("3h", 0) + x.get("snow", {}).get("3h", 0),
                           x.get("pop", 0) * 100) for x in f["list"]])


def weatherapi(oid, o):
    f = hole_json("https://api.weatherapi.com/v1/forecast.json?" + urllib.parse.urlencode(dict(
        key=schluessel("WEATHERAPI_KEY"), q=f"{o['lat']},{o['lon']}", days=3)))
    return {d["date"]: eintrag(d["day"]["maxtemp_c"], d["day"]["mintemp_c"], d["day"]["totalprecip_mm"],
                               max(d["day"].get("daily_chance_of_rain", 0), d["day"].get("daily_chance_of_snow", 0)))
            for d in f["forecast"]["forecastday"]}


def visualcrossing(oid, o):
    f = hole_json("https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/"
                  f"{o['lat']},{o['lon']}/next7days?unitGroup=metric&include=days&key={schluessel('VISUALCROSSING_KEY')}")
    return {d["datetime"]: eintrag(d["tempmax"], d["tempmin"], d.get("precip") or 0, d.get("precipprob"))
            for d in f["days"]}


def dwd(oid, o):
    """Deutscher Wetterdienst (MOSMIX) über Bright Sky, ohne Schlüssel. Stundenwerte;
    der Niederschlag gilt für die Stunde vor dem Zeitstempel."""
    heute = dt.datetime.now(ZH).date()
    reihe = hole_json("https://api.brightsky.dev/weather?" + urllib.parse.urlencode(dict(
        lat=o["lat"], lon=o["lon"], date=heute.isoformat(),
        last_date=(heute + dt.timedelta(days=TAGE_MAX + 1)).isoformat(), tz="Europe/Berlin")))["weather"]
    return aus_schritten([(dt.datetime.fromisoformat(x["timestamp"]) - dt.timedelta(hours=1), 1,
                           x["temperature"], x["temperature"], x["precipitation"] or 0,
                           x.get("precipitation_probability"))
                          for x in reihe if x.get("temperature") is not None])


# Einzelne Wettermodelle über Open-Meteo, ohne Schlüssel (nicht kommerziell): (id, Open-Meteo-Name, Anzeige).
# Die "seamless"-Varianten nehmen nahe Tage aus dem feinen Regionalmodell desselben Wetterdienstes.
# Harmonie NL rechnet nur rund 2,5 Tage; knmi_seamless würde danach mit einem fremden Modell auffüllen.
OM_MODELLE = [("om_icon", "icon_seamless", "ICON (DWD)"),
              ("om_iconch", "meteoswiss_icon_seamless", "ICON-CH (MeteoSchweiz)"),
              ("om_ecmwf", "ecmwf_ifs025", "ECMWF IFS"),
              ("om_gfs", "gfs_seamless", "GFS (NOAA, USA)"),
              ("om_ukmo", "ukmo_seamless", "UKMO (Met Office)"),
              ("om_meteofrance", "meteofrance_seamless", "ARPEGE/AROME (Météo-France)"),
              ("om_knmi", "knmi_harmonie_arome_netherlands", "Harmonie NL (KNMI)")]
_om = {}


def om_werte(oid, o):
    """Alle Modelle in einer Abfrage pro Ort; Ergebnis je Modell zwischengespeichert."""
    if oid not in _om:
        felder = ("temperature_2m_max", "temperature_2m_min", "precipitation_sum", "precipitation_probability_max")
        d = hole_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(dict(
            latitude=o["lat"], longitude=o["lon"], elevation=o["hoehe"], timezone="Europe/Zurich",
            forecast_days=TAGE_MAX + 1, models=",".join(m for _, m, _ in OM_MODELLE),
            daily=",".join(felder))))["daily"]
        _om[oid] = {m: {t: eintrag(*(d.get(f"{f}_{m}", [None] * len(d["time"]))[i] for f in felder))
                        for i, t in enumerate(d["time"])}
                    for _, m, _ in OM_MODELLE}
    return _om[oid]


def om_anbieter(modell):
    return lambda oid, o: om_werte(oid, o)[modell]


ANBIETER = [("meteoschweiz", "MeteoSchweiz", meteoschweiz), ("dwd", "DWD", dwd), ("srf", "SRF Meteo", srf),
            ("meteoblue", "meteoblue", meteoblue), ("yr", "Yr", yr),
            ("openweather", "OpenWeather", openweather), ("weatherapi", "WeatherAPI.com", weatherapi),
            ("visualcrossing", "Visual Crossing", visualcrossing)] + \
           [(i, name, om_anbieter(m)) for i, m, name in OM_MODELLE]
QUELLE = {"yr": "MET Norway (Yr)", "dwd": "Deutscher Wetterdienst (Prognose über Bright Sky)",
          **{i: "Open-Meteo.com (CC BY 4.0)" for i, _, _ in OM_MODELLE}}


def messwerte(o):
    return dwd_messwerte(o) if o["messquelle"] == "Deutscher Wetterdienst" else ms_messwerte(o)


def dwd_messwerte(o):
    """Tageswerte der DWD-Klimastation: TXK Hoch, TNK Tief, RSK Niederschlag; -999 = fehlt."""
    with zipfile.ZipFile(io.BytesIO(hole(f"{DWD_KL}tageswerte_KL_{o['station']}_akt.zip"))) as z:
        name = next(n for n in z.namelist() if n.startswith("produkt_klima_tag"))
        text = z.read(name).decode("latin-1")
    aus = {}
    for z in csv.DictReader(io.StringIO(text), delimiter=";"):
        z = {k.strip(): v.strip() for k, v in z.items() if k}
        w = [None if z[k] == "-999" else zahl(z[k]) for k in ("TXK", "TNK", "RSK")]
        if None in w:
            continue
        d = z["MESS_DATUM"]
        aus[f"{d[:4]}-{d[4:6]}-{d[6:8]}"] = [round(w[0] + o["korrektur"], 1), round(w[1] + o["korrektur"], 1), w[2]]
    return aus


def ms_messwerte(o):
    s = o["station"].lower()
    aus = {}
    for z in csv.DictReader(io.StringIO(
            hole(f"{GEO}ch.meteoschweiz.ogd-smn/{s}/ogd-smn_{s}_d_recent.csv").decode("cp1252")), delimiter=";"):
        w = [zahl(z["tre200dx"]), zahl(z["tre200dn"]), zahl(z["rka150d0"])]
        if None in w:
            continue
        tag = dt.datetime.strptime(z["reference_timestamp"][:10], "%d.%m.%Y").date().isoformat()
        aus[tag] = [round(w[0] + o["korrektur"], 1), round(w[1] + o["korrektur"], 1), w[2]]
    return aus


def fehlertext(e):
    # Nie die Adresse ausgeben: sie kann einen Schlüssel enthalten.
    if isinstance(e, LookupError) and e.args and e.args[0] == "Schlüssel fehlt":
        return "Schlüssel fehlt"
    if isinstance(e, urllib.error.HTTPError):
        return f"Antwort {e.code}"
    return f"Fehler ({type(e).__name__})"


def main():
    nur_mess = "messwerte" in sys.argv[1:]
    db = json.loads(DATEI.read_text("utf-8")) if DATEI.exists() else {}
    if db.get("demo"):
        db = {}
    db["anbieter"] = [{"id": i, "name": n, "quelle": QUELLE.get(i, n)} for i, n, _ in ANBIETER]
    db["seiten"] = SEITEN
    orte, status = db.setdefault("orte", {}), db.setdefault("status", {})
    for pid in [p for p in status if p not in {a["id"] for a in db["anbieter"]}]:
        del status[pid]
    heute = dt.datetime.now(ZH).date()
    grenze = (heute - dt.timedelta(days=BEHALTEN)).isoformat()
    ok = 0
    for oid, o in ORTE.items():
        e = orte.setdefault(oid, {"prognosen": {}, "messwerte": {}})
        e.update(name=o["name"], seite=o["seite"], station=o["station_name"], messquelle=o["messquelle"],
                 korrektur=o["korrektur"], hinweis=o.get("hinweis", ""))
        try:
            e["messwerte"].update(messwerte(o)); ok += 1
        except Exception as x:
            print(f"Messwerte {o['name']}: {fehlertext(x)}")
        if not nur_mess:
            tag = e["prognosen"].setdefault(heute.isoformat(), {})
            for pid, name, fn in ANBIETER:
                if pid in o.get("ohne", ()):
                    status.get(pid, {}).pop(oid, None)
                    continue
                if pid in tag:
                    continue
                try:
                    roh = fn(oid, o)
                    neu = {}
                    for d, w in roh.items():
                        v = (dt.date.fromisoformat(d) - heute).days
                        if 0 <= v <= TAGE_MAX and None not in w[:3]:
                            neu[str(v)] = w
                    if not neu:
                        raise ValueError("leer")
                    tag[pid] = neu; ok += 1
                    meldung = "ok"
                except Exception as x:
                    meldung = fehlertext(x)
                status.setdefault(pid, {})[oid] = meldung
                print(f"{name} {o['name']}: {meldung}")
            if not tag:
                del e["prognosen"][heute.isoformat()]
        for teil in ("prognosen", "messwerte"):
            e[teil] = {k: v for k, v in sorted(e[teil].items()) if k >= grenze}
    if not ok:
        sys.exit("Keine Quelle erreichbar, Daten bleiben unverändert.")
    db["stand"] = dt.datetime.now(ZH).isoformat(timespec="minutes")
    DATEI.parent.mkdir(exist_ok=True)
    DATEI.write_text(json.dumps(db, ensure_ascii=False, separators=(",", ":")), "utf-8")


if __name__ == "__main__":
    main()
