"""Client API Sirene / INSEE — recherche d'établissements récemment créés.

Utilise le portail API INSEE (https://portail-api.insee.fr) : l'authentification
se fait par clé API dans le header ``X-INSEE-Api-Key-Integration``.

La clé est lue depuis la variable d'environnement ``INSEE_API_KEY`` ou passée
en paramètre.
"""

from __future__ import annotations

import os
import time
from datetime import date, timedelta

import requests

from .config import legal_form_label, sector_for_ape

BASE_URL = "https://api.insee.fr/api-sirene/3.11"


class SireneError(RuntimeError):
    pass


def _ape_to_insee(ape_code: str) -> str:
    """5610A -> 56.10A (format attendu par l'API Sirene)."""
    code = ape_code.replace(".", "").upper().strip()
    if len(code) >= 4:
        return f"{code[:2]}.{code[2:]}"
    return code


def build_query(
    ape_codes: list[str],
    created_since_days: int = 30,
    postal_prefix: str | None = None,
    city: str | None = None,
) -> str:
    """Construit la requête Lucene pour /siret."""
    since = (date.today() - timedelta(days=created_since_days)).isoformat()
    parts = [f"dateCreationEtablissement:[{since} TO *]"]
    if ape_codes:
        ape_query = " OR ".join(
            f'periode(activitePrincipaleEtablissement:"{_ape_to_insee(c)}")' for c in ape_codes
        )
        parts.append(f"({ape_query})")
    if postal_prefix:
        parts.append(f"codePostalEtablissement:{postal_prefix.strip()}*")
    if city:
        parts.append(f'libelleCommuneEtablissement:"{city.strip().upper()}"')
    # établissements actifs uniquement
    parts.append('periode(etatAdministratifEtablissement:"A")')
    return " AND ".join(parts)


def search_new_companies(
    ape_codes: list[str],
    created_since_days: int = 30,
    postal_prefix: str | None = None,
    city: str | None = None,
    max_results: int = 50,
    api_key: str | None = None,
) -> list[dict]:
    """Recherche des établissements récents et retourne des leads normalisés."""
    api_key = api_key or os.environ.get("INSEE_API_KEY", "")
    if not api_key:
        raise SireneError("Clé API INSEE manquante (INSEE_API_KEY).")

    headers = {"X-INSEE-Api-Key-Integration": api_key, "Accept": "application/json"}
    query = build_query(ape_codes, created_since_days, postal_prefix, city)

    leads: list[dict] = []
    cursor = "*"
    per_page = min(max_results, 100)
    while len(leads) < max_results:
        params = {"q": query, "nombre": per_page, "curseur": cursor}
        resp = requests.get(f"{BASE_URL}/siret", headers=headers, params=params, timeout=30)
        if resp.status_code == 404:
            break  # aucun résultat
        if resp.status_code == 429:
            time.sleep(2)
            continue
        if resp.status_code != 200:
            raise SireneError(f"Erreur API Sirene {resp.status_code} : {resp.text[:300]}")
        payload = resp.json()
        etabs = payload.get("etablissements", [])
        if not etabs:
            break
        for etab in etabs:
            leads.append(_normalize(etab))
            if len(leads) >= max_results:
                break
        header = payload.get("header", {})
        next_cursor = header.get("curseurSuivant")
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
        time.sleep(0.5)  # respect du rythme de l'API
    return leads


def _normalize(etab: dict) -> dict:
    ul = etab.get("uniteLegale", {}) or {}
    adr = etab.get("adresseEtablissement", {}) or {}
    periods = etab.get("periodesEtablissement") or []
    current = periods[0] if periods else {}

    denomination = (
        ul.get("denominationUniteLegale")
        or ul.get("denominationUsuelle1UniteLegale")
        or " ".join(filter(None, [ul.get("prenom1UniteLegale"), ul.get("nomUniteLegale")]))
    )
    director = ""
    if ul.get("nomUniteLegale"):
        director = " ".join(filter(None, [ul.get("prenom1UniteLegale"), ul.get("nomUniteLegale")])).strip()

    ape = (current.get("activitePrincipaleEtablissement")
           or ul.get("activitePrincipaleUniteLegale") or "").replace(".", "")
    postal = adr.get("codePostalEtablissement") or ""
    address = " ".join(
        filter(
            None,
            [
                adr.get("numeroVoieEtablissement"),
                adr.get("typeVoieEtablissement"),
                adr.get("libelleVoieEtablissement"),
            ],
        )
    )
    return {
        "siren": etab.get("siren"),
        "siret": etab.get("siret"),
        "company_name": (denomination or "").strip(),
        "legal_name": (denomination or "").strip(),
        "trade_name": current.get("enseigne1Etablissement") or "",
        "creation_date": etab.get("dateCreationEtablissement"),
        "ape_code": ape,
        "ape_label": "",
        "legal_form": legal_form_label(ul.get("categorieJuridiqueUniteLegale")),
        "address": address,
        "city": adr.get("libelleCommuneEtablissement") or "",
        "postal_code": postal,
        "department": postal[:2] if postal else "",
        "region": "",
        "director_name": director,
        "sector": sector_for_ape(ape),
        "source": "sirene",
    }
