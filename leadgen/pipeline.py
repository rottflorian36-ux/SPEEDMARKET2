"""Orchestration : import → enrichissement → scoring → sauvegarde."""

from __future__ import annotations

from . import db
from .config import EXCLUDED_APE_CODES, offers_for_sector
from .enrichment import EnrichmentError, enrich_lead
from .messaging import generate_fallback_messages
from .scoring import compute_score


def import_leads(leads: list[dict], exclude_low_potential: bool = True) -> tuple[int, int]:
    """Insère les leads en base. Retourne (importés, exclus)."""
    imported, excluded = 0, 0
    for lead in leads:
        if not lead.get("siren"):
            continue
        ape = (lead.get("ape_code") or "").replace(".", "").upper()
        if exclude_low_potential and ape in EXCLUDED_APE_CODES:
            excluded += 1
            continue
        lead_id = db.upsert_lead(lead)
        # score préliminaire (sans audit) pour trier avant enrichissement
        stored = db.get_lead(lead_id)
        scores = compute_score(stored, None, None)
        db.update_lead_scores(lead_id, scores)
        imported += 1
    return imported, excluded


def enrich_and_score(lead_id: int, api_key: str | None = None, model: str | None = None) -> dict:
    """Enquête IA complète sur un lead + scoring + sauvegarde de la fiche."""
    lead = db.get_lead(lead_id)
    if not lead:
        raise ValueError(f"Lead {lead_id} introuvable")

    kwargs = {"api_key": api_key}
    if model:
        kwargs["model"] = model
    result = enrich_lead(lead, **kwargs)
    save_enrichment(lead_id, lead, result)
    return result


def save_enrichment(lead_id: int, lead: dict, result: dict) -> dict:
    """Sauvegarde le résultat d'enquête (IA ou démo) et met à jour les scores."""
    contacts = result.get("contacts", [])
    audit = result.get("audit", {}) or {}
    audit["weaknesses"] = result.get("weaknesses", [])
    audit["strengths"] = result.get("strengths", [])

    db.replace_contacts(lead_id, contacts)
    db.save_audit(lead_id, audit)

    opp = result.get("opportunity") or {}
    if not opp.get("main_offer"):
        offer = offers_for_sector(lead.get("sector"))
        opp = {
            "main_offer": offer["main"],
            "secondary_offers": offer["secondary"],
            "estimated_value": offer["estimated_value"],
            "urgency_score": None,
            "sales_angle": "",
        }
    db.save_opportunity(lead_id, opp)

    messages = result.get("messages") or {}
    if not any(messages.values()):
        messages = generate_fallback_messages(
            lead, result.get("weaknesses"), result.get("strengths")
        )
    db.save_messages(lead_id, messages)

    if result.get("sources"):
        db.save_search_sources(lead_id, result["sources"])

    scores = compute_score(lead, audit, contacts)
    db.update_lead_scores(lead_id, scores)
    if (db.get_lead(lead_id) or {}).get("status") == "nouveau":
        db.set_lead_status(lead_id, "à contacter")
    return scores


def enrich_without_ai(lead_id: int) -> dict:
    """Fiche minimale sans IA : offre par secteur + messages templates.

    Utile quand aucune clé Anthropic n'est configurée.
    """
    lead = db.get_lead(lead_id)
    if not lead:
        raise ValueError(f"Lead {lead_id} introuvable")
    result = {
        "contacts": [],
        "audit": {"notes": "Audit non réalisé (pas de clé API Anthropic). Données à vérifier manuellement."},
        "weaknesses": [],
        "strengths": [],
        "opportunity": {},
        "messages": {},
        "contact_status": "introuvable",
        "alternative_contact": "Recherche manuelle recommandée (Google, PagesJaunes, réseaux sociaux).",
        "data_confidence": "à vérifier",
    }
    save_enrichment(lead_id, lead, result)
    return result


__all__ = [
    "import_leads",
    "enrich_and_score",
    "save_enrichment",
    "enrich_without_ai",
    "EnrichmentError",
]
