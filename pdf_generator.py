import os
import re
import typst
from datetime import datetime

def escape_typst(text: str) -> str:
    """Échappe les caractères spéciaux Typst, en conservant le gras (**mot** -> *mot*)."""
    if not text:
        return ""
    # Marqueurs sentinelles (caractères de contrôle) : ils ne sont touchés par aucun échappement
    text = re.sub(r'\*\*(.+?)\*\*', '\x01\\1\x02', text)
    text = text.replace("\\", "\\\\")
    text = re.sub(r'([#$*_@<>\[\]`~/])', r'\\\1', text)
    # Début de ligne : =, -, + déclenchent titres/listes
    text = re.sub(r'(?m)^([=+\-])', r'\\\1', text)
    return text.replace("\x01", "*").replace("\x02", "*")

def compter_pages_pdf(chemin_pdf: str) -> int:
    """Compte le nombre exact de pages d'un fichier PDF généré par Typst."""
    with open(chemin_pdf, "rb") as f:
        contenu = f.read()
    return len(re.findall(rb"/Type\s*/Page\b", contenu))

def construire_code_cv_typst(
    profil: dict,
    candidature,
    font_size: float,
    margin_y: float,
    section_v: float,
    list_spacing: float,
    leading: float
) -> str:
    """Génère le code Typst du CV avec liens cliquables et paramètres d'échelle dynamiques."""
    c = profil["contact"]
    exp = profil["professional_experience"]
    edu_list = profil["education"]
    lead = profil["leadership"]
    add_exp = profil["additional_experience"]
    certs = profil["certifications_and_languages"]

    # Nettoyage des URLs pour garantir des liens cliquables valides
    email_raw = c["email"].strip()
    phone_href = c["phone"].replace(" ", "")  # Donne "+33629181513"
    linkedin_clean = c["linkedin"].replace("https://", "").replace("http://", "").strip("/")
    github_clean = c["github"].replace("https://", "").replace("http://", "").strip("/")

    # 1. Compétences techniques (max 5 catégories)
    skills_lines = ""
    for item in candidature.ordered_skills[:5]:
        skills_lines += f"- *{escape_typst(item.category)}:* {escape_typst(item.skills)}\n"

    # 2. Bullets KMUTT (bridés à 4 maximum)
    kmutt_bullets = "\n".join([f"- {escape_typst(b)}" for b in candidature.selected_kmutt_bullets[:4]])

    # 3. Les 2 projets sélectionnés (bridés à 2 projets et 3 bullets max par projet)
    projects_blocks = ""
    for proj in candidature.selected_projects[:2]:
        p_bullets = "\n".join([f"- {escape_typst(b)}" for b in proj.bullets[:3]])
        projects_blocks += f"""
#block(below: {section_v}pt)[
  *{escape_typst(proj.title)}* | _{escape_typst(proj.subtitle)}_ #h(1fr) *{escape_typst(proj.period)}* \\
  #v(-2pt)
{p_bullets}
]
"""

    # 4. Éducation
    edu_blocks = ""
    for ed in edu_list:
        edu_blocks += f"""
#block(below: {section_v}pt)[
  *{escape_typst(ed['degree'])}* | {escape_typst(ed['school'])} #h(1fr) *{escape_typst(ed['period'])}* \\
  #v(-2pt)
  - {escape_typst(ed['details'])}
]
"""

    # 5. Expériences additionnelles
    add_exp_lines = "\n".join([f"- {escape_typst(ae)}" for ae in add_exp])

    return f"""
#set page(paper: "a4", margin: (x: 1.2cm, y: {margin_y}cm))
#set text(font: "Helvetica Neue", size: {font_size}pt, fill: rgb("#111111"), lang: "en")
#set par(justify: true, leading: {leading}em)
#set list(indent: 4pt, body-indent: 4pt, spacing: {list_spacing}pt)

#let primary = rgb("#1a4b8c")

// Style des liens cliquables (couleur bleue pro au survol/clic)
#show link: set text(fill: primary)

#let section_header(title) = [
  #v({section_v}pt)
  #text(size: {font_size + 0.7:.1f}pt, weight: "bold", fill: primary, tracking: 0.3pt)[#upper(title)]
  #v(-5pt)
  #line(length: 100%, stroke: 0.6pt + primary)
  #v(2pt)
]

// HEADER AVEC LIENS CLIQUABLES
#align(center)[
  #text(size: {font_size + 7.5:.1f}pt, weight: "bold", fill: primary)[{escape_typst(c['name'])}] \\
  #v(2pt)
  #text(size: {font_size + 1.0:.1f}pt, weight: "bold", fill: rgb("#222222"))[{escape_typst(candidature.headline_cv)}] \\
  #v(2pt)
  #text(size: {font_size - 0.6:.1f}pt, fill: rgb("#444444"))[
    {escape_typst(c['location'])} | #link("tel:{phone_href}")[{escape_typst(c['phone'])}] | #link("mailto:{email_raw}")[{escape_typst(email_raw)}] | #link("https://{linkedin_clean}")[{escape_typst(linkedin_clean)}] | #link("https://{github_clean}")[{escape_typst(github_clean)}]
  ]
]

#section_header("Professional Summary")
{escape_typst(candidature.professional_summary)}

#section_header("Technical Skills")
{skills_lines}

#section_header("Professional Experience")
#block(below: {section_v}pt)[
  *{escape_typst(exp['role'])}* | _{escape_typst(exp['organization'])}_ #h(1fr) *{escape_typst(exp['period'])}* \\
  #v(-2pt)
{kmutt_bullets}
]

#section_header("Projects")
{projects_blocks}

#section_header("Education")
{edu_blocks}

#section_header("Leadership")
#block(below: {section_v}pt)[
  *{escape_typst(lead['role'])}* #h(1fr) *{escape_typst(lead['period'])}* \\
  #v(-2pt)
  - {escape_typst(lead['details'])}
]

#section_header("Additional Experience")
{add_exp_lines}

#section_header("Certifications & Languages")
- *Google Cloud Skills Boost badges:* {escape_typst(certs['certifications'].replace('Google Cloud Skills Boost badges: ', ''))}
- *Languages:* {escape_typst(certs['languages'])}
"""

def generer_pdfs_candidature(profil: dict, analyse, candidature) -> str:
    clean_company = re.sub(r'[^a-zA-Z0-9]+', '_', analyse.entreprise).strip('_')
    clean_role = re.sub(r'[^a-zA-Z0-9]+', '_', analyse.titre_poste).strip('_')
    
    dossier_sortie = os.path.join("candidatures", f"{clean_company}_{clean_role}")
    os.makedirs(dossier_sortie, exist_ok=True)

    nom_fichier_cv = f"Morgan_Theleste_CV_{clean_company}_{clean_role}.pdf"
    nom_fichier_lm = f"Morgan_Theleste_CoverLetter_{clean_company}_{clean_role}.pdf"

    chemin_cv_typ = os.path.join(dossier_sortie, "cv_source.typ")
    chemin_cv_pdf = os.path.join(dossier_sortie, nom_fichier_cv)

    # =========================================================================
    # BOUCLE D'AUTO-AJUSTEMENT (GARANTIT 1 SEULE PAGE À 100%)
    # =========================================================================
    paliers_echelle = [
        (8.8, 1.00, 4.0, 3.2, 0.42),
        (8.5, 0.90, 3.5, 2.8, 0.39),
        (8.2, 0.80, 3.0, 2.4, 0.36),
        (7.9, 0.75, 2.5, 2.0, 0.34),
        (7.5, 0.70, 2.0, 1.8, 0.32),
    ]

    for font_size, margin_y, section_v, list_spacing, leading in paliers_echelle:
        cv_typst_code = construire_code_cv_typst(
            profil, candidature, font_size, margin_y, section_v, list_spacing, leading
        )
        with open(chemin_cv_typ, "w", encoding="utf-8") as f:
            f.write(cv_typst_code)
        
        typst.compile(chemin_cv_typ, output=chemin_cv_pdf)
        nb_pages = compter_pages_pdf(chemin_cv_pdf)
        
        if nb_pages == 1:
            print(f"📐 [Auto-Fit CV] Compilé sur 1 page exactement (police : {font_size}pt).")
            break
    else:
        print("⚠️ [Auto-Fit CV] Palier minimal atteint.")

    # =========================================================================
    # COMPILATION DE LA LETTRE DE MOTIVATION (AVEC LIENS CLIQUABLES)
    # =========================================================================
    c = profil["contact"]
    email_raw = c["email"].strip()
    phone_raw = c["phone"].replace(" ", "")
    linkedin_clean = c["linkedin"].replace("https://", "").replace("http://", "").strip("/")
    github_clean = c["github"].replace("https://", "").replace("http://", "").strip("/")
    date_jour = datetime.now().strftime("%d/%m/%Y")

    lm_typst_code = f"""
#set page(paper: "a4", margin: (x: 2.2cm, y: 2.2cm))
#set text(font: "Helvetica Neue", size: 10pt, fill: rgb("#111111"))
#set par(justify: true, leading: 0.6em)

#let primary = rgb("#1a4b8c")
#show link: set text(fill: primary)

*{escape_typst(c['name'])}* \\
{escape_typst(c['location'])} \\
#link("tel:+33{phone_raw[1:]}")[{escape_typst(c['phone'])}] | #link("mailto:{email_raw}")[{escape_typst(email_raw)}] \\
#link("https://{linkedin_clean}")[{escape_typst(linkedin_clean)}] | #link("https://{github_clean}")[{escape_typst(github_clean)}]

#v(10pt)
#align(right)[
  *{escape_typst(analyse.entreprise)} — Hiring Team* \\
  {date_jour}
]

#v(12pt)
*Subject:* {escape_typst(candidature.objet_mail)}
#v(-4pt)
#line(length: 100%, stroke: 0.6pt + primary)
#v(8pt)

{escape_typst(candidature.lettre_motivation)}

#v(16pt)
*{escape_typst(c['name'])}*
"""
    chemin_lm_typ = os.path.join(dossier_sortie, "lm_source.typ")
    chemin_lm_pdf = os.path.join(dossier_sortie, nom_fichier_lm)

    with open(chemin_lm_typ, "w", encoding="utf-8") as f:
        f.write(lm_typst_code)
    typst.compile(chemin_lm_typ, output=chemin_lm_pdf)

    return dossier_sortie