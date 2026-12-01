import os
import glob
import asyncio
from browser_use import Agent, Browser, BrowserProfile, ChatAnthropic
from dotenv import load_dotenv

load_dotenv(override=True)


async def postuler_sur_le_web(job_url: str, dossier_pdfs: str, profil: dict,
    objet_mail: str, lettre_texte: str, auto_submit: bool = False):
    pdfs = glob.glob(os.path.join(os.path.abspath(dossier_pdfs), "*.pdf"))
    chemin_cv = next((p for p in pdfs if "_CV_" in p), None)
    chemin_lm = next((p for p in pdfs if "_CoverLetter_" in p), None)

    if not chemin_cv:
        raise FileNotFoundError(f"Aucun CV (_CV_) trouvé dans {dossier_pdfs}")

    c = profil["contact"]

    llm_nav = ChatAnthropic(
        model="claude-sonnet-4-6",
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    browser = Browser(
    browser_profile=BrowserProfile(
        executable_path=os.getenv("CHROME_PATH", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        user_data_dir=os.path.expanduser("~/.browseruse/profil_candidatures"),
        headless=False,
        )
    )

    instruction_finale = (
        "Clique sur le bouton final d'envoi (Submit / Envoyer ma candidature)."
        if auto_submit else
        "NE CLIQUE PAS sur le bouton final 'Submit/Envoyer'. Arrête-toi dès que tous les champs "
        "sont remplis et les PDF uploadés pour que je valide visuellement."
    )

    def url(s): return s if s.startswith("http") else f"https://{s}"

    ligne_lm = (f"- Champ Lettre de motivation (fichier) : téléverse '{chemin_lm}'"
                if chemin_lm else "- Pas de fichier de lettre de motivation à téléverser.")

    tache = f"""
    Va sur l'offre d'emploi suivante : {job_url}

    Ton objectif est de remplir le formulaire de candidature pour Morgan Theleste avec ces informations exactes :
    - Prénom (First Name) : Morgan
    - Nom (Last Name) : Theleste
    - Email : {c['email']}
    - Téléphone : {c['phone']}
    - Ville / Localisation : {c['location']}
    - LinkedIn : {url(c['linkedin'])}
    - GitHub / Portfolio : {url(c['github'])}
    - École / Université : SeaTech (Université de Toulon - Groupe INP)
    - Disponibilité / Date de début : Mars 2027 (Stage de fin d'études de 6 mois)
    - Autorisation de travail en France / UE : Oui (Citoyen français, pas besoin de parrainage visa)

    Fichiers à téléverser (Upload) :
    - Champ CV / Resume : téléverse le fichier exact '{chemin_cv}'
    {ligne_lm}
    - Si la lettre de motivation est demandée dans une zone de texte (textarea), colle ce texte :
    {lettre_texte}

    {instruction_finale}
    """

    print(f"🌐 [Agent Navigateur] Ouverture de {job_url} et remplissage du formulaire...")
    agent = Agent(
        task=tache,
        llm=llm_nav,
        browser_session=browser,
        available_file_paths=[p for p in (chemin_cv, chemin_lm) if p],
    )

    try:
        await agent.run(max_steps=30)

        if not auto_submit:
            await asyncio.to_thread(
                input,
                "\n⏸️ Formulaire rempli ! Vérifie la fenêtre, clique sur 'Envoyer', puis [Entrée] ici..."
            )
    finally:
        await browser.kill()  # ou browser.stop() selon ta version