# L3SV-Bioinfo-ProgrammationPython — Examen Python (JupyterLite)

Dépôt : [`drbecavin/Exam-L3SV-Bioinfo`](https://github.com/drbecavin/Exam-L3SV-Bioinfo)

Site JupyterLite : Python s'exécute dans le navigateur, sans serveur.
Bibliothèques : numpy, pandas, matplotlib et biopython (préchargées), seaborn (embarqué dans le site, installé par `%pip install seaborn`, sans accès à PyPI).

**Adresse une fois publié :** `https://drbecavin.github.io/Exam-L3SV-Bioinfo/lab/index.html`

## Contenu

```
content/                      → énoncé et données, visibles par les étudiant·e·s
jupyter-lite.json             → préchargement des bibliothèques
jupyter_lite_config.json      → seaborn embarqué dans le site (absent de Pyodide)
requirements.txt              → dépendances du build
.github/workflows/deploy.yml  → build et déploiement automatiques sur GitHub Pages
```

⚠️ Ne mettez **jamais** de corrigé dans ce dépôt : il est public, historique Git compris.

## Mise en ligne

1. Dépôt GitHub : `git@github.com:drbecavin/Exam-L3SV-Bioinfo.git`
2. Depuis ce dossier :
   ```bash
   git init -b main
   git add .
   git commit -m "Examen L3SV-Bioinfo-ProgrammationPython"
   git remote add origin git@github.com:drbecavin/Exam-L3SV-Bioinfo.git
   git push -u origin main
   ```
3. Sur GitHub : **Settings → Pages → Build and deployment → Source : GitHub Actions**. Relancez ensuite le workflow si besoin (onglet *Actions → Run workflow*). Le build prend environ 2 minutes.

## Le jour de l'examen

- Publiez l'énoncé au dernier moment : préparez sur une branche `preparation` et fusionnez dans `main` juste avant l'épreuve.
- Testez sur un poste de la salle, sans navigation privée. Python et les bibliothèques sont téléchargés depuis le CDN jsDelivr : le réseau de la salle doit y donner accès.
- Chaque étudiant·e a sa propre copie, enregistrée dans son navigateur. Rien ne vous revient automatiquement : en fin d'épreuve, *File → Download* puis dépôt du fichier `.ipynb` sur Moodle.
- Si vous corrigez l'énoncé pendant l'épreuve, les copies déjà enregistrées ne seront pas mises à jour : annoncez la correction à l'oral.

## Tester en local

```bash
pip install -r requirements.txt
jupyter lite build --contents content --output-dir dist
python -m http.server -d dist 8000   # puis http://localhost:8000/lab/index.html
```
