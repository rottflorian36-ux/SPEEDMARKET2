"""Génération de messages de prospection de secours (sans IA).

Utilisés quand la clé Anthropic n'est pas configurée ou que l'enrichissement
IA a échoué. Les messages IA (personnalisés via recherche web) sont générés
dans enrichment.py.
"""

from __future__ import annotations

from .config import SECTORS, offers_for_sector


def _opening(lead: dict, strengths: list[dict] | None) -> str:
    sector_key = lead.get("sector")
    label = SECTORS[sector_key]["label"].lower() if sector_key in SECTORS else "votre activité"
    city = lead.get("city") or "votre ville"
    if strengths:
        flattery = strengths[0].get("flattery") or strengths[0].get("point")
        if flattery:
            return f"J'ai vu que vous venez de lancer votre activité de {label} à {city}. {flattery}"
    return (
        f"J'ai vu que vous venez de lancer votre activité de {label} à {city} — "
        "félicitations pour ce lancement."
    )


def _pain_point(weaknesses: list[dict] | None) -> str:
    if weaknesses:
        problem = weaknesses[0].get("problem", "")
        if problem:
            return f"En regardant votre présence en ligne, j'ai remarqué un point qui peut vous coûter des clients : {problem.lower().rstrip('.')}."
    return (
        "Je n'ai pas trouvé de site internet complet pour présenter vos services "
        "et recevoir des demandes de clients."
    )


def generate_fallback_messages(
    lead: dict,
    weaknesses: list[dict] | None = None,
    strengths: list[dict] | None = None,
) -> dict[str, str]:
    """Messages par canal, construits à partir des templates par secteur."""
    offer = offers_for_sector(lead.get("sector"))
    opening = _opening(lead, strengths)
    pain = _pain_point(weaknesses)
    name = lead.get("company_name") or "votre entreprise"
    main_offer = offer["main"].lower()

    email = (
        f"Bonjour,\n\n{opening}\n\n{pain}\n\n"
        f"Je peux vous préparer gratuitement une maquette de {main_offer}, "
        "sans engagement, pour que vous voyiez concrètement le résultat avant de décider.\n\n"
        "Seriez-vous disponible pour un échange rapide de 10 minutes cette semaine ?\n\n"
        "Bien cordialement"
    )
    sms = (
        f"Bonjour, je viens de découvrir {name}. {pain} "
        f"Je peux vous montrer gratuitement une maquette de {main_offer}. Intéressé(e) ?"
    )
    appel = (
        f"Bonjour, je me permets de vous appeler car j'ai vu que vous venez de lancer {name}. "
        f"{pain} "
        f"Je travaille avec des entreprises comme la vôtre et je peux vous préparer une maquette gratuite de {main_offer}. "
        "Est-ce que je peux vous poser 2 questions rapides sur vos priorités du moment ?"
    )
    dm = (
        f"Bonjour ! {opening} {pain} "
        f"Je peux vous envoyer une maquette gratuite de {main_offer} si ça vous intéresse 👍"
    )
    courte = f"{opening} {pain} Maquette gratuite possible — intéressé(e) ?"
    pro = (
        f"Bonjour,\n\n{opening}\n\n{pain}\n\n"
        f"Notre agence accompagne les nouvelles entreprises de votre secteur : {offer['main']}"
        f" (ainsi que : {', '.join(offer['secondary'][:3])}).\n\n"
        "Si vous le souhaitez, je vous propose un audit gratuit de votre présence en ligne, "
        "suivi d'une maquette sans engagement.\n\nBien cordialement"
    )
    return {
        "email": email,
        "sms": sms,
        "appel": appel,
        "dm": dm,
        "courte": courte,
        "pro": pro,
    }
