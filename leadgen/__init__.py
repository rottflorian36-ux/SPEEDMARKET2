"""Agent de génération de leads B2B — sociétés françaises nouvellement créées.

Modules :
- config     : secteurs, codes APE, exclusions, offres, barème de scoring
- db         : base SQLite (leads, contacts, audits, opportunities, messages, historique)
- sirene     : import via l'API Sirene / INSEE
- pappers    : import via l'API Pappers
- enrichment : enquête web + audit + messages via l'API Anthropic (recherche web)
- scoring    : note globale /100 + sous-scores + priorité
- messaging  : messages de prospection de secours (sans IA)
"""

__version__ = "0.1.0"
