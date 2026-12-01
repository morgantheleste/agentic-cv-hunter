import sqlite3
import pandas as pd
from jobspy import scrape_jobs

DB_PATH = "jobs_history.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            job_url TEXT PRIMARY KEY,
            company TEXT,
            title TEXT,
            score INTEGER,
            status TEXT,
            pdf_folder TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def deja_traitee(job_url: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM applications WHERE job_url = ?", (job_url,))
    res = c.fetchone()
    conn.close()
    return res is not None

def enregistrer_offre(job_url: str, company: str, title: str, score: int, status: str, pdf_folder: str = ""):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO applications (job_url, company, title, score, status, pdf_folder)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (job_url, company, title, score, status, pdf_folder))
    conn.commit()
    conn.close()

def chercher_nouvelles_offres(requete: str = "Stage Fin d'études Data Science MLOps AI", lieu: str = "France", max_offres: int = 5):
    init_db()
    print(f"🔎 [Agent Chasseur] Recherche d'offres pour '{requete}' ({lieu})...")
    
    jobs: pd.DataFrame = scrape_jobs(
        site_name=["indeed", "linkedin"],
        search_term=requete,
        location=lieu,
        results_wanted=max_offres,
        hours_old=72, # Offres des 3 derniers jours
        country_indeed="France",
        linkedin_fetch_description=True # Important pour récupérer le texte complet sur LinkedIn
    )

    nouvelles_offres = []
    for _, row in jobs.iterrows():
        url = str(row.get("job_url", ""))
        description = str(row.get("description", ""))
        
        if not url or not description or description == "nan":
            continue
            
        if not deja_traitee(url):
            nouvelles_offres.append({
                "url": url,
                "entreprise": str(row.get("company", "Entreprise")),
                "titre": str(row.get("title", "Stage Ingénieur")),
                "description_complete": f"Entreprise : {row.get('company')}\nTitre : {row.get('title')}\nLieu : {row.get('location')}\nDescription :\n{description}"
            })

    print(f"{len(nouvelles_offres)} nouvelle(s) offre(s) non traitée(s) trouvée(s).")
    return nouvelles_offres