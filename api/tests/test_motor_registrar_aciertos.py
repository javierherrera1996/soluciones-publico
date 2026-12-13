"""`registrar_aciertos`: la entrada común de los juegos y casos al BKT."""

import uuid
from datetime import UTC, datetime

from app.motor.bkt import P_L0
from app.motor.selector import EstadoHabilidad
from app.motor.servicio import registrar_aciertos

AHORA = datetime(2026, 12, 12, 15, tzinfo=UTC)


class RepoFalso:
    def __init__(self):
        self.estados: dict[str, EstadoHabilidad] = {}
        self.bloqueadas: list[str] = []

    def estado_para_actualizar(self, servidor_id, habilidad_id):
        self.bloqueadas.append(habilidad_id)
        return self.estados.get(habilidad_id, EstadoHabilidad(P_L0, 0.0, 0, None))

    def guardar_estado(self, servidor_id, habilidad_id, estado, ahora):
        self.estados[habilidad_id] = estado


def test_mueve_cada_habilidad_con_sus_aciertos_y_en_orden():
    repo = RepoFalso()
    cambios = registrar_aciertos(
        repo, uuid.uuid4(), {"lenguaje_claro": [False], "empatia": [True, True], "autocuidado": []}, AHORA
    )
    assert repo.bloqueadas == ["empatia", "lenguaje_claro"]  # orden de id; la que no trae aciertos no se toca
    assert set(cambios) == {"empatia", "lenguaje_claro"}
    antes, despues = cambios["empatia"]
    assert antes == P_L0 and despues > antes
    assert cambios["lenguaje_claro"][1] < 0.5
    assert repo.estados["empatia"].intentos == 2
    assert repo.estados["empatia"].theta == 0.0  # el Elo no cambia en los juegos
