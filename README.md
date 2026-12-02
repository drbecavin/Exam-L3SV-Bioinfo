# L3SV-Bioinfo-ProgrammationPython — Site TEST (annales, cours, TP)

Dépôt : [`drbecavin/Exam-L3SV-Bioinfo`](https://github.com/drbecavin/Exam-L3SV-Bioinfo) · Site : https://drbecavin.github.io/Exam-L3SV-Bioinfo/lab/index.html

Site **public, ouvert toute l'année** : annales, cours et TP. L'examen est dans un **dépôt séparé** (dossier `L3SV-Bioinfo-ProgrammationPython-exam`), pour que les étudiant·e·s qui travaillent dans Chrome n'aient, le jour J, ni cache ni vieux notebooks venus de ce site.

Bibliothèques : numpy, pandas, matplotlib, biopython et seaborn (préchargées ; seaborn est embarqué dans le site).

## Contenu

```
content/                      → tout ce qui est publié (annales, Cours/, TP/, données)
jupyter-lite.json             → préchargement des bibliothèques
jupyter_lite_config.json      → seaborn embarqué dans le site (absent de Pyodide)
requirements.txt, .github/workflows/deploy.yml → build et déploiement GitHub Pages
```

⚠️ Tout ce qui est dans `content/` est **public**, corrigés et données compris.

## Mettre à jour

```bash
git add -A && git commit -m "Mise à jour" && git push
```

Après une modification de la configuration, un navigateur qui a déjà ouvert le site peut garder l'ancienne version : il faut supprimer les données du site (ou *Help → Clear Browser Data*, après avoir téléchargé ses notebooks).

## Tester en local

```bash
pip install -r requirements.txt
jupyter lite build --contents content --output-dir dist
python -m http.server -d dist 8000   # puis http://localhost:8000/lab/index.html
```
