"""Données de démonstration pour tester l'outil sans clé API."""

from __future__ import annotations

from datetime import date, timedelta

from . import db
from .pipeline import import_leads, save_enrichment


def _d(days_ago: int) -> str:
    return (date.today() - timedelta(days=days_ago)).isoformat()


DEMO_LEADS = [
    {
        "siren": "911111111", "siret": "91111111100011",
        "company_name": "Exemple Nettoyage Pro", "legal_name": "EXEMPLE NETTOYAGE PRO",
        "trade_name": "", "creation_date": _d(8), "ape_code": "8121Z",
        "ape_label": "Nettoyage courant des bâtiments", "legal_form": "SASU",
        "address": "12 rue des Lilas", "city": "Corbeil-Essonnes", "postal_code": "91100",
        "department": "91", "region": "Île-de-France", "director_name": "Karim Exemple",
        "sector": "nettoyage", "source": "démo",
    },
    {
        "siren": "922222222", "siret": "92222222200015",
        "company_name": "Chez Lina Burger", "legal_name": "LINA FOOD",
        "trade_name": "Chez Lina", "creation_date": _d(21), "ape_code": "5610C",
        "ape_label": "Restauration de type rapide", "legal_form": "SARL",
        "address": "4 place du Marché", "city": "Évry-Courcouronnes", "postal_code": "91000",
        "department": "91", "region": "Île-de-France", "director_name": "Lina Exemple",
        "sector": "restauration", "source": "démo",
    },
    {
        "siren": "933333333", "siret": "93333333300019",
        "company_name": "Studio Coiffure Élise", "legal_name": "STUDIO COIFFURE ELISE",
        "trade_name": "", "creation_date": _d(45), "ape_code": "9602A",
        "ape_label": "Coiffure", "legal_form": "EURL",
        "address": "8 avenue de la Gare", "city": "Melun", "postal_code": "77000",
        "department": "77", "region": "Île-de-France", "director_name": "Élise Exemple",
        "sector": "beaute", "source": "démo",
    },
    {
        "siren": "944444444", "siret": "94444444400013",
        "company_name": "Bâti Rénov 77", "legal_name": "BATI RENOV 77",
        "trade_name": "", "creation_date": _d(70), "ape_code": "4321A",
        "ape_label": "Travaux d'installation électrique", "legal_form": "SAS",
        "address": "ZA des Prés", "city": "Meaux", "postal_code": "77100",
        "department": "77", "region": "Île-de-France", "director_name": "Paulo Exemple",
        "sector": "btp", "source": "démo",
    },
]

DEMO_ENRICHMENTS = {
    "911111111": {
        "contacts": [
            {"type": "telephone", "value": "06 12 34 56 78",
             "source_name": "Fiche Google (démo)", "source_url": "https://example.com/gbp",
             "reliability_score": 80},
            {"type": "google_business", "value": "Fiche établissement Google",
             "source_name": "Google Maps (démo)", "source_url": "https://example.com/maps",
             "reliability_score": 85},
        ],
        "contact_status": "trouvé",
        "alternative_contact": None,
        "audit": {
            "has_website": False, "website_url": None, "website_quality_score": None,
            "has_google_business": True, "google_rating": None, "google_reviews_count": 0,
            "has_instagram": False, "has_facebook": False, "has_linkedin": False,
            "digital_presence_score": 15,
            "extra": {"photos_quality": "absentes", "branding_quality": "faible",
                      "weak_socials": False, "gbp_poorly_optimized": True,
                      "has_reservation_system": None, "has_online_menu": None,
                      "has_quote_form": False},
            "notes": "Données de démonstration — aucun site trouvé, fiche Google vide.",
        },
        "weaknesses": [
            {"problem": "Aucun site internet", "severity": "haute",
             "business_impact": "Les clients qui cherchent un prestataire fiable sur Google ne trouvent rien",
             "solution": "Site vitrine 48h avec formulaire de devis et bouton appel"},
            {"problem": "Pas de formulaire de devis", "severity": "haute",
             "business_impact": "Les demandes passent uniquement par téléphone, perte de leads",
             "solution": "Formulaire de devis automatique avec réponse email instantanée"},
            {"problem": "Fiche Google sans photos ni avis", "severity": "moyenne",
             "business_impact": "Manque de preuve sociale, clients rassurés par la concurrence",
             "solution": "Optimisation fiche Google + collecte des premiers avis"},
        ],
        "strengths": [
            {"point": "Activité claire et zone géographique porteuse",
             "flattery": "Le positionnement est clair et c'est typiquement une activité où les clients cherchent rapidement un prestataire fiable sur Google."},
            {"point": "Entreprise récente : bon timing pour structurer son image",
             "flattery": "Vous lancez au bon moment pour poser des bases solides côté image."},
        ],
        "opportunity": {
            "main_offer": "Site vitrine nettoyage + formulaire de devis + bouton appel + fiche Google optimisée",
            "secondary_offers": ["Landing page urgence", "Automatisation réponse client"],
            "estimated_value": "600 - 1 800 €", "urgency_score": 85,
            "sales_angle": "Rassurer les clients qui cherchent un prestataire fiable sur Google",
        },
        "messages": {},
        "data_confidence": "sûre",
    },
    "922222222": {
        "contacts": [
            {"type": "instagram", "value": "@chezlina.evry",
             "source_name": "Instagram (démo)", "source_url": "https://example.com/insta",
             "reliability_score": 75},
        ],
        "contact_status": "trouvé",
        "alternative_contact": None,
        "audit": {
            "has_website": False, "website_url": None, "website_quality_score": None,
            "has_google_business": True, "google_rating": 4.6, "google_reviews_count": 9,
            "has_instagram": True, "has_facebook": False, "has_linkedin": False,
            "digital_presence_score": 35,
            "extra": {"photos_quality": "moyennes", "branding_quality": "moyen",
                      "weak_socials": True, "gbp_poorly_optimized": False,
                      "has_reservation_system": False, "has_online_menu": False,
                      "has_quote_form": None},
            "notes": "Données de démonstration — Instagram lancé, pas de site ni menu en ligne.",
        },
        "weaknesses": [
            {"problem": "Pas de menu digital", "severity": "haute",
             "business_impact": "Les clients ne peuvent pas consulter la carte avant de venir",
             "solution": "Menu en ligne + QR code + visuels plats"},
            {"problem": "Aucun site internet", "severity": "moyenne",
             "business_impact": "Pas de vitrine pour rassurer les nouveaux clients",
             "solution": "Site simple avec menu, horaires et Google Maps"},
        ],
        "strengths": [
            {"point": "Bons premiers avis Google (4,6/5)",
             "flattery": "Vos premiers avis Google sont excellents, c'est le meilleur point de départ possible."},
            {"point": "Nom mémorisable et Instagram déjà lancé",
             "flattery": "Le nom est mémorisable et l'Instagram est déjà bien parti."},
        ],
        "opportunity": {
            "main_offer": "Menu digital QR code + site vitrine",
            "secondary_offers": ["Photos food améliorées", "Visuels Uber Eats / Deliveroo"],
            "estimated_value": "800 - 2 500 €", "urgency_score": 75,
            "sales_angle": "Capitaliser sur les bons avis pour convertir plus de passants",
        },
        "messages": {},
        "data_confidence": "sûre",
    },
}


def load_demo_data() -> int:
    """Charge les leads de démo + fiches enrichies factices. Retourne le nb de leads."""
    db.init_db()
    import_leads(DEMO_LEADS, exclude_low_potential=False)
    for lead in DEMO_LEADS:
        row = db.list_leads({"exclude_do_not_contact": False})
        match = next((l for l in row if l["siren"] == lead["siren"]), None)
        if not match:
            continue
        enrichment = DEMO_ENRICHMENTS.get(lead["siren"])
        if enrichment:
            save_enrichment(match["id"], match, dict(enrichment))
    return len(DEMO_LEADS)
