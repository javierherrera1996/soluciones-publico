"""Acceso a datos de /v1/admin/usuarios. Funciones pequeñas que reciben la `Session`; no hacen commit."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, case, func, insert, or_, select, update
from sqlalchemy.orm import Session

from app.admin.esquemas import Conteo, UsuarioAdmin
from app.db import modelos as m
from app.esquemas import Perfil, Rol


def _consulta() -> Select:
    """Perfil con su entidad, racha y última práctica. Sin servidor, entidad, racha y última práctica son null."""
    return (
        select(
            m.Perfil.id,
            m.Perfil.correo,
            m.Perfil.nombre,
            m.Perfil.rol,
            m.Perfil.proveedor,
            m.Perfil.es_demo,
            func.coalesce(m.Perfil.entidad, m.Entidad.nombre).label("entidad"),  # 0015: la que declaró, si hay
            m.Juego.racha,
            m.Juego.ultima_practica,
            m.Perfil.registro_completo_en,
        )
        .select_from(m.Perfil)
        .outerjoin(m.Servidor, m.Servidor.id == m.Perfil.servidor_id)
        .outerjoin(m.Entidad, m.Entidad.id == m.Servidor.entidad_id)
        .outerjoin(m.Juego, m.Juego.servidor_id == m.Perfil.servidor_id)
    )


def _usuario(fila) -> UsuarioAdmin:
    perfil = Perfil(
        id=fila.id,
        correo=fila.correo,
        nombre=fila.nombre,
        rol=fila.rol,
        proveedor=fila.proveedor,
        es_demo=fila.es_demo,
        entidad=fila.entidad,
    )
    return UsuarioAdmin(
        perfil=perfil,
        racha=fila.racha,
        ultima_practica=fila.ultima_practica,
        registro_completo=fila.registro_completo_en is not None,
    )


def consulta_lista(rol: Rol | None = None, q: str | None = None, buscar_correo: bool = True) -> Select:
    """Admins primero; luego por nombre sin distinguir mayúsculas (sin nombre al final) y por correo.
    `q` busca en nombre y correo sin distinguir mayúsculas; `%` y `_` cuentan como letras.
    Con `buscar_correo=False` (cuentas demo) busca solo en el nombre, para no confirmar correos tapados."""
    consulta = _consulta()
    if rol:
        consulta = consulta.where(m.Perfil.rol == rol)
    texto = (q or "").strip()
    if texto:
        en_nombre = m.Perfil.nombre.icontains(texto, autoescape=True)
        consulta = consulta.where(
            or_(en_nombre, m.Perfil.correo.icontains(texto, autoescape=True)) if buscar_correo else en_nombre
        )
    return consulta.order_by(
        case((m.Perfil.rol == "admin", 0), else_=1),
        func.lower(m.Perfil.nombre).asc().nulls_last(),
        m.Perfil.correo,
    )


def tapar_correo(correo: str) -> str:
    """«andrea@correo.co» → «an***@correo.co». Sigue siendo un correo válido para el contrato."""
    usuario, arroba, dominio = correo.partition("@")
    if not arroba:
        return "***"
    return f"{usuario[:2]}***@{dominio}"


NOMBRE_OCULTO = "Persona real (oculta)"


def listar_usuarios(
    sesion: Session, rol: Rol | None = None, q: str | None = None, para_demo: bool = False
) -> list[UsuarioAdmin]:
    """Con `para_demo=True` (la pide una cuenta demo, que es pública) las personas reales salen con el nombre
    oculto y el correo tapado, y la búsqueda solo mira lo que se ve: así no sirve para averiguar si alguien
    está registrado. Las otras cuentas demo se ven completas."""
    if not para_demo:
        return [_usuario(f) for f in sesion.execute(consulta_lista(rol, q)).all()]
    usuarios = [_usuario(f) for f in sesion.execute(consulta_lista(rol)).all()]
    for u in usuarios:
        if not u.perfil.es_demo:
            u.perfil.nombre = NOMBRE_OCULTO
            u.perfil.correo = tapar_correo(u.perfil.correo)
    texto = (q or "").strip().lower()
    if texto:
        usuarios = [u for u in usuarios if u.perfil.es_demo and texto in (u.perfil.nombre or "").lower()]
    return usuarios


def contar_por_rol(sesion: Session) -> Conteo:
    """Cuántas personas hay en total y por rol, sin filtros."""
    por_rol: dict[str, int] = dict(sesion.execute(select(m.Perfil.rol, func.count()).group_by(m.Perfil.rol)).all())
    admin, usuario = por_rol.get("admin", 0), por_rol.get("usuario", 0)
    return Conteo(todos=admin + usuario, admin=admin, usuario=usuario)


def leer_usuario(sesion: Session, id_: UUID) -> UsuarioAdmin | None:
    fila = sesion.execute(_consulta().where(m.Perfil.id == id_)).first()
    return _usuario(fila) if fila else None


@dataclass(frozen=True)
class Persona:
    """Lo que hace falta para cambiar un rol."""

    id: UUID
    nombre: str | None
    rol: str
    servidor_id: UUID | None


def leer_persona_para_cambio(sesion: Session, id_: UUID) -> Persona | None:
    """Lee el perfil y lo bloquea hasta el commit, para que dos cambios a la vez no creen dos servidores."""
    consulta = (
        select(m.Perfil.id, m.Perfil.nombre, m.Perfil.rol, m.Perfil.servidor_id)
        .where(m.Perfil.id == id_)
        .with_for_update()
    )
    fila = sesion.execute(consulta).first()
    return Persona(fila.id, fila.nombre, fila.rol, fila.servidor_id) if fila else None


def alias_de(nombre: str | None) -> str:
    """Nombre de pila, o «Servidor» si no hay nombre (igual que el disparador crear_perfil)."""
    partes = (nombre or "").split()
    return partes[0] if partes else "Servidor"


def crear_servidor(sesion: Session, alias: str) -> UUID:
    """Crea la fila en `servidores` y su fila en `juego`. Devuelve el id del servidor."""
    servidor_id = sesion.execute(insert(m.Servidor).values(alias=alias).returning(m.Servidor.id)).scalar_one()
    sesion.execute(insert(m.Juego).values(servidor_id=servidor_id))
    return servidor_id


def enlazar_servidor(sesion: Session, id_: UUID, servidor_id: UUID) -> None:
    sesion.execute(update(m.Perfil).where(m.Perfil.id == id_).values(servidor_id=servidor_id))


def poner_rol(sesion: Session, id_: UUID, rol: Rol) -> None:
    sesion.execute(update(m.Perfil).where(m.Perfil.id == id_).values(rol=rol))
