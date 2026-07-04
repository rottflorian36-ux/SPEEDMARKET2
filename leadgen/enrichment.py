"""Enquête commerciale IA sur chaque lead : contacts, audit digital, bons/mauvais
points, opportunités et messages personnalisés.

Utilise l'API Anthropic avec l'outil de recherche web côté serveur
(``web_search_20260209``). La clé est lue depuis ``ANTHROPIC_API_KEY``.

Règle absolue transmise au modèle : ne JAMAIS inventer un email, un téléphone
ou une information. Chaque contact doit avoir une source et une URL.
"""

from __future__ import annotations

import json
import os
import re

from .config import SECTORS, offers_for_sector

DEFAULT_MODEL = "claude-opus-4-8"
MAX_WEB_SEARCHES = 8

ENRICHMENT_SYSTEM = """Tu es un enquêteur commercial B2B pour une agence web française
(sites internet, visuels, menus digitaux, systèmes de réservation, formulaires de devis,
automatisations IA, CRM simples).

Ta mission : enquêter sur une entreprise française récemment créée pour préparer une
prospection personnalisée.

RÈGLES ABSOLUES :
1. N'invente JAMAIS un email, un numéro de téléphone, un site ou une information.
2. Chaque contact trouvé doit avoir : la source (nom du site), l'URL exacte de la source,
   et un score de fiabilité de 0 à 100.
3. Si tu n'es pas sûr qu'une information concerne bien CETTE entreprise (même nom,
   même ville, même activité), baisse le score de fiabilité ou ne l'inclus pas.
4. Distingue : données sûres (vues sur une source officielle), données probables,
   données à vérifier.
5. Si aucun contact direct n'est trouvé, indique-le clairement et propose le meilleur
   moyen alternatif (courrier postal, formulaire plateforme, LinkedIn du dirigeant,
   recherche manuelle).

Fais plusieurs recherches web ciblées (nom + ville, nom + téléphone, nom + Instagram,
nom du dirigeant, SIREN, etc.) puis réponds UNIQUEMENT avec un objet JSON valide,
sans texte avant ni après, respectant exactement cette structure :

{
  "contacts": [
    {"type": "email|telephone|site_web|formulaire|instagram|facebook|linkedin|google_business|pagesjaunes|plateforme|autre",
     "value": "...", "source_name": "...", "source_url": "...", "reliability_score": 0}
  ],
  "contact_status": "trouvé" ou "introuvable",
  "alternative_contact": "..." (si introuvable, sinon null),
  "audit": {
    "has_website": true/false,
    "website_url": "..." ou null,
    "website_quality_score": 0-100 ou null,
    "has_google_business": true/false,
    "google_rating": 4.5 ou null,
    "google_reviews_count": 12 ou null,
    "has_instagram": true/false,
    "has_facebook": true/false,
    "has_linkedin": true/false,
    "digital_presence_score": 0-100,
    "extra": {
      "photos_quality": "bonnes|moyennes|mauvaises|absentes|inconnu",
      "branding_quality": "bon|moyen|faible|inconnu",
      "weak_socials": true/false,
      "gbp_poorly_optimized": true/false,
      "has_reservation_system": true/false/null,
      "has_online_menu": true/false/null,
      "has_quote_form": true/false/null
    },
    "notes": "synthèse de ce que tu as trouvé, avec le niveau de certitude"
  },
  "weaknesses": [
    {"problem": "...", "severity": "haute|moyenne|basse", "business_impact": "...", "solution": "..."}
  ],
  "strengths": [
    {"point": "...", "flattery": "phrase de flatterie utilisable dans un message"}
  ],
  "opportunity": {
    "main_offer": "...",
    "secondary_offers": ["..."],
    "estimated_value": "ex: 800 - 2 000 €",
    "urgency_score": 0-100,
    "sales_angle": "angle d'approche recommandé"
  },
  "messages": {
    "email": "...", "sms": "...", "appel": "script d'appel", "dm": "DM Instagram/LinkedIn",
    "courte": "version courte", "pro": "version plus professionnelle"
  },
  "data_confidence": "sûre|probable|à vérifier"
}

Les messages doivent : commencer par un bon point (flatterie sincère basée sur ce que
tu as trouvé), mentionner UN problème concret observé, proposer une maquette gratuite,
rester courts et naturels, en français."""


class EnrichmentError(RuntimeError):
    pass


def _build_user_prompt(lead: dict) -> str:
    sector_key = lead.get("sector")
    sector_label = SECTORS[sector_key]["label"] if sector_key in SECTORS else (lead.get("ape_label") or "inconnue")
    offer = offers_for_sector(sector_key)
    lines = [
        "Enquête sur cette entreprise :",
        f"- Nom : {lead.get('company_name')}",
        f"- Nom commercial : {lead.get('trade_name') or 'n/a'}",
        f"- SIREN : {lead.get('siren')} / SIRET : {lead.get('siret') or 'n/a'}",
        f"- Activité : {sector_label} (APE {lead.get('ape_code')})",
        f"- Date de création : {lead.get('creation_date')}",
        f"- Adresse : {lead.get('address') or 'n/a'}, {lead.get('postal_code')} {lead.get('city')}",
        f"- Forme juridique : {lead.get('legal_form') or 'n/a'}",
        f"- Dirigeant : {lead.get('director_name') or 'inconnu'}",
        "",
        f"Nos offres types pour ce secteur : {offer['main']} ; {', '.join(offer['secondary'])}.",
        f"Fourchette de prix habituelle : {offer['estimated_value']}.",
        "",
        "Trouve un maximum de moyens de contact fiables, audite sa présence digitale,",
        "liste ses points faibles et points forts, recommande une offre et rédige les",
        "messages de prospection. Réponds uniquement avec le JSON demandé.",
    ]
    return "\n".join(lines)


def _extract_json(text: str) -> dict:
    """Extrait le premier objet JSON valide d'un texte."""
    text = text.strip()
    # retire un éventuel bloc markdown ```json ... ```
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    if start == -1:
        raise EnrichmentError("Aucun JSON dans la réponse du modèle.")
    decoder = json.JSONDecoder()
    obj, _ = decoder.raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise EnrichmentError("La réponse du modèle n'est pas un objet JSON.")
    return obj


def _collect_sources(content_blocks) -> list[dict]:
    """Récupère les URLs consultées via l'outil de recherche web (traçabilité)."""
    sources: list[dict] = []
    last_query = None
    for block in content_blocks:
        btype = getattr(block, "type", None)
        if btype == "server_tool_use" and getattr(block, "name", "") == "web_search":
            last_query = (getattr(block, "input", {}) or {}).get("query")
        elif btype == "web_search_tool_result":
            results = getattr(block, "content", None)
            if isinstance(results, list):
                for r in results[:5]:
                    sources.append({
                        "query": last_query,
                        "url": getattr(r, "url", None),
                        "title": getattr(r, "title", None),
                    })
    return sources


def enrich_lead(
    lead: dict,
    api_key: str | None = None,
    model: str = DEFAULT_MODEL,
    max_searches: int = MAX_WEB_SEARCHES,
) -> dict:
    """Lance l'enquête IA sur un lead.

    Retourne un dict : {contacts, audit, weaknesses, strengths, opportunity,
    messages, contact_status, alternative_contact, data_confidence, sources}.
    """
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover
        raise EnrichmentError("Le paquet 'anthropic' n'est pas installé (pip install anthropic).") from exc

    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise EnrichmentError("Clé API Anthropic manquante (ANTHROPIC_API_KEY).")

    client = anthropic.Anthropic(api_key=api_key)
    tools = [{
        "type": "web_search_20260209",
        "name": "web_search",
        "max_uses": max_searches,
        "user_location": {"type": "approximate", "country": "FR",
                          "city": lead.get("city") or "Paris", "timezone": "Europe/Paris"},
    }]
    messages = [{"role": "user", "content": _build_user_prompt(lead)}]
    all_sources: list[dict] = []

    response = None
    for _ in range(6):  # le serveur peut renvoyer pause_turn pendant les recherches
        response = client.messages.create(
            model=model,
            max_tokens=16000,
            system=ENRICHMENT_SYSTEM,
            tools=tools,
            messages=messages,
        )
        all_sources.extend(_collect_sources(response.content))
        if response.stop_reason == "pause_turn":
            messages = [
                {"role": "user", "content": _build_user_prompt(lead)},
                {"role": "assistant", "content": response.content},
            ]
            continue
        break

    if response is None:
        raise EnrichmentError("Aucune réponse du modèle.")
    if response.stop_reason == "refusal":
        raise EnrichmentError("Le modèle a refusé la requête (safety).")

    text = "\n".join(b.text for b in response.content if getattr(b, "type", "") == "text")
    result = _extract_json(text)
    result["sources"] = all_sources

    # garde-fou : ne garder que les contacts avec une valeur et une source
    result["contacts"] = [
        c for c in result.get("contacts", [])
        if isinstance(c, dict) and c.get("value") and (c.get("source_url") or c.get("source_name"))
    ]
    return result
