"""Configuration métier : secteurs, codes APE, exclusions, offres, scoring."""

# ---------------------------------------------------------------------------
# Secteurs prioritaires et codes APE / NAF associés
# ---------------------------------------------------------------------------

SECTORS = {
    "restauration": {
        "label": "Restauration",
        "ape_codes": ["5610A", "5610C", "5621Z", "5630Z"],
        "local": True,
        "needs_reservation": True,
        "needs_menu": True,
        "needs_quote_form": False,
    },
    "beaute": {
        "label": "Beauté / Coiffure",
        "ape_codes": ["9602A", "9602B"],
        "local": True,
        "needs_reservation": True,
        "needs_menu": False,
        "needs_quote_form": False,
    },
    "nettoyage": {
        "label": "Nettoyage / Dératisation",
        "ape_codes": ["8121Z", "8122Z", "8129A"],
        "local": True,
        "needs_reservation": False,
        "needs_menu": False,
        "needs_quote_form": True,
    },
    "auto": {
        "label": "Garages / Automobile",
        "ape_codes": ["4520A", "4511Z"],
        "local": True,
        "needs_reservation": False,
        "needs_menu": False,
        "needs_quote_form": True,
    },
    "immobilier": {
        "label": "Immobilier",
        "ape_codes": ["6831Z"],
        "local": True,
        "needs_reservation": False,
        "needs_menu": False,
        "needs_quote_form": True,
    },
    "btp": {
        "label": "BTP / Travaux",
        "ape_codes": ["4321A", "4322A", "4334Z", "4399C"],
        "local": True,
        "needs_reservation": False,
        "needs_menu": False,
        "needs_quote_form": True,
    },
    "evenementiel": {
        "label": "Événementiel",
        "ape_codes": ["8230Z", "9001Z", "9002Z"],
        "local": True,
        "needs_reservation": True,
        "needs_menu": False,
        "needs_quote_form": True,
    },
    "sport_bienetre": {
        "label": "Sport / Coaching / Bien-être",
        "ape_codes": ["9313Z", "9604Z"],
        "local": True,
        "needs_reservation": True,
        "needs_menu": False,
        "needs_quote_form": False,
    },
    "formation": {
        "label": "Formation",
        "ape_codes": ["8559A", "8559B"],
        "local": False,
        "needs_reservation": False,
        "needs_menu": False,
        "needs_quote_form": True,
    },
}

# Codes APE à exclure par défaut (peu de potentiel commercial immédiat)
EXCLUDED_APE_CODES = {
    "6420Z": "Holding",
    "6810Z": "Marchands de biens",
    "6820A": "Location de logements (SCI patrimoniale)",
    "6820B": "Location de terrains et autres biens immobiliers (SCI)",
    "6430Z": "Fonds de placement",
    "6619B": "Activités auxiliaires financières",
}

# Formes juridiques typiquement patrimoniales / sans activité commerciale claire
PATRIMONIAL_LEGAL_FORMS = {"SCI", "SCI ", "Société civile immobilière", "Société civile", "SC"}


def sector_for_ape(ape_code: str) -> str | None:
    """Retourne la clé du secteur correspondant à un code APE, ou None."""
    if not ape_code:
        return None
    code = ape_code.replace(".", "").upper()
    for key, sector in SECTORS.items():
        if code in sector["ape_codes"]:
            return key
    return None


def all_priority_ape_codes() -> list[str]:
    codes = []
    for sector in SECTORS.values():
        codes.extend(sector["ape_codes"])
    return codes


# ---------------------------------------------------------------------------
# Offres recommandées par secteur
# ---------------------------------------------------------------------------

OFFERS = {
    "restauration": {
        "main": "Site vitrine + menu digital QR code",
        "secondary": [
            "Photos food améliorées",
            "Visuels Uber Eats / Deliveroo",
            "Page Google optimisée",
            "Système de commande simple",
            "Landing page ouverture",
        ],
        "estimated_value": "800 - 2 500 €",
    },
    "beaute": {
        "main": "Site vitrine + système de réservation en ligne",
        "secondary": [
            "Page tarifs",
            "Visuels Instagram",
            "Google Business optimisé",
            "Automatisation rappels clients",
        ],
        "estimated_value": "700 - 2 000 €",
    },
    "auto": {
        "main": "Site vitrine + catalogue véhicules + formulaire de devis",
        "secondary": [
            "Formulaire reprise véhicule",
            "Automatisation demandes clients",
            "Fiche Google optimisée",
        ],
        "estimated_value": "900 - 2 500 €",
    },
    "nettoyage": {
        "main": "Site pro + formulaire de devis automatique",
        "secondary": [
            "Landing page urgence",
            "Bouton appel rapide",
            "Campagne locale Google",
            "Automatisation réponse client",
        ],
        "estimated_value": "600 - 1 800 €",
    },
    "btp": {
        "main": "Site vitrine + formulaire de devis",
        "secondary": [
            "Pages services",
            "Galerie avant/après",
            "Génération automatique de devis",
            "CRM simple",
        ],
        "estimated_value": "900 - 3 000 €",
    },
    "immobilier": {
        "main": "Landing page + formulaire d'estimation",
        "secondary": [
            "CRM leads",
            "Automatisation email",
            "Fiches biens",
        ],
        "estimated_value": "800 - 2 500 €",
    },
    "evenementiel": {
        "main": "Site vitrine + formulaire de demande de devis",
        "secondary": [
            "Page réservation",
            "Galerie",
            "Visuels réseaux sociaux",
        ],
        "estimated_value": "700 - 2 200 €",
    },
    "sport_bienetre": {
        "main": "Site vitrine + prise de rendez-vous en ligne",
        "secondary": [
            "Page tarifs / offres",
            "Visuels Instagram",
            "Google Business optimisé",
            "Automatisation rappels clients",
        ],
        "estimated_value": "600 - 1 800 €",
    },
    "formation": {
        "main": "Site vitrine + formulaire de demande de devis / inscription",
        "secondary": [
            "Landing page par formation",
            "Automatisation email",
            "CRM simple",
        ],
        "estimated_value": "800 - 2 500 €",
    },
    "_default": {
        "main": "Site vitrine professionnel + formulaire de contact",
        "secondary": [
            "Fiche Google optimisée",
            "Visuels réseaux sociaux",
            "Automatisation réponse client",
        ],
        "estimated_value": "600 - 2 000 €",
    },
}


def offers_for_sector(sector_key: str | None) -> dict:
    return OFFERS.get(sector_key or "_default", OFFERS["_default"])


# ---------------------------------------------------------------------------
# Statuts de prospection
# ---------------------------------------------------------------------------

LEAD_STATUSES = [
    "nouveau",
    "à contacter",
    "contacté",
    "relance 1",
    "relance 2",
    "intéressé",
    "refusé",
    "client",
]

PRIORITY_LEVELS = ["chaud", "tiède", "froid"]

# ---------------------------------------------------------------------------
# Formes juridiques (catégories juridiques INSEE les plus courantes)
# ---------------------------------------------------------------------------

LEGAL_FORM_CODES = {
    "1000": "Entrepreneur individuel",
    "5202": "SNC",
    "5498": "EURL",
    "5499": "SARL",
    "5410": "SARL nationale",
    "5510": "SA à conseil d'administration",
    "5599": "SA",
    "5710": "SAS",
    "5720": "SASU",
    "6540": "SCI",
    "6533": "GAEC",
    "9220": "Association déclarée",
}


def legal_form_label(code: str | None) -> str:
    if not code:
        return ""
    return LEGAL_FORM_CODES.get(str(code), str(code))
