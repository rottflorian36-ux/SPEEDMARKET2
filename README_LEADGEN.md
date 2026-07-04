# 🎯 SPEED LEADS — Agent de génération de leads B2B

Outil interne de prospection pour vendre des sites internet, visuels, menus digitaux,
systèmes de réservation, formulaires de devis, automatisations IA et CRM simples aux
**entreprises françaises nouvellement créées**.

Ce n'est pas un simple annuaire : pour chaque société, l'agent mène une **vraie enquête
commerciale** — qui vient de se lancer, comment la contacter, quels problèmes visibles
elle a, quelles offres lui proposer, quels bons points utiliser pour la flatter, et quel
message personnalisé envoyer.

## Ce que fait le MVP

1. **Import** des sociétés récentes (aujourd'hui → 90 jours) via **Pappers** ou
   **Sirene/INSEE**, filtrées par codes APE prioritaires (restauration, beauté,
   nettoyage, garages, immobilier, BTP, événementiel, sport, formation), ville,
   département, forme juridique — avec exclusion des SCI patrimoniales et holdings.
2. **Enquête IA** sur chaque lead (API Anthropic + recherche web) :
   - contacts publics (email, téléphone, site, Instagram, Facebook, LinkedIn,
     Google Business, PagesJaunes, plateformes de livraison...) — chaque contact avec
     **source, URL et score de fiabilité** ; interdiction d'inventer ;
   - audit digital (site, qualité, fiche Google, avis, réseaux, photos, branding) ;
   - **mauvais points** (gravité, impact business, solution proposée) ;
   - **bons points** avec phrases de flatterie utilisables ;
   - offre principale + offres secondaires + prix estimé + angle d'approche ;
   - messages de prospection : email, SMS, script d'appel, DM, version courte, version pro.
3. **Scoring /100** (potentiel commercial pour nous) + sous-scores (contact, besoin
   digital, urgence, facilité) + priorité 🔥 chaud / 🌤️ tiède / ❄️ froid.
4. **Dashboard** avec filtres avancés, fiche lead complète, copie des messages,
   export CSV, statuts (nouveau → à contacter → contacté → relances → intéressé /
   refusé / client), bouton « ne plus contacter » et historique des contacts.

## Lancement

### En local

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."     # enquête IA (console.anthropic.com)
export PAPPERS_API_TOKEN="..."            # import Pappers (pappers.fr/api)
export INSEE_API_KEY="..."                # optionnel, import Sirene (portail-api.insee.fr)
streamlit run leadgen_app.py
```

### Sur Streamlit Cloud

1. Déployez le repo avec comme fichier principal `leadgen_app.py`.
2. Settings → **Secrets** :

```toml
ANTHROPIC_API_KEY = "sk-ant-..."
PAPPERS_API_TOKEN = "..."
INSEE_API_KEY = "..."
```

### Sans aucune clé

La page **Importer** propose des **données de démonstration** (leads factices avec
fiches enrichies) pour découvrir l'outil.

## Architecture

```
leadgen_app.py          ← dashboard Streamlit (import, tableau, fiche lead, réglages)
leadgen/
  config.py             ← secteurs, codes APE, exclusions, offres, formes juridiques
  db.py                 ← SQLite (leads, contacts, audits, opportunities,
                           outreach_messages, search_sources, contacted_history, tasks)
  sirene.py             ← client API Sirene / INSEE
  pappers.py            ← client API Pappers
  enrichment.py         ← enquête IA (Anthropic + recherche web serveur)
  scoring.py            ← barème /100 + sous-scores + priorité
  messaging.py          ← messages de secours (templates par secteur, sans IA)
  pipeline.py           ← orchestration import → enrichissement → scoring → sauvegarde
  demo.py               ← données de démonstration
data/leadgen.db         ← base SQLite (créée automatiquement, non versionnée)
```

## Qualité & sécurité des données

- **Pas de scraping agressif** : APIs officielles (Sirene, Pappers) + outil de recherche
  web Anthropic, limité à ~8 recherches par lead, avec pauses entre les pages d'API.
- **Traçabilité** : les URLs consultées pendant l'enquête sont stockées
  (`search_sources`) et affichées sur la fiche.
- **Fiabilité** : chaque donnée est marquée sûre / probable / à vérifier ; si aucun
  contact direct n'est trouvé, la fiche l'indique et propose une alternative (courrier,
  formulaire plateforme, LinkedIn du dirigeant).
- **Prospection responsable** : aucun envoi automatique (outil semi-automatique
  d'aide à la prospection), bouton « ne plus contacter », historique complet.

## Limites connues du MVP (pistes v2)

- L'enrichissement traite les leads un par un (~1-2 min/lead) ; une v2 pourrait utiliser
  l'API Batches (-50 % de coût) pour les gros volumes.
- La base est SQLite (mono-utilisateur). Migration Supabase/Postgres prévue si besoin
  multi-utilisateurs — le schéma des tables suit déjà la structure cible.
- Sur Streamlit Cloud, la base SQLite est **éphémère** (réinitialisée à chaque
  redéploiement) : exportez régulièrement en CSV, ou passez à Supabase pour la
  persistance.
- Pas encore de relances planifiées ni d'envoi d'emails intégré (volontaire au début).

## Note importante : l'app de facturation existante

L'app SPEED MARKET (facturation, `app (5).py`) n'est pas modifiée. Les deux apps
cohabitent dans le repo ; déployez chacune comme une app Streamlit distincte.
