#!/usr/bin/env bash
# À lancer APRÈS l'examen : retire l'examen du site (il reste dans l'historique Git).
set -euo pipefail
cd "$(dirname "$0")"
[ -d content/examen ] || { echo "Aucun examen publié."; exit 0; }
git rm -r -q content/examen
git commit -m "Retrait de l'examen"
git push
echo "Examen retiré du site (mise à jour dans environ 2 minutes)."
