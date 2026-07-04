"""SPEED LEADS — Agent de génération de leads B2B (nouvelles entreprises françaises).

Dashboard Streamlit : import Sirene/Pappers, enrichissement IA (recherche web),
scoring, fiches leads, messages de prospection, export CSV, suivi des contacts.

Lancement local :  streamlit run leadgen_app.py
"""

from __future__ import annotations

import io
import os

import pandas as pd
import streamlit as st

from leadgen import db, pappers, sirene
from leadgen.config import LEAD_STATUSES, SECTORS, all_priority_ape_codes
from leadgen.demo import load_demo_data
from leadgen.pipeline import enrich_and_score, enrich_without_ai, import_leads

st.set_page_config(page_title="SPEED LEADS — Prospection B2B", page_icon="🎯", layout="wide")
db.init_db()


# ---------------------------------------------------------------------------
# Clés API : st.secrets (Streamlit Cloud) ou variables d'environnement
# ---------------------------------------------------------------------------

def get_secret(name: str) -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.environ.get(name, "")


ANTHROPIC_KEY = get_secret("ANTHROPIC_API_KEY")
INSEE_KEY = get_secret("INSEE_API_KEY")
PAPPERS_KEY = get_secret("PAPPERS_API_TOKEN")

PRIORITY_ICONS = {"chaud": "🔥", "tiède": "🌤️", "froid": "❄️"}


# ---------------------------------------------------------------------------
# Sidebar : navigation
# ---------------------------------------------------------------------------

st.sidebar.title("🎯 SPEED LEADS")
page = st.sidebar.radio(
    "Navigation",
    ["📥 Importer des leads", "📊 Tableau de bord", "🔍 Fiche lead", "⚙️ Réglages"],
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.caption(
    f"Clés API — Anthropic : {'✅' if ANTHROPIC_KEY else '❌'} · "
    f"Pappers : {'✅' if PAPPERS_KEY else '❌'} · "
    f"INSEE : {'✅' if INSEE_KEY else '❌'}"
)


# ---------------------------------------------------------------------------
# Page : Import
# ---------------------------------------------------------------------------

def page_import():
    st.header("📥 Importer des nouvelles entreprises")
    st.caption(
        "Récupère les sociétés françaises récemment créées via Pappers ou Sirene/INSEE, "
        "filtrées par secteur et zone géographique."
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        source = st.selectbox(
            "Source",
            ["Pappers", "Sirene / INSEE", "Données de démonstration"],
            help="Pappers est le plus simple (une seule clé). La démo ne nécessite aucune clé.",
        )
    with col2:
        period = st.selectbox(
            "Créées depuis",
            ["Aujourd'hui", "7 jours", "15 jours", "30 jours", "90 jours"],
            index=3,
        )
    with col3:
        max_results = st.number_input("Nombre max de leads", 1, 200, 25)

    period_days = {"Aujourd'hui": 1, "7 jours": 7, "15 jours": 15, "30 jours": 30, "90 jours": 90}[period]

    sector_labels = {key: s["label"] for key, s in SECTORS.items()}
    selected_sectors = st.multiselect(
        "Secteurs ciblés",
        options=list(sector_labels.keys()),
        default=list(sector_labels.keys()),
        format_func=lambda k: sector_labels[k],
    )
    custom_ape = st.text_input(
        "Codes APE supplémentaires (séparés par des virgules)",
        placeholder="ex : 4771Z, 9602B",
    )

    col4, col5, col6 = st.columns(3)
    with col4:
        department = st.text_input("Département (ex : 91)", "")
    with col5:
        city = st.text_input("Ville", "")
    with col6:
        legal_form = st.text_input("Forme juridique (Pappers, ex : SAS)", "")

    exclude = st.checkbox(
        "Exclure les activités à faible potentiel (SCI patrimoniales, holdings...)",
        value=True,
    )

    ape_codes = []
    for key in selected_sectors:
        ape_codes.extend(SECTORS[key]["ape_codes"])
    if custom_ape:
        ape_codes.extend(c.strip().upper().replace(".", "") for c in custom_ape.split(",") if c.strip())
    if not ape_codes:
        ape_codes = all_priority_ape_codes()

    if st.button("🚀 Lancer l'import", type="primary"):
        try:
            if source == "Données de démonstration":
                n = load_demo_data()
                st.success(f"{n} leads de démonstration chargés (avec fiches enrichies factices).")
            elif source == "Pappers":
                if not PAPPERS_KEY:
                    st.error("Clé Pappers manquante — ajoutez PAPPERS_API_TOKEN dans les réglages (secrets).")
                    return
                with st.spinner("Recherche sur Pappers..."):
                    leads = pappers.search_new_companies(
                        ape_codes, period_days,
                        department=department or None, city=city or None,
                        legal_form=legal_form or None,
                        max_results=int(max_results), api_token=PAPPERS_KEY,
                    )
                imported, excluded = import_leads(leads, exclude)
                st.success(f"{imported} leads importés, {excluded} exclus (faible potentiel).")
            else:
                if not INSEE_KEY:
                    st.error("Clé INSEE manquante — ajoutez INSEE_API_KEY dans les réglages (secrets).")
                    return
                with st.spinner("Recherche sur Sirene / INSEE..."):
                    leads = sirene.search_new_companies(
                        ape_codes, period_days,
                        postal_prefix=department or None, city=city or None,
                        max_results=int(max_results), api_key=INSEE_KEY,
                    )
                imported, excluded = import_leads(leads, exclude)
                st.success(f"{imported} leads importés, {excluded} exclus (faible potentiel).")
        except Exception as exc:
            st.error(f"Erreur d'import : {exc}")

    st.divider()
    st.subheader("🤖 Enrichissement IA")
    st.caption(
        "L'agent enquête sur chaque lead (recherche web) : contacts avec sources, audit "
        "digital, points faibles/forts, offre recommandée et messages personnalisés."
    )
    new_leads = [l for l in db.list_leads({"exclude_do_not_contact": True}) if not l.get("enriched_at")]
    st.write(f"**{len(new_leads)}** leads en attente d'enrichissement.")
    n_to_enrich = st.number_input(
        "Nombre de leads à enrichir maintenant", 1, max(len(new_leads), 1),
        min(5, max(len(new_leads), 1)),
    )
    if st.button("🔎 Enrichir les leads en attente"):
        if not new_leads:
            st.info("Aucun lead à enrichir.")
            return
        if not ANTHROPIC_KEY:
            st.warning(
                "Pas de clé Anthropic : fiches minimales générées (offre par secteur + "
                "messages templates), sans enquête web."
            )
            for lead in new_leads[: int(n_to_enrich)]:
                enrich_without_ai(lead["id"])
            st.success("Fiches minimales générées.")
            return
        progress = st.progress(0.0)
        status = st.empty()
        batch = new_leads[: int(n_to_enrich)]
        errors = 0
        for i, lead in enumerate(batch):
            status.write(f"Enquête en cours : **{lead['company_name']}** ({i + 1}/{len(batch)})...")
            try:
                enrich_and_score(lead["id"], api_key=ANTHROPIC_KEY)
            except Exception as exc:
                errors += 1
                st.warning(f"{lead['company_name']} : {exc}")
            progress.progress((i + 1) / len(batch))
        status.write("")
        st.success(f"Enrichissement terminé ({len(batch) - errors} réussis, {errors} erreurs).")


# ---------------------------------------------------------------------------
# Page : Tableau de bord
# ---------------------------------------------------------------------------

def page_dashboard():
    st.header("📊 Tableau de bord des leads")

    with st.expander("🎛️ Filtres", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            sector = st.selectbox(
                "Secteur", ["(tous)"] + list(SECTORS.keys()),
                format_func=lambda k: SECTORS[k]["label"] if k in SECTORS else k,
            )
            city = st.text_input("Ville contient", "")
        with c2:
            department = st.text_input("Département", "")
            min_score = st.slider("Score minimum", 0, 100, 0)
        with c3:
            priority = st.selectbox("Priorité", ["(toutes)", "chaud", "tiède", "froid"])
            status = st.selectbox("Statut", ["(tous)"] + LEAD_STATUSES)
        with c4:
            with_email = st.checkbox("Avec email")
            with_phone = st.checkbox("Avec téléphone")
            without_site = st.checkbox("Sans site web")
            bad_site = st.checkbox("Site de mauvaise qualité")
            not_contacted = st.checkbox("Non contacté")

    filters = {
        "sector": None if sector == "(tous)" else sector,
        "city": city or None,
        "department": department or None,
        "min_score": min_score or None,
        "priority": None if priority == "(toutes)" else priority,
        "status": None if status == "(tous)" else status,
        "with_email": with_email,
        "with_phone": with_phone,
        "without_website": without_site,
        "bad_website": bad_site,
        "not_contacted": not_contacted,
    }
    leads = db.list_leads(filters)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Leads affichés", len(leads))
    k2.metric("🔥 Chauds", sum(1 for l in leads if l.get("priority") == "chaud"))
    k3.metric("Enrichis", sum(1 for l in leads if l.get("enriched_at")))
    k4.metric("Contactés", sum(1 for l in leads if l.get("status") not in (None, "nouveau", "à contacter")))

    if not leads:
        st.info("Aucun lead ne correspond aux filtres. Importez des leads depuis la page 📥.")
        return

    rows = []
    for l in leads:
        contacts = db.get_contacts(l["id"])
        contact_summary = ", ".join(sorted({c["type"] for c in contacts})) or "—"
        audit = db.get_audit(l["id"])
        if audit is None:
            site = "?"
        elif audit.get("has_website"):
            site = "✅"
        else:
            site = "❌"
        opp = db.get_opportunity(l["id"])
        rows.append({
            "id": l["id"],
            "Entreprise": l["company_name"],
            "Activité": l.get("ape_label") or (SECTORS.get(l.get("sector"), {}) or {}).get("label", l.get("ape_code")),
            "Ville": l.get("city"),
            "Créée le": l.get("creation_date"),
            "APE": l.get("ape_code"),
            "Contact": contact_summary,
            "Site": site,
            "Score": l.get("global_score"),
            "Priorité": f"{PRIORITY_ICONS.get(l.get('priority'), '')} {l.get('priority') or '—'}",
            "Statut": l.get("status"),
            "Offre recommandée": (opp or {}).get("main_offer") or "—",
        })
    df = pd.DataFrame(rows)

    st.dataframe(df.drop(columns=["id"]), width="stretch", hide_index=True)

    csv_buf = io.StringIO()
    export_df = df.drop(columns=["id"]).copy()
    export_df.to_csv(csv_buf, index=False, sep=";")
    st.download_button(
        "⬇️ Exporter en CSV", csv_buf.getvalue().encode("utf-8-sig"),
        file_name="leads_export.csv", mime="text/csv",
    )

    st.divider()
    options = {f"{l['company_name']} — {l.get('city') or ''} (score {l.get('global_score') or '?'})": l["id"] for l in leads}
    choice = st.selectbox("Ouvrir une fiche lead", list(options.keys()))
    if st.button("👁️ Voir l'audit complet", type="primary"):
        st.session_state["selected_lead_id"] = options[choice]
        st.session_state["goto_detail"] = True
        st.rerun()


# ---------------------------------------------------------------------------
# Page : Fiche lead
# ---------------------------------------------------------------------------

def page_detail():
    st.header("🔍 Fiche lead")
    leads = db.list_leads({"exclude_do_not_contact": False})
    if not leads:
        st.info("Aucun lead en base. Importez des leads depuis la page 📥.")
        return

    default_id = st.session_state.get("selected_lead_id", leads[0]["id"])
    options = {f"{l['company_name']} — {l.get('city') or ''}": l["id"] for l in leads}
    ids = list(options.values())
    index = ids.index(default_id) if default_id in ids else 0
    choice = st.selectbox("Lead", list(options.keys()), index=index)
    lead_id = options[choice]
    st.session_state["selected_lead_id"] = lead_id
    lead = db.get_lead(lead_id)

    # --- En-tête + actions ------------------------------------------------
    head1, head2, head3 = st.columns([3, 1, 1])
    with head1:
        st.subheader(lead["company_name"])
        st.caption(
            f"{lead.get('ape_label') or lead.get('ape_code')} · {lead.get('legal_form') or ''} · "
            f"créée le {lead.get('creation_date')} · {lead.get('postal_code')} {lead.get('city')}"
        )
    with head2:
        st.metric("Score", f"{lead.get('global_score') if lead.get('global_score') is not None else '—'}/100")
    with head3:
        st.metric("Priorité", f"{PRIORITY_ICONS.get(lead.get('priority'), '')} {lead.get('priority') or '—'}")

    a1, a2, a3, a4 = st.columns(4)
    with a1:
        if st.button("🤖 (Re)lancer l'enquête IA"):
            if not ANTHROPIC_KEY:
                st.error("Clé Anthropic manquante (réglages).")
            else:
                with st.spinner("Enquête web en cours (peut prendre 1 à 2 minutes)..."):
                    try:
                        enrich_and_score(lead_id, api_key=ANTHROPIC_KEY)
                        st.success("Fiche mise à jour.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Erreur d'enrichissement : {exc}")
    with a2:
        channel = st.selectbox("Canal", ["email", "sms", "appel", "dm", "courrier"], key="mc_channel")
    with a3:
        if st.button("✅ Marquer contacté"):
            db.mark_contacted(lead_id, channel)
            st.success("Contact enregistré.")
            st.rerun()
    with a4:
        dnc = st.toggle("🚫 Ne plus contacter", value=bool(lead.get("do_not_contact")))
        if dnc != bool(lead.get("do_not_contact")):
            db.set_do_not_contact(lead_id, dnc)
            st.rerun()

    new_status = st.selectbox(
        "Statut de prospection", LEAD_STATUSES,
        index=LEAD_STATUSES.index(lead.get("status")) if lead.get("status") in LEAD_STATUSES else 0,
    )
    if new_status != lead.get("status"):
        db.set_lead_status(lead_id, new_status)
        st.rerun()

    st.divider()

    # --- 1. Informations entreprise ----------------------------------------
    with st.expander("🏢 1. Informations entreprise", expanded=False):
        info = {
            "SIREN": lead.get("siren"), "SIRET": lead.get("siret"),
            "Nom légal": lead.get("legal_name"), "Nom commercial": lead.get("trade_name") or "—",
            "Date de création": lead.get("creation_date"),
            "Code APE": lead.get("ape_code"), "Activité": lead.get("ape_label") or "—",
            "Forme juridique": lead.get("legal_form") or "—",
            "Adresse": f"{lead.get('address') or ''}, {lead.get('postal_code')} {lead.get('city')}",
            "Département": lead.get("department"), "Région": lead.get("region") or "—",
            "Dirigeant": lead.get("director_name") or "—",
            "Source de la donnée": lead.get("source"),
        }
        st.table(pd.DataFrame(info.items(), columns=["Champ", "Valeur"]).astype(str))

    # --- 2. Contacts trouvés ------------------------------------------------
    contacts = db.get_contacts(lead_id)
    st.subheader("📞 2. Contacts trouvés")
    if contacts:
        cdf = pd.DataFrame(contacts)[["type", "value", "source_name", "source_url", "reliability_score", "verified_at"]]
        cdf.columns = ["Type", "Valeur", "Source", "URL source", "Fiabilité /100", "Vérifié le"]
        st.dataframe(cdf, width="stretch", hide_index=True)
    else:
        st.warning(
            "Contact direct introuvable pour l'instant. Alternatives : courrier postal à "
            "l'adresse du siège, formulaire via plateforme, message LinkedIn au dirigeant, "
            "recherche manuelle recommandée."
        )

    # --- 3. Analyse digitale -------------------------------------------------
    audit = db.get_audit(lead_id)
    st.subheader("🌐 3. Analyse digitale")
    if audit:
        extra = audit.get("extra") or {}
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Site web", "Oui ✅" if audit.get("has_website") else "Non ❌")
        gbp_value = "Oui" if audit.get("has_google_business") else "Non"
        if audit.get("google_rating"):
            gbp_value += f" ({audit['google_rating']}⭐, {audit.get('google_reviews_count') or 0} avis)"
        b2.metric("Google Business", gbp_value)
        socials = [n for n, k in [("Instagram", "has_instagram"), ("Facebook", "has_facebook"), ("LinkedIn", "has_linkedin")] if audit.get(k)]
        b3.metric("Réseaux sociaux", ", ".join(socials) or "Aucun")
        b4.metric("Présence digitale", f"{audit.get('digital_presence_score') or '—'}/100")
        if audit.get("website_url"):
            st.write(f"Site : {audit['website_url']} (qualité : {audit.get('website_quality_score') or '?'}/100)")
        detail_bits = []
        if extra.get("photos_quality"):
            detail_bits.append(f"Photos : {extra['photos_quality']}")
        if extra.get("branding_quality"):
            detail_bits.append(f"Branding : {extra['branding_quality']}")
        if extra.get("has_reservation_system") is not None:
            detail_bits.append(f"Réservation en ligne : {'oui' if extra['has_reservation_system'] else 'non'}")
        if extra.get("has_online_menu") is not None:
            detail_bits.append(f"Menu en ligne : {'oui' if extra['has_online_menu'] else 'non'}")
        if extra.get("has_quote_form") is not None:
            detail_bits.append(f"Formulaire de devis : {'oui' if extra['has_quote_form'] else 'non'}")
        if detail_bits:
            st.write(" · ".join(detail_bits))
        if audit.get("notes"):
            st.caption(f"📝 {audit['notes']}")
    else:
        st.info("Pas encore d'audit — lancez l'enquête IA.")

    # --- 4 & 5. Mauvais points / Bons points ---------------------------------
    col_w, col_s = st.columns(2)
    with col_w:
        st.subheader("⚠️ 4. Mauvais points")
        weaknesses = (audit or {}).get("weaknesses") or []
        if weaknesses:
            for w in weaknesses:
                sev = {"haute": "🔴", "moyenne": "🟠", "basse": "🟡"}.get(w.get("severity", ""), "•")
                st.markdown(f"{sev} **{w.get('problem')}**")
                if w.get("business_impact"):
                    st.caption(f"Impact : {w['business_impact']}")
                if w.get("solution"):
                    st.caption(f"💡 Opportunité : {w['solution']}")
        else:
            st.caption("Aucun point faible détecté (ou lead non enrichi).")
    with col_s:
        st.subheader("✨ 5. Bons points")
        strengths = (audit or {}).get("strengths") or []
        if strengths:
            for s in strengths:
                st.markdown(f"✅ **{s.get('point')}**")
                if s.get("flattery"):
                    st.caption(f"💬 « {s['flattery']} »")
        else:
            st.caption("Aucun bon point identifié (ou lead non enrichi).")

    # --- 6. Opportunité commerciale ------------------------------------------
    st.subheader("💼 6. Opportunité commerciale")
    opp = db.get_opportunity(lead_id)
    if opp:
        st.markdown(f"**Offre principale :** {opp.get('main_offer')}")
        if opp.get("secondary_offers"):
            st.markdown("**Offres secondaires :** " + ", ".join(opp["secondary_offers"]))
        o1, o2 = st.columns(2)
        o1.metric("Prix potentiel estimé", opp.get("estimated_value") or "—")
        o2.metric("Urgence commerciale", f"{opp.get('urgency_score') or '—'}/100")
        if opp.get("sales_angle"):
            st.caption(f"🎯 Angle d'approche : {opp['sales_angle']}")
    else:
        st.caption("Pas encore d'opportunité — lancez l'enquête IA.")

    # --- 7. Sous-scores --------------------------------------------------------
    st.subheader("🧮 7. Scores")
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Contact", f"{lead.get('score_contact') if lead.get('score_contact') is not None else '—'}/100")
    s2.metric("Besoin digital", f"{lead.get('score_digital_need') if lead.get('score_digital_need') is not None else '—'}/100")
    s3.metric("Urgence", f"{lead.get('score_urgency') if lead.get('score_urgency') is not None else '—'}/100")
    s4.metric("Facilité de vente", f"{lead.get('score_ease') if lead.get('score_ease') is not None else '—'}/100")

    # --- 8. Messages de prospection -------------------------------------------
    st.subheader("✉️ 8. Messages de prospection")
    messages = db.get_messages(lead_id)
    if messages:
        labels = {"email": "📧 Email", "sms": "📱 SMS", "appel": "📞 Script d'appel",
                  "dm": "💬 DM Instagram / LinkedIn", "courte": "⚡ Version courte",
                  "pro": "👔 Version professionnelle"}
        tabs = st.tabs([labels.get(m["channel"], m["channel"]) for m in messages])
        for tab, m in zip(tabs, messages):
            with tab:
                st.code(m["message"], language=None)
                st.caption("Cliquez sur l'icône en haut à droite du bloc pour copier.")
    else:
        st.caption("Pas encore de messages — lancez l'enquête IA.")

    # --- Sources & historique ---------------------------------------------------
    sources = db.get_search_sources(lead_id)
    if sources:
        with st.expander(f"🔎 Sources consultées ({len(sources)})"):
            for s in sources:
                st.markdown(f"- [{s.get('title') or s.get('url')}]({s.get('url')}) — requête : `{s.get('query') or '?'}`")

    history = db.get_contact_history(lead_id)
    if history:
        with st.expander(f"📜 Historique des contacts ({len(history)})"):
            hdf = pd.DataFrame(history)[["contacted_at", "channel", "status_after", "note"]]
            hdf.columns = ["Date", "Canal", "Statut après", "Note"]
            st.dataframe(hdf, width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# Page : Réglages
# ---------------------------------------------------------------------------

def page_settings():
    st.header("⚙️ Réglages")
    st.markdown(
        """
### Clés API nécessaires

| Clé | Rôle | Où l'obtenir |
|---|---|---|
| `ANTHROPIC_API_KEY` | Enquête IA + recherche web + messages | [console.anthropic.com](https://console.anthropic.com) |
| `PAPPERS_API_TOKEN` | Import des nouvelles entreprises (recommandé) | [pappers.fr/api](https://www.pappers.fr/api) |
| `INSEE_API_KEY` | Import via Sirene (alternative gratuite) | [portail-api.insee.fr](https://portail-api.insee.fr) |

**Sur Streamlit Cloud** : Settings → Secrets, puis collez :

```toml
ANTHROPIC_API_KEY = "sk-ant-..."
PAPPERS_API_TOKEN = "..."
INSEE_API_KEY = "..."
```

**En local** : variables d'environnement du même nom.

### Bonnes pratiques intégrées
- Pas de scraping agressif : uniquement des APIs officielles et la recherche web
  Anthropic (limitée à ~8 recherches par lead).
- Chaque contact est stocké avec sa **source, son URL et un score de fiabilité** ;
  l'agent a interdiction d'inventer des emails ou téléphones.
- Niveau de confiance des données indiqué sur chaque fiche (sûre / probable / à vérifier).
- Bouton **« Ne plus contacter »** + historique complet des prises de contact.
- Aucun envoi automatique : l'outil est un **assistant de prospection semi-automatique**,
  vous copiez/collez les messages vous-même.
        """
    )
    st.divider()
    st.subheader("🗑️ Maintenance")
    if st.button("Vider tous les leads (irréversible)"):
        with db.get_conn() as conn:
            for table in ["contacted_history", "search_sources", "outreach_messages",
                          "opportunities", "audits", "contacts", "tasks", "leads"]:
                conn.execute(f"DELETE FROM {table}")
        st.success("Base vidée.")


if page == "📥 Importer des leads":
    page_import()
elif page == "📊 Tableau de bord":
    page_dashboard()
elif page == "🔍 Fiche lead":
    page_detail()
else:
    page_settings()
