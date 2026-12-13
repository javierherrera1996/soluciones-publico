"""Acceso a la base de los juegos con IA (HAC-47 a 52): conversaciones, Tradúcelo claro y el uso de la IA.

Consultas pequeñas sobre la `Session` de la solicitud. Nada aquí confirma la transacción salvo `confirmar()` y
`soltar()`: la ruta decide cuándo. Las escrituras van con las tablas (Core), no con objetos del ORM.
En las pruebas se reemplaza con `app.dependency_overrides` por uno en memoria con los mismos métodos.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from app.agentes.costo import Uso
from app.db.modelos import (
    Caso,
    Conversacion,
    Dominio,
    FraseTraducelo,
    IntentoTraducelo,
    TurnoConversacion,
    UsoIa,
)
from app.db.sesion import obtener_sesion
from app.practica.repositorio import RepositorioPractica

CONVERSACIONES, TURNOS, INTENTOS, USO_IA = (
    m.__table__ for m in (Conversacion, TurnoConversacion, IntentoTraducelo, UsoIa)
)


@dataclass(frozen=True)
class FilaCaso:
    id: str
    titulo: str
    canal: str
    habilidades: list[str]
    enunciado: str
    perfil: dict[str, Any] | None
    dificultad_b: float
    fuentes: list[dict[str, Any]]
    orden: int


@dataclass(frozen=True)
class FilaConversacion:
    id: UUID
    servidor_id: UUID
    caso_id: str
    habilidad_id: str | None
    momento: str | None
    estado: str
    animo: int
    calificacion: dict[str, Any] | None


@dataclass(frozen=True)
class FilaTurno:
    n: int
    autor: str
    texto: str
    animo: int | None


@dataclass(frozen=True)
class FilaFrase:
    id: str
    titulo: str
    contexto: str
    frase_funcionario: str
    problemas: list[str]
    datos_obligatorios: list[str]
    version_clara: str
    tiempo_s: int
    habilidades: list[str]
    dificultad_b: float
    fuentes: list[dict[str, Any]]
    orden: int


COLUMNAS_CASO = (Caso.id, Caso.titulo, Caso.canal, Caso.habilidades, Caso.enunciado, Caso.perfil,
                 Caso.dificultad_b, Caso.fuentes, Caso.orden)
COLUMNAS_FRASE = (FraseTraducelo.id, FraseTraducelo.titulo, FraseTraducelo.contexto,
                  FraseTraducelo.frase_funcionario, FraseTraducelo.problemas, FraseTraducelo.datos_obligatorios,
                  FraseTraducelo.version_clara, FraseTraducelo.tiempo_s, FraseTraducelo.habilidades,
                  FraseTraducelo.dificultad_b, FraseTraducelo.fuentes, FraseTraducelo.orden)
COLUMNAS_CONVERSACION = (Conversacion.id, Conversacion.servidor_id, Conversacion.caso_id, Conversacion.habilidad_id,
                         Conversacion.momento, Conversacion.estado, Conversacion.animo, Conversacion.calificacion)


def _caso(fila: Any) -> FilaCaso:
    id_, titulo, canal, habilidades, enunciado, perfil, b, fuentes, orden = fila
    return FilaCaso(id_, titulo, canal, list(habilidades), enunciado, perfil, float(b), list(fuentes or []), orden)


def _frase(fila: Any) -> FilaFrase:
    (id_, titulo, contexto, frase, problemas, datos, clara, tiempo_s, habilidades, b, fuentes, orden) = fila
    return FilaFrase(id_, titulo, contexto, frase, list(problemas), list(datos), clara, tiempo_s, list(habilidades),
                     float(b), list(fuentes or []), orden)


class RepositorioJuegosIA:
    def __init__(self, sesion: Session):
        self.sesion = sesion
        self._practica = RepositorioPractica(sesion)

    # La persona ------------------------------------------------------------------------------------

    def servidor_de(self, perfil_id: UUID, bloquear: bool = False) -> UUID | None:
        return self._practica.servidor_de(perfil_id, bloquear)

    def crear_servidor(self, perfil_id: UUID, alias: str) -> UUID:
        return self._practica.crear_servidor(perfil_id, alias)

    def thetas(self, servidor_id: UUID) -> dict[str, float]:
        """El Elo de la persona por habilidad (tabla `dominio`), para elegir un caso de su nivel."""
        consulta = select(Dominio.habilidad_id, Dominio.theta).where(Dominio.servidor_id == servidor_id)
        return {h: float(t) for h, t in self.sesion.execute(consulta).all()}

    def rubrica(self) -> list[dict[str, Any]] | None:
        return self._practica.rubrica()

    # Uso de la IA y topes --------------------------------------------------------------------------

    def gasto_desde(self, desde: datetime) -> float:
        consulta = select(func.coalesce(func.sum(UsoIa.costo_usd), 0)).where(UsoIa.creado >= desde)
        return float(self.sesion.execute(consulta).scalar_one())

    def registrar_usos(self, perfil_id: UUID, juego: str, usos: list[Uso], creado: datetime) -> None:
        if not usos:
            return
        filas = [
            {"perfil_id": perfil_id, "juego": juego, "agente": u.agente, "modelo": u.modelo,
             "tokens_entrada": u.tokens_entrada, "tokens_salida": u.tokens_salida, "costo_usd": u.costo_usd,
             "creado": creado}
            for u in usos
        ]
        self.sesion.execute(insert(USO_IA), filas)

    def conversaciones_desde(self, servidor_id: UUID, desde: datetime) -> int:
        consulta = select(func.count()).select_from(Conversacion).where(
            Conversacion.servidor_id == servidor_id, Conversacion.creado >= desde
        )
        return int(self.sesion.execute(consulta).scalar_one())

    def intentos_traducelo_desde(self, servidor_id: UUID, desde: datetime) -> int:
        consulta = select(func.count()).select_from(IntentoTraducelo).where(
            IntentoTraducelo.servidor_id == servidor_id, IntentoTraducelo.creado >= desde
        )
        return int(self.sesion.execute(consulta).scalar_one())

    # Conversación ----------------------------------------------------------------------------------

    def casos(self) -> list[FilaCaso]:
        return [_caso(f) for f in self.sesion.execute(select(*COLUMNAS_CASO).order_by(Caso.orden)).all()]

    def caso(self, caso_id: str) -> FilaCaso | None:
        fila = self.sesion.execute(select(*COLUMNAS_CASO).where(Caso.id == caso_id)).first()
        return _caso(fila) if fila else None

    def veces_por_caso(self, servidor_id: UUID) -> dict[str, int]:
        consulta = (
            select(Conversacion.caso_id, func.count())
            .where(Conversacion.servidor_id == servidor_id)
            .group_by(Conversacion.caso_id)
        )
        return {caso_id: int(n) for caso_id, n in self.sesion.execute(consulta).all()}

    def crear_conversacion(self, servidor_id: UUID, caso_id: str, habilidad_id: str | None, momento: str | None,
                           animo: int, creado: datetime) -> UUID:
        sentencia = insert(CONVERSACIONES).values(
            servidor_id=servidor_id, caso_id=caso_id, habilidad_id=habilidad_id, momento=momento, animo=animo,
            creado=creado,
        )
        return self.sesion.execute(sentencia.returning(CONVERSACIONES.c.id)).scalar_one()

    def conversacion(self, conversacion_id: UUID, servidor_id: UUID, bloquear: bool = False) -> FilaConversacion | None:
        """La conversación, solo si es de esa persona. Con `bloquear`, bloquea su fila hasta confirmar."""
        consulta = select(*COLUMNAS_CONVERSACION).where(
            Conversacion.id == conversacion_id, Conversacion.servidor_id == servidor_id
        )
        if bloquear:
            consulta = consulta.with_for_update()
        fila = self.sesion.execute(consulta).first()
        return FilaConversacion(*fila) if fila else None

    def turnos(self, conversacion_id: UUID) -> list[FilaTurno]:
        consulta = (
            select(TurnoConversacion.n, TurnoConversacion.autor, TurnoConversacion.texto, TurnoConversacion.animo)
            .where(TurnoConversacion.conversacion_id == conversacion_id)
            .order_by(TurnoConversacion.n)
        )
        return [FilaTurno(*f) for f in self.sesion.execute(consulta).all()]

    def agregar_turno(self, conversacion_id: UUID, n: int, autor: str, texto: str, animo: int | None,
                      creado: datetime) -> None:
        self.sesion.execute(insert(TURNOS).values(
            conversacion_id=conversacion_id, n=n, autor=autor, texto=texto, animo=animo, creado=creado
        ))

    def actualizar_animo(self, conversacion_id: UUID, animo: int) -> None:
        self.sesion.execute(update(CONVERSACIONES).where(CONVERSACIONES.c.id == conversacion_id).values(animo=animo))

    def guardar_calificacion(self, conversacion_id: UUID, calificacion: dict[str, Any], cerrado: datetime) -> None:
        self.sesion.execute(
            update(CONVERSACIONES)
            .where(CONVERSACIONES.c.id == conversacion_id)
            .values(estado="calificada", calificacion=calificacion, cerrado=cerrado)
        )

    # Tradúcelo claro -------------------------------------------------------------------------------

    def frases(self) -> list[FilaFrase]:
        consulta = select(*COLUMNAS_FRASE).order_by(FraseTraducelo.orden)
        return [_frase(f) for f in self.sesion.execute(consulta).all()]

    def frase(self, frase_id: str) -> FilaFrase | None:
        fila = self.sesion.execute(select(*COLUMNAS_FRASE).where(FraseTraducelo.id == frase_id)).first()
        return _frase(fila) if fila else None

    def veces_por_frase(self, servidor_id: UUID) -> dict[str, int]:
        consulta = (
            select(IntentoTraducelo.frase_id, func.count())
            .where(IntentoTraducelo.servidor_id == servidor_id)
            .group_by(IntentoTraducelo.frase_id)
        )
        return {frase_id: int(n) for frase_id, n in self.sesion.execute(consulta).all()}

    def crear_intento(self, servidor_id: UUID, frase_id: str, texto: str, segundos: float | None,
                      momento: str | None, calificacion: dict[str, Any], creado: datetime) -> UUID:
        sentencia = insert(INTENTOS).values(
            servidor_id=servidor_id, frase_id=frase_id, texto=texto, segundos=segundos, momento=momento,
            calificacion=calificacion, creado=creado,
        )
        return self.sesion.execute(sentencia.returning(INTENTOS.c.id)).scalar_one()

    # Transacción -----------------------------------------------------------------------------------

    def soltar(self) -> None:
        """Termina la transacción de lectura antes de llamar a la IA, para no tener una conexión del pooler
        ocupada mientras el modelo piensa."""
        self.sesion.commit()

    def confirmar(self) -> None:
        self.sesion.commit()


def repositorio_juegos_ia(sesion: Session = Depends(obtener_sesion)) -> RepositorioJuegosIA:
    """Dependencia de FastAPI. Comparte la sesión con `repositorio_motor` en la misma solicitud."""
    return RepositorioJuegosIA(sesion)
