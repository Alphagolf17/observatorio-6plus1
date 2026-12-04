"""Prepara una instantánea no publicable hasta superar la verificación integral."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from calendario_radar import FERIADOS, NY, last_closed_day
from validar_zip import LIMIT_BYTES, need, verify

DIRECTORIES = ("output", "historico", "historico_multiactivo", "registro_senales")


def expected_session(cutoff):
    need(cutoff.utcoffset() is not None, "Hora de corte sin zona")
    need(cutoff.astimezone(NY).year in FERIADOS, "Calendario de Nueva York no verificado")
    session = last_closed_day("SPY", cutoff)
    need(session is not None, "No se pudo determinar el último cierre")
    return session.isoformat()


def stage(root, destination, cutoff):
    session = expected_session(cutoff)
    root, destination = root.resolve(), destination.absolute()
    need(not destination.exists() and not destination.is_symlink(),
         "El destino de publicación ya existe")
    need(not destination.resolve().is_relative_to(root),
         "El destino de publicación debe estar fuera del origen")
    with TemporaryDirectory(prefix="observatorio-", dir=destination.parent) as temp:
        temp = Path(temp)
        candidate = temp / "candidate"
        candidate.mkdir()
        size = 0
        with ZipFile(temp / "check.zip", "x", ZIP_DEFLATED) as bundle:
            for folder in DIRECTORIES:
                source = root / folder
                need(source.is_dir() and not source.is_symlink(), f"Directorio no válido: {folder}")
                (candidate / folder).mkdir()
                for path in sorted(source.rglob("*")):
                    rel = path.relative_to(root)
                    need(not path.is_symlink(), f"Enlace no permitido: {rel}")
                    need(not any(part.startswith(".") for part in rel.parts), f"Ruta oculta: {rel}")
                    if path.is_dir():
                        continue
                    need(path.is_file(), f"Entrada no regular: {rel}")
                    size += path.stat().st_size
                    need(size <= LIMIT_BYTES, "Instantánea supera límite descomprimido")
                    snapshot = candidate / rel
                    snapshot.parent.mkdir(parents=True, exist_ok=True)
                    copyfile(path, snapshot)
                    bundle.write(snapshot, rel.as_posix())
        result = verify(temp / "check.zip", session)
        candidate.rename(destination)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origen", type=Path, default=Path.cwd())
    parser.add_argument("--destino", type=Path, required=True)
    parser.add_argument("--corte", required=True, help="ISO 8601 con zona, capturado antes de recopilar")
    args = parser.parse_args()
    try:
        print(json.dumps(stage(args.origen, args.destino, datetime.fromisoformat(args.corte)),
                         ensure_ascii=False))
    except (OSError, ValueError) as err:
        parser.exit(2, f"PUBLICACIÓN BLOQUEADA: {err}\n")


if __name__ == "__main__":
    main()
