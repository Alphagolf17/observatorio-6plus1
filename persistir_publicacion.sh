#!/usr/bin/env bash
# Comprobar el checkout contra una copia validada, sin reescribir otros cambios.
set -euo pipefail

mode="${1:?Indica comprobar o persistir}"
snapshot="${2:?Indica la instantánea validada}"
[[ "$mode" == comprobar || "$mode" == persistir ]] || exit 2
[[ -d "$snapshot/output" ]] || exit 2

git fetch origin refs/heads/main
if [[ "$(git rev-parse HEAD)" != "$(git rev-parse FETCH_HEAD)" ]]; then
  echo "main cambió desde el inicio: no se persisten resultados de otra versión" >&2
  exit 2
fi

for folder in historico historico_multiactivo registro_senales; do
  diff -qr "$snapshot/$folder" "$folder"
done

[[ "$mode" == persistir ]] || exit 0

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- historico/ historico_multiactivo/ registro_senales/
# En un checkout limpio de Actions nunca hay otros ficheros en el índice.
while IFS= read -r -d '' path; do
  case "$path" in
    historico/*|historico_multiactivo/*|registro_senales/*) ;;
    *) echo "Cambios ajenos a la publicación: $path" >&2; exit 2 ;;
  esac
done < <(git diff --cached --name-only -z)
if ! git diff --cached --quiet; then
  git commit -m "Actualizar historicos y senales 6+1"
  # Sin force: otro commit aparecido tras el fetch impide la escritura.
  git push origin HEAD:refs/heads/main
else
  echo "Sin cambios en los historicos"
fi
