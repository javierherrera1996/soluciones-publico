"""Arma el panel de aprendizaje con las personas reales y, si se piden, los jugadores sintéticos de la demo."""

import csv
import io
from datetime import datetime
from typing import Literal

from app.gamificacion.reglas import Actividad
from app.panel import sinteticos as gen
from app.panel.agregados import (
    MINIMO_GRUPO,
    Persona,
    dominio_por_dimension,
    dominio_por_habilidad,
    hoy_de,
    indicadores,
    juegos,
    por_entidad,
    repasos,
    uso,
)
from app.panel.esquemas import PanelAprendizaje, Sinteticos
from app.panel.repositorio import RepositorioPanel

AVISO_SINTETICOS = "Datos sintéticos de demostración"
OpcionSinteticos = Literal["incluir", "excluir"]


def panel(repo: RepositorioPanel, ahora: datetime, sinteticos: OpcionSinteticos = "incluir") -> PanelAprendizaje:
    hoy = hoy_de(ahora)
    personas = repo.personas_reales()
    actividades: dict[str, list[Actividad]] = dict(repo.actividades(p.clave for p in personas))
    dominios = dict(repo.dominios(p.clave for p in personas))
    logros = dict(repo.logros(p.clave for p in personas))

    falsos: list[Persona] = repo.sinteticos() if sinteticos == "incluir" else []
    if falsos:
        entidades = repo.entidades()
        for p in falsos:
            persona = p if p.entidad else Persona(p.clave, gen.entidad_para(p.clave, entidades), True)
            personas.append(persona)
            actividades[p.clave] = gen.actividades(p.clave, ahora)
            dominios[p.clave] = gen.dominio(p.clave)
            logro = gen.logro(p.clave, actividades[p.clave])
            if logro:
                logros[p.clave] = logro

    habilidades = repo.habilidades()
    # Las encuestas de los sintéticos las siembra api/scripts/sembrar_satisfaccion.py en la base.
    encuestas = repo.encuestas(p.clave for p in personas)
    lista_repasos = repasos(personas, actividades)
    return PanelAprendizaje(
        generado=ahora,
        minimo_grupo=MINIMO_GRUPO,
        sinteticos=Sinteticos(
            incluidos=bool(falsos), personas=len(falsos), aviso=AVISO_SINTETICOS if falsos else None
        ),
        indicadores=indicadores(personas, actividades, logros, encuestas, hoy),
        uso=uso(personas, actividades, hoy),
        entidades=por_entidad(personas, actividades, dominios, habilidades, hoy),
        dimensiones=dominio_por_dimension(personas, dominios, habilidades),
        habilidades=dominio_por_habilidad(personas, dominios, habilidades),
        recordacion=next(r for r in lista_repasos if r.dias == 90),
        repasos=lista_repasos,
        juegos=juegos(personas, actividades, hoy),
    )


PEQUENO = "grupo pequeño"


def _valor(v: object, pequeno: bool) -> object:
    if pequeno:
        return PEQUENO
    return "" if v is None else v


def a_csv(p: PanelAprendizaje) -> str:
    """El panel en CSV (sección, grupo, indicador, valor): solo los agregados que ya muestra el panel."""
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\n")
    w.writerow(["seccion", "grupo", "indicador", "valor"])
    if p.sinteticos.aviso:
        w.writerow(["aviso", "", "datos", p.sinteticos.aviso])
    w.writerow(["panel", "", "generado", p.generado.isoformat()])
    w.writerow(["panel", "", "minimo_personas_por_grupo", p.minimo_grupo])
    for i in p.indicadores:
        estado = {"dato_real": "dato real", "sinteticos": "datos sintéticos de demostración",
                  "pendiente": "pendiente de medir"}[i.estado]
        w.writerow(["indicador_oficial", i.nombre, "valor_" + i.unidad, _valor(i.valor, i.pequeno)])
        w.writerow(["indicador_oficial", i.nombre, "denominador", i.denominador_texto])
        w.writerow(["indicador_oficial", i.nombre, "periodo", i.periodo])
        w.writerow(["indicador_oficial", i.nombre, "estado", estado])
        if i.nota:
            w.writerow(["indicador_oficial", i.nombre, "nota", i.nota])
    m = p.uso.activo_mensual
    for indicador, valor in (
        ("personas_registradas", m.personas),
        ("personas_activas_30_dias", m.personas_activas),
        ("uso_activo_mensual_pct", m.porcentaje),
        ("practican_3_dias_o_mas_pct", m.habito_pct),
        ("racha_media_dias", m.racha_media),
    ):
        w.writerow(["uso", "ultimos_30_dias", indicador, _valor(valor, m.pequeno)])
    for s in p.uso.semanas:
        w.writerow(["uso", f"semana_{s.semana.isoformat()}", "personas_activas", _valor(s.personas_activas, s.pequeno)])
    for e in p.entidades:
        for indicador, valor in (
            ("personas", e.personas),
            ("activas_7_dias", e.activas_semana),
            ("practicas_7_dias", e.practicas_semana),
            ("practicas_por_persona_activa", e.practicas_por_persona),
            ("habilidad_mas_debil", e.habilidad_mas_debil),
        ):
            w.writerow(["entidad", e.entidad, indicador, _valor(valor, e.pequeno)])
    for d in p.dimensiones:
        for indicador, valor in (("personas", d.personas), ("p_dominio", d.p_dominio), ("dominada_pct", d.dominadas_pct)):
            w.writerow(["dimension", d.nombre, indicador, _valor(valor, d.pequeno)])
    for h in p.habilidades:
        for indicador, valor in (("personas", h.personas), ("p_dominio", h.p_dominio), ("dominada_pct", h.dominadas_pct)):
            w.writerow(["habilidad", h.nombre, indicador, _valor(valor, h.pequeno)])
    for r in p.repasos:
        for indicador, valor in (("respuestas", r.respuestas), ("personas", r.personas), ("aciertos_pct", r.aciertos_pct)):
            w.writerow(["recordacion", f"repaso_{r.dias}_dias", indicador, _valor(valor, r.pequeno)])
    for j in p.juegos:
        for indicador, valor in (("partidas_30_dias", j.partidas), ("personas_30_dias", j.personas)):
            w.writerow(["juego", j.nombre, indicador, _valor(valor, j.pequeno)])
    return salida.getvalue()
