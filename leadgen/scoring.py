"""Scoring commercial des leads — note globale /100, sous-scores et priorité.

Le barème mesure le potentiel commercial POUR NOUS (agence web / automatisation),
pas seulement l'attractivité de l'entreprise.
"""

from __future__ import annotations

from datetime import date

from .config import EXCLUDED_APE_CODES, PATRIMONIAL_LEGAL_FORMS, SECTORS, sector_for_ape


def _days_since(date_str: str | None) -> int | None:
    if not date_str:
        return None
    try:
        y, m, d = (int(x) for x in date_str[:10].split("-"))
        return (date.today() - date(y, m, d)).days
    except (ValueError, TypeError):
        return None


def compute_score(lead: dict, audit: dict | None, contacts: list[dict] | None) -> dict:
    """Calcule la note globale et les sous-scores d'un lead.

    ``audit`` : dict d'audit digital (voir enrichment.py), peut être None si non enrichi.
    ``contacts`` : liste des contacts trouvés.
    """
    audit = audit or {}
    contacts = contacts or []
    extra = audit.get("extra") or {}
    sector_key = lead.get("sector") or sector_for_ape(lead.get("ape_code", ""))
    sector = SECTORS.get(sector_key) if sector_key else None

    score = 0
    details: list[tuple[str, int]] = []

    def add(label: str, points: int, condition: bool = True):
        nonlocal score
        if condition and points:
            score += points
            details.append((label, points))

    # --- Points positifs -------------------------------------------------
    days = _days_since(lead.get("creation_date"))
    if days is not None:
        if days <= 30:
            add("Entreprise créée très récemment (≤ 30 j)", 20)
        elif days <= 90:
            add("Entreprise créée récemment (≤ 90 j)", 10)

    add("Secteur à fort besoin digital", 20, sector is not None)

    has_website = audit.get("has_website")
    if has_website is False or has_website == 0:
        add("Aucun site internet trouvé", 25)
    elif has_website and (audit.get("website_quality_score") or 100) < 50:
        add("Site existant mais mauvais / pas moderne", 15)

    has_social = any(audit.get(k) for k in ("has_instagram", "has_facebook", "has_linkedin"))
    if audit and not has_social:
        add("Pas de réseaux sociaux", 10)
    elif has_social and extra.get("weak_socials"):
        add("Réseaux sociaux faibles ou mal présentés", 10)

    has_gbp = audit.get("has_google_business")
    if audit and (has_gbp is False or has_gbp == 0):
        add("Pas de Google Business Profile", 15)
    elif has_gbp and ((audit.get("google_reviews_count") or 0) < 3 or extra.get("gbp_poorly_optimized")):
        add("Fiche Google mal optimisée", 10)

    photos = (extra.get("photos_quality") or "").lower()
    add("Mauvaises photos ou absence de photos", 15, photos in ("mauvaises", "absentes"))

    if sector:
        if sector["needs_reservation"] and extra.get("has_reservation_system") is False:
            add("Pas de système de réservation", 10)
        if sector["needs_menu"] and extra.get("has_online_menu") is False:
            add("Pas de menu digital (restaurant)", 10)
        if sector["needs_quote_form"] and extra.get("has_quote_form") is False:
            add("Pas de formulaire de devis", 10)
        if sector["local"]:
            add("Activité locale avec besoin de clients rapidement", 20)

    branding = (extra.get("branding_quality") or "").lower()
    add("Mauvais branding / logo amateur", 10, branding == "faible")

    reliable_contact = any((c.get("reliability_score") or 0) >= 70 for c in contacts)
    add("Contact fiable trouvé", 10, reliable_contact)
    add("Dirigeant identifiable", 5, bool(lead.get("director_name")))

    # --- Points négatifs -------------------------------------------------
    ape = (lead.get("ape_code") or "").replace(".", "").upper()
    legal_form = (lead.get("legal_form") or "").strip()
    is_patrimonial = ape in EXCLUDED_APE_CODES or any(
        legal_form.upper().startswith(f.upper()) for f in PATRIMONIAL_LEGAL_FORMS
    )
    add("Société patrimoniale / holding / SCI", -30, is_patrimonial)

    add(
        "Entreprise déjà très bien équipée digitalement", -15,
        (audit.get("digital_presence_score") or 0) >= 80,
    )
    add("Aucun contact trouvable", -20, bool(audit) and not contacts)
    add("Activité peu adaptée à nos services", -20, sector is None and not is_patrimonial)
    add("Société trop ancienne (> 1 an)", -10, days is not None and days > 365)

    global_score = max(0, min(100, score))

    # --- Sous-scores ------------------------------------------------------
    score_contact = _score_contact(contacts)
    score_digital_need = _score_digital_need(audit, extra)
    score_urgency = _score_urgency(days, sector)
    score_ease = round((score_contact + score_urgency) / 2)

    if global_score >= 70:
        priority = "chaud"
    elif global_score >= 40:
        priority = "tiède"
    else:
        priority = "froid"

    return {
        "global_score": global_score,
        "score_contact": score_contact,
        "score_digital_need": score_digital_need,
        "score_urgency": score_urgency,
        "score_ease": score_ease,
        "priority": priority,
        "details": details,
    }


def _score_contact(contacts: list[dict]) -> int:
    if not contacts:
        return 0
    best = max((c.get("reliability_score") or 0) for c in contacts)
    bonus = 0
    types = {c.get("type") for c in contacts}
    if "email" in types:
        bonus += 15
    if "telephone" in types:
        bonus += 15
    return min(100, round(best * 0.7) + bonus)


def _score_digital_need(audit: dict, extra: dict) -> int:
    if not audit:
        return 50  # inconnu : besoin probable mais à vérifier
    need = 0
    if not audit.get("has_website"):
        need += 40
    elif (audit.get("website_quality_score") or 100) < 50:
        need += 25
    if not audit.get("has_google_business"):
        need += 20
    if not any(audit.get(k) for k in ("has_instagram", "has_facebook", "has_linkedin")):
        need += 20
    if (extra.get("photos_quality") or "").lower() in ("mauvaises", "absentes"):
        need += 10
    if (extra.get("branding_quality") or "").lower() == "faible":
        need += 10
    return min(100, need)


def _score_urgency(days: int | None, sector: dict | None) -> int:
    urgency = 30
    if days is not None:
        if days <= 15:
            urgency = 90
        elif days <= 30:
            urgency = 75
        elif days <= 90:
            urgency = 55
        elif days <= 365:
            urgency = 35
        else:
            urgency = 15
    if sector and sector.get("local"):
        urgency = min(100, urgency + 10)
    return urgency
