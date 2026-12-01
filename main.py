import os
import sys
import json
import argparse
from typing import List, TypedDict, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_anthropic import ChatAnthropic
from langgraph.graph import StateGraph, END
from pdf_generator import generer_pdfs_candidature
import asyncio
from scraper import chercher_nouvelles_offres, enregistrer_offre
from applicator import postuler_sur_le_web
import subprocess

load_dotenv(override=True)

api_key = os.getenv("ANTHROPIC_API_KEY")
if not api_key:
    raise ValueError("ERREUR : ANTHROPIC_API_KEY est introuvable dans ton fichier .env !")

llm = ChatAnthropic(
    model="claude-sonnet-5-5",
    api_key=api_key
)

# --- 1. SCHÉMAS PYDANTIC FIDÈLES À TON CV TOOLKIT ---

class SkillCategory(BaseModel):
    category: str = Field(description="Category name, e.g. 'Machine & Deep Learning', 'Data & Cloud', etc.")
    skills: str = Field(description="Comma-separated skills, using both acronym and full form for matched keywords")

class SelectedProject(BaseModel):
    title: str
    subtitle: str
    period: str
    bullets: List[str] = Field(description="2 to 3 bullets for this project")

class JobAnalysis(BaseModel):
    entreprise: str = Field(description="Company name")
    titre_poste: str = Field(description="Exact job title from the posting")
    langue_offre: str = Field(description="'en' or 'fr' depending on the job posting language")
    score_pertinence: int = Field(description="Match score out of 100")
    top_10_keywords: List[str] = Field(description="Top 10 hard-skill keywords from the job posting")
    variante_summary_choisie: str = Field(description="ID of the summary variant chosen (A_ML_DL to H_AI_Engineer_Agents_LLM)")
    inclure_projet_agentique: bool = Field(description="True ONLY IF the posting mentions LLMs, AI Agents, GenAI, NLP, or AI automation")
    projets_retenus_ids: List[str] = Field(description="Exactly 2 project IDs from projects_bank best fitting the offer")
    raison_go_nogo: str = Field(description="Short justification of the score and project selection")

class TailoredApplication(BaseModel):
    headline_cv: str = Field(description="Format: '[Exact Job Title] | 6-month end-of-studies internship starting March 2027'")
    professional_summary: str = Field(description="Adapted summary variant (in English to match the master CV) swapping in the top 2 keywords")
    ordered_skills: List[SkillCategory] = Field(description="The 5 skill categories reordered so the most requested category comes first")
    selected_kmutt_bullets: List[str] = Field(description="3 to 4 bullets from KMUTT bullet_bank ordered by relevance to the offer")
    selected_projects: List[SelectedProject] = Field(description="The 2 selected projects formatted for the CV (keep CV to 1 page)")
    objet_mail: str = Field(description="Email subject / Cover letter title (in the language of the job posting)")
    lettre_motivation: str = Field(description="Full cover letter (3 paragraphs, written in the language of the job posting: French if 'fr', English if 'en')")

# --- 2. ÉTAT DU GRAPHE ---

class AgentState(TypedDict):
    offre_brute: str
    profil_candidat: dict
    analyse: Optional[JobAnalysis]
    candidature: Optional[TailoredApplication]

# --- 3. NOEUDS DES AGENTS ---

def agent_analyste(state: AgentState):
    print("[Agent Analyste] Extraction des 10 mots-clés et sélection de la stratégie Toolkit...")
    structured_llm = llm.with_structured_output(JobAnalysis, method="json_schema")
    
    prompt = f"""
    You are an expert technical recruiter applying Morgan Theleste's CV Tailoring Toolkit.
    Analyze the job posting against the candidate's master profile.
    
    CRITICAL RULES FOR PROJECT SELECTION (choose exactly 2 projects from projects_bank):
    - Set `inclure_projet_agentique = True` and select `agentic_cv_hunter` ONLY IF the job posting explicitly relates to LLMs, AI Agents, Generative AI, NLP, LangChain/LangGraph, or AI/Python workflow automation.
    - Otherwise, set `inclure_projet_agentique = False` and pick the best 2 projects among `phishml`, `esports_mlops`, `lua_chess_engine`, or `tipe_water_droplets`.
    
    CANDIDATE MASTER PROFILE:
    {json.dumps(state['profil_candidat'], ensure_ascii=False)}
    
    JOB POSTING:
    {state['offre_brute']}
    """
    resultat = structured_llm.invoke(prompt)
    return {"analyse": resultat}

def agent_redacteur(state: AgentState):
    analyse = state["analyse"]
    print(f"[Agent Rédacteur] Adaptation du CV pour {analyse.entreprise} (Score: {analyse.score_pertinence}/100 | Projet Agentique inclus: {analyse.inclure_projet_agentique})...")
    structured_llm = llm.with_structured_output(TailoredApplication, method="json_schema")
    
    prompt = f"""
    Apply Morgan Theleste's 5-Minute Tailoring Routine strictly:
    1. Headline: Use exact job title '{analyse.titre_poste} | 6-month end-of-studies internship starting March 2027'.
    2. Summary: Start from variant '{analyse.variante_summary_choisie}' and weave in the top 2 keywords from {analyse.top_10_keywords} that Morgan actually has in his profile.
    3. KMUTT Experience: Pick the 4 best bullets from `professional_experience.bullet_bank` ordered by relevance.
    4. Skills & Highlighting: Reorder the 5 categories from `technical_skills_default` so the most relevant category is first. Use both acronym and full form (e.g., 'Machine Learning (ML)'). Wrap ONLY the 5 to 8 most critical matching keywords from {analyse.top_10_keywords} in double asterisks (e.g., **FastAPI**, **XGBoost**, **SLURM**) in the Skills section and in 1 or 2 key metrics/tools per bullet point so a human recruiter spots them in 5 seconds. Do NOT over-bold.
    5. Projects: Include ONLY the 2 projects matching IDs {analyse.projets_retenus_ids}. NEVER present PhishML as a deployed application.
    6. Cover Letter: Write a compelling, concrete 3-paragraph cover letter in {'French' if analyse.langue_offre == 'fr' else 'English'}. If `inclure_projet_agentique` is True, briefly mention building the multi-agent LangGraph/Claude pipeline in the cover letter as proof of hands-on Agentic AI engineering.
    
    MASTER PROFILE:
    {json.dumps(state['profil_candidat'], ensure_ascii=False)}
    
    JOB POSTING:
    {state['offre_brute']}
    """
    resultat = structured_llm.invoke(prompt)
    return {"candidature": resultat}

def verifier_pertinence(state: AgentState):
    if state["analyse"].score_pertinence >= 60:
        return "rediger"
    print(f"Offre écartée ({state['analyse'].score_pertinence}/100 : {state['analyse'].raison_go_nogo})")
    return "ignorer"

async def lancer_campagne_candidatures():
    with open("master_profile.json", "r", encoding="utf-8") as f:
        mon_profil = json.load(f)

    # 1. L'Agent Chasseur récupère les offres récentes sur Internet
    offres = chercher_nouvelles_offres(
        requete="Stage Data Science Machine Learning MLOps",
        lieu="France",
        max_offres=3 # Commence avec 3 offres pour tester
    )

    for offre in offres:
        print("\n" + "="*70)
        print(f"🏢 Analyse de : {offre['entreprise']} — {offre['titre']}")
        print(f"🔗 URL : {offre['url']}")

        etat_initial = {
            "offre_brute": offre["description_complete"],
            "profil_candidat": mon_profil,
            "analyse": None,
            "candidature": None
        }

        # 2. Le graphe d'agents (Analyste + Rédacteur) évalue et adapte le CV
        resultat = app.invoke(etat_initial)
        analyse = resultat["analyse"]

        if not resultat.get("candidature"):
            enregistrer_offre(offre["url"], offre["entreprise"], offre["titre"], analyse.score_pertinence, "IGNORED")
            continue

        # 3. Compilation du CV (1 page Auto-Fit) et de la Lettre en PDF
        dossier_pdfs = generer_pdfs_candidature(mon_profil, analyse, resultat["candidature"])
        print(f"📄 PDF prêts dans : ./{dossier_pdfs}/")

        # 4. Demande de confirmation rapide avant de lancer l'Agent Navigateur
        choix = input(f"🚀 Lancer l'Agent Navigateur pour postuler chez {offre['entreprise']} (Score: {analyse.score_pertinence}/100) ? [o/n] : ")
        if choix.lower() == 'o':
            await postuler_sur_le_web(
                job_url=offre["url"],
                dossier_pdfs=dossier_pdfs,
                profil=mon_profil,
                objet_mail=resultat["candidature"].objet_mail,
                lettre_texte=resultat["candidature"].lettre_motivation,
                auto_submit=False # Passe à True quand tu as 100% confiance
            )
            enregistrer_offre(offre["url"], offre["entreprise"], offre["titre"], analyse.score_pertinence, "APPLIED", dossier_pdfs)
        else:
            enregistrer_offre(offre["url"], offre["entreprise"], offre["titre"], analyse.score_pertinence, "SAVED_PDF_ONLY", dossier_pdfs)


# --- 4. WORKFLOW ---

workflow = StateGraph(AgentState)
workflow.add_node("analyste", agent_analyste)
workflow.add_node("redacteur", agent_redacteur)
workflow.set_entry_point("analyste")
workflow.add_conditional_edges("analyste", verifier_pertinence, {"rediger": "redacteur", "ignorer": END})
workflow.add_edge("redacteur", END)
app = workflow.compile()

# --- 5. EXÉCUTION ---

def mode_offre_unique():
    """Mode manuel : analyse l'offre collée dans offre.txt et génère le pack PDF."""
    with open("master_profile.json", "r", encoding="utf-8") as f:
        mon_profil = json.load(f)

    if not os.path.exists("offre.txt"):
        with open("offre.txt", "w", encoding="utf-8") as f:
            f.write("Colle ici le texte complet de l'offre de stage (Entreprise, Titre, Description)...")
        print("📝 Fichier 'offre.txt' créé ! Colle ton annonce dedans et relance 'python main.py'.")
        return

    with open("offre.txt", "r", encoding="utf-8") as f:
        offre_texte = f.read().strip()

    if not offre_texte or offre_texte.startswith("Colle ici"):
        print("⚠️ Ton fichier 'offre.txt' est vide. Colle une annonce dedans, sauvegarde et relance !")
        return

    etat_initial = {
        "offre_brute": offre_texte,
        "profil_candidat": mon_profil,
        "analyse": None,
        "candidature": None
    }

    resultat_final = app.invoke(etat_initial)
    analyse = resultat_final["analyse"]

    print("\n" + "=" * 65)
    print(f"🏢 Entreprise : {analyse.entreprise} | Poste : {analyse.titre_poste}")
    print(f"📊 Score de compatibilité : {analyse.score_pertinence}/100")
    print(f"💡 Avis de l'analyste : {analyse.raison_go_nogo}")
    print("=" * 65)

    if resultat_final.get("candidature"):
        dossier = generer_pdfs_candidature(mon_profil, analyse, resultat_final["candidature"])
        print("\n✅ Pack PDF généré avec succès !")
        print(f"🎯 Mots-clés injectés : {', '.join(analyse.top_10_keywords)}")
        print(f"🧩 Projets retenus : {analyse.projets_retenus_ids}")
        print(f"📂 Dossier : ./{dossier}/")

        # Ouvre le dossier dans le Finder (macOS uniquement)
        if sys.platform == "darwin":
            subprocess.run(["open", dossier])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline multi-agents de candidature")
    parser.add_argument(
        "--campaign", action="store_true",
        help="Mode campagne : scrape les offres, adapte le CV, puis propose de postuler (avec validation humaine)."
    )
    args = parser.parse_args()

    if args.campaign:
        asyncio.run(lancer_campagne_candidatures())
    else:
        mode_offre_unique()
