"""Siembra respuestas de la encuesta de satisfacción laboral para los jugadores sintéticos de la demo.

Uso, desde api/ (usa DATABASE_URL):

    .venv/bin/python scripts/sembrar_satisfaccion.py            # escribe
    .venv/bin/python scripts/sembrar_satisfaccion.py --ver      # solo cuenta; no escribe

Solo toca servidores con `sintetico = true` (los siembra `scripts/sembrar_sinteticos.py`). Las respuestas salen de
`app/panel/sinteticos.py`: coherentes con la historia de práctica de cada jugador (primera encuesta tras su primer
día de práctica, luego cada 4 semanas; quien practica con más constancia mejora un poco más). Es idempotente: cada
respuesta tiene un id fijo (uuid5 del jugador y la ronda) y se inserta con `on conflict do nothing`; correrlo otra
vez solo agrega las rondas que ya llegaron. El panel las muestra con el aviso «Datos sintéticos de demostración».
"""

import argparse
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

API = Path(__file__).resolve().parents[1]
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects.postgresql import insert  # noqa: E402

from app.db.modelos import EncuestaSatisfaccion, Servidor  # noqa: E402
from app.panel.sinteticos import satisfaccion  # noqa: E402

ESPACIO = uuid.UUID("6f1d2a8e-3c4b-4e5f-9a7b-8c9d0e1f2a3b")  # fijo: los ids de las respuestas no cambian

CONSULTA_SINTETICOS = select(Servidor.id).where(Servidor.sintetico.is_(True))


def filas(servidor_ids: list[uuid.UUID], ahora: datetime) -> list[dict]:
    salida = []
    for servidor_id in servidor_ids:
        for ronda, r in enumerate(satisfaccion(str(servidor_id), ahora)):
            salida.append({
                "id": uuid.uuid5(ESPACIO, f"{servidor_id}:{ronda}"),
                "servidor_id": servidor_id,
                "preparado": r.preparado,
                "valorado": r.valorado,
                "satisfecho": r.satisfecho,
                "omitida": r.omitida,
                "creado": r.creado,
            })
    return salida


def sentencia(lote: list[dict]):
    return insert(EncuestaSatisfaccion.__table__).values(lote).on_conflict_do_nothing(index_elements=["id"])


def sembrar(conexion, ahora: datetime, escribir: bool = True) -> tuple[int, int]:
    """Devuelve (jugadores sintéticos, respuestas nuevas o por escribir)."""
    ids = list(conexion.execute(CONSULTA_SINTETICOS).scalars())
    todas = filas(ids, ahora)
    if not escribir or not todas:
        return len(ids), len(todas)
    nuevas = 0
    for i in range(0, len(todas), 500):
        nuevas += conexion.execute(sentencia(todas[i : i + 500])).rowcount or 0
    return len(ids), nuevas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ver", action="store_true", help="solo cuenta; no escribe")
    args = p.parse_args(argv)

    from app.db.sesion import motor

    ahora = datetime.now(UTC)
    with motor().begin() as conexion:
        jugadores, respuestas = sembrar(conexion, ahora, escribir=not args.ver)
    if jugadores == 0:
        print("No hay servidores sintéticos. Corre antes scripts/sembrar_sinteticos.py.")
        return 1
    verbo = "por escribir" if args.ver else "nuevas"
    print(f"{jugadores} jugadores sintéticos, {respuestas} respuestas de la encuesta {verbo}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
