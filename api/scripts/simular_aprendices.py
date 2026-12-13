"""Simula aprendices sintéticos y compara el motor adaptativo con un orden fijo de retos (HAC-43, SPEC §8.4).

Uso, desde api/:

    .venv/bin/python scripts/simular_aprendices.py                       # 200 aprendices, 40 sesiones
    .venv/bin/python scripts/simular_aprendices.py --aprendices 50 --sesiones 30 --semilla 7
    .venv/bin/python scripts/simular_aprendices.py --salida /tmp/resultado.json

Escribe `contenido/simulacion/resultado.json` (formato `aprendizaje_simulacion`) y una copia igual en
`web/src/panel/simulacion.json`, que el panel de aprendizaje (/admin/aprendizaje) muestra como la gráfica «Motor
adaptativo contra orden fijo» (el servidor de desarrollo de Vite no sirve archivos de `contenido/`; una prueba
revisa que las dos copias sean iguales). Con `--salida` solo escribe ese archivo. No se conecta a la base ni a
ningún modelo de lenguaje: cada aprendiz responde según su dominio real oculto (ver app/gamificacion/simulador.py).
Con la misma semilla, el resultado es siempre el mismo.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

API = Path(__file__).resolve().parents[1]
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

from app.gamificacion.simulador import ConfigSimulacion, simular  # noqa: E402

SALIDA = API.parent / "contenido" / "simulacion" / "resultado.json"
COPIA_WEB = API.parent / "web" / "src" / "panel" / "simulacion.json"


def main(argv: list[str] | None = None) -> int:
    defecto = ConfigSimulacion()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--aprendices", type=int, default=defecto.aprendices)
    p.add_argument("--sesiones", type=int, default=defecto.sesiones)
    p.add_argument("--retos-por-sesion", type=int, default=defecto.retos_por_sesion)
    p.add_argument("--semilla", type=int, default=defecto.semilla)
    p.add_argument("--salida", type=Path, default=None)
    args = p.parse_args(argv)
    if args.aprendices < 1 or args.sesiones < 1 or args.retos_por_sesion < 1:
        p.error("--aprendices, --sesiones y --retos-por-sesion deben ser 1 o más")

    cfg = ConfigSimulacion(
        aprendices=args.aprendices, sesiones=args.sesiones, retos_por_sesion=args.retos_por_sesion, semilla=args.semilla
    )

    def avance(i: int, total: int) -> None:
        if i == total or i % 25 == 0:
            print(f"  {i}/{total} aprendices", file=sys.stderr)

    resultado = {"generado": date.today().isoformat(), **simular(cfg, avance)}
    texto = json.dumps(resultado, ensure_ascii=False, indent=2) + "\n"
    destinos = [args.salida] if args.salida else [SALIDA, COPIA_WEB]
    for destino in destinos:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8")
    for clave, e in resultado["estrategias"].items():
        s = e["sesiones_hasta_dominar"]
        print(f"{e['nombre']}: mediana {s['mediana']} sesiones, {s['dominaron_pct']} % dominó todo, "
              f"error del BKT al final {e['error_bkt_final']}")
    print(resultado["conclusion"])
    print("Guardado en " + " y ".join(str(d) for d in destinos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
