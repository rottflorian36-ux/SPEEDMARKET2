"""Client API Pappers — recherche d'entreprises récemment créées.

Documentation : https://www.pappers.fr/api/documentation
La clé est lue depuis la variable d'environnement ``PAPPERS_API_TOKEN`` ou
passée en paramètre.
"""

from __future__ import annotations

import os
import time
from datetime import date, timedelta

import requests

from .config import sector_for_ape

BASE_URL = "https://api.pappers.fr/v2"


class PappersError(RuntimeError):
    pass


def search_new_companies(
    ape_codes: list[str],
    created_since_days: int = 30,
    department: str | None = None,
    city: str | None = None,
    region: str | None = None,
    legal_form: str | None = None,
    max_results: int = 50,
    api_token: str | None = None,
) -> list[dict]:
    """Recherche des entreprises récentes et retourne des leads normalisés."""
    api_token = api_token or os.environ.get("PAPPERS_API_TOKEN", "")
    if not api_token:
        raise PappersError("Clé API Pappers manquante (PAPPERS_API_TOKEN).")

    since = (date.today() - timedelta(days=created_since_days)).isoformat()
    params: dict = {
        "api_token": api_token,
        "date_creation_min": since,
        "entreprise_cessee": "false",
        "par_page": min(max_results, 100),
        "page": 1,
    }
    if ape_codes:
        params["code_naf"] = ",".join(ape_codes)
    if department:
        params["departement"] = department
    if region:
        params["region"] = region
    if city:
        params["ville"] = city
    if legal_form:
        params["forme_juridique"] = legal_form

    leads: list[dict] = []
    while len(leads) < max_results:
        resp = requests.get(f"{BASE_URL}/recherche", params=params, timeout=30)
        if resp.status_code == 429:
            time.sleep(2)
            continue
        if resp.status_code != 200:
            raise PappersError(f"Erreur API Pappers {resp.status_code} : {resp.text[:300]}")
        payload = resp.json()
        results = payload.get("resultats", [])
        if not results:
            break
        for company in results:
            leads.append(_normalize(company))
            if len(leads) >= max_results:
                break
        total = payload.get("total", 0)
        if params["page"] * params["par_page"] >= total:
            break
        params["page"] += 1
        time.sleep(0.5)  # respect du rythme de l'API
    return leads


def _normalize(company: dict) -> dict:
    siege = company.get("siege") or {}
    dirigeants = company.get("dirigeants") or company.get("representants") or []
    director = ""
    if dirigeants:
        d = dirigeants[0] or {}
        director = (
            d.get("nom_complet")
            or " ".join(filter(None, [d.get("prenom"), d.get("nom")]))
            or d.get("denomination", "")
        ).strip()

    ape = (company.get("code_naf") or "").replace(".", "")
    postal = siege.get("code_postal") or ""
    address = ", ".join(
        filter(None, [siege.get("adresse_ligne_1"), siege.get("adresse_ligne_2")])
    )
    return {
        "siren": str(company.get("siren") or ""),
        "siret": siege.get("siret") or company.get("siret_siege") or "",
        "company_name": company.get("nom_entreprise") or company.get("denomination") or "",
        "legal_name": company.get("denomination") or company.get("nom_entreprise") or "",
        "trade_name": company.get("nom_commercial") or "",
        "creation_date": company.get("date_creation") or "",
        "ape_code": ape,
        "ape_label": company.get("libelle_code_naf") or "",
        "legal_form": company.get("forme_juridique") or "",
        "address": address,
        "city": siege.get("ville") or "",
        "postal_code": postal,
        "department": postal[:2] if postal else "",
        "region": siege.get("region") or "",
        "director_name": director,
        "sector": sector_for_ape(ape),
        "source": "pappers",
    }
