"""scripts/crear_demo.py (HAC-10, SPEC §14). Supabase Auth se simula con httpx.MockTransport y la base es un
SQLite temporal con las tablas del SPEC §4 que se usan. El disparador crear_perfil se simula en el POST."""

import json
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import create_engine, insert, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Config
from app.db import modelos as m
from app.db import sesion as modulo_sesion
from scripts import crear_demo

CLAVE = "clave-demo-de-prueba-9f3k"
SERVICIO = "llave-de-servicio-de-prueba"
CFG = Config(
    _env_file=None,
    supabase_url="https://abc.supabase.co/",
    supabase_service_role_key=SERVICIO,
    demo_usuario_correo="usuario.demo@ejemplo.test",
    demo_admin_correo="admin.demo@ejemplo.test",
    demo_clave=CLAVE,
    database_url="postgresql://ficticia@localhost/no-se-usa",
)
USUARIO_DEMO, ADMIN_DEMO = "usuario.demo@ejemplo.test", "admin.demo@ejemplo.test"


@pytest.fixture
def motor(tmp_path):
    motor = create_engine(f"sqlite:///{tmp_path / 'base.db'}")
    m.Base.metadata.create_all(motor, tables=[m.Entidad.__table__, m.Servidor.__table__, m.Perfil.__table__,
                                              m.Juego.__table__])
    return motor


def disparador(motor, id_: UUID, correo: str, nombre: str | None) -> None:
    """Lo que hace crear_perfil en Supabase con una cuenta nueva que no está en admins_iniciales."""
    with motor.begin() as c:
        alias = (nombre or "Servidor").split()[0]
        s_id = c.execute(insert(m.Servidor).values(alias=alias).returning(m.Servidor.id)).scalar_one()
        c.execute(insert(m.Juego).values(servidor_id=s_id))
        c.execute(insert(m.Perfil).values(id=id_, correo=correo, nombre=nombre, rol="usuario", proveedor="email",
                                          servidor_id=s_id))


class Supabase:
    """API de administración de Auth simulada. Con `con_disparador`, cada POST crea el perfil como Supabase."""

    def __init__(self, motor, con_disparador: bool = True):
        self.motor, self.con_disparador = motor, con_disparador
        self.pedidas: list[httpx.Request] = []
        self.responder = self.como_supabase  # las pruebas lo cambian para simular fallas

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.pedidas.append(req)
        return self.responder(req)

    def como_supabase(self, req: httpx.Request) -> httpx.Response:
        cuerpo = json.loads(req.content)
        if req.method == "POST":
            id_ = uuid4()
            if self.con_disparador:
                disparador(self.motor, id_, cuerpo["email"], cuerpo["user_metadata"]["full_name"])
            return httpx.Response(200, json={"id": str(id_), "email": cuerpo["email"], "aud": "authenticated"})
        return httpx.Response(200, json={"id": req.url.path.rsplit("/", 1)[1]})


@pytest.fixture
def supabase(motor) -> Supabase:
    return Supabase(motor)


def correr(motor, supabase) -> list[str]:
    with httpx.Client(transport=httpx.MockTransport(supabase)) as cliente, Session(motor) as sesion:
        return crear_demo.ejecutar(CFG, cliente, sesion)


def perfil(motor, correo: str) -> m.Perfil:
    with Session(motor) as s:
        return s.scalars(select(m.Perfil).where(m.Perfil.correo == correo)).one()


def revisar_encabezados(req: httpx.Request) -> None:
    assert req.headers["apikey"] == SERVICIO
    assert req.headers["authorization"] == f"Bearer {SERVICIO}"
    assert req.headers["content-type"] == "application/json"


def test_crea_las_dos_cuentas_y_las_marca(motor, supabase):
    lineas = correr(motor, supabase)

    assert [(r.method, str(r.url)) for r in supabase.pedidas] == [
        ("POST", "https://abc.supabase.co/auth/v1/admin/users"),
        ("POST", "https://abc.supabase.co/auth/v1/admin/users"),
    ]
    cuerpos = [json.loads(r.content) for r in supabase.pedidas]
    assert cuerpos == [
        {"email": USUARIO_DEMO, "password": CLAVE, "email_confirm": True,
         "user_metadata": {"full_name": "Usuario demo"}},
        {"email": ADMIN_DEMO, "password": CLAVE, "email_confirm": True,
         "user_metadata": {"full_name": "Admin demo"}},
    ]
    for r in supabase.pedidas:
        revisar_encabezados(r)

    usuario, admin = perfil(motor, USUARIO_DEMO), perfil(motor, ADMIN_DEMO)
    assert (usuario.rol, usuario.es_demo, usuario.nombre) == ("usuario", True, "Usuario demo")
    assert usuario.proveedor == "email"
    assert (admin.rol, admin.es_demo, admin.nombre) == ("admin", True, "Admin demo")
    assert usuario.servidor_id is not None
    assert admin.servidor_id is not None  # el admin demo conserva el servidor que le creó el disparador

    assert lineas == [
        "Usuario demo: usuario.demo@ejemplo.test creada (rol usuario, es_demo).",
        "Admin demo: admin.demo@ejemplo.test creada (rol admin, es_demo).",
    ]


def test_si_ya_existen_solo_actualiza_clave_y_perfil(motor, supabase):
    id_usuario, id_admin = uuid4(), uuid4()
    disparador(motor, id_usuario, "Usuario.Demo@Ejemplo.test", "Otro nombre")  # el correo se compara sin mayúsculas
    disparador(motor, id_admin, ADMIN_DEMO, "Admin demo")
    with Session(motor) as s:
        servidores_antes = s.scalars(select(m.Servidor.id)).all()

    lineas = correr(motor, supabase)

    assert [(r.method, str(r.url)) for r in supabase.pedidas] == [
        ("PUT", f"https://abc.supabase.co/auth/v1/admin/users/{id_usuario}"),
        ("PUT", f"https://abc.supabase.co/auth/v1/admin/users/{id_admin}"),
    ]
    assert [json.loads(r.content) for r in supabase.pedidas] == [
        {"password": CLAVE, "email_confirm": True, "user_metadata": {"full_name": "Usuario demo"}},
        {"password": CLAVE, "email_confirm": True, "user_metadata": {"full_name": "Admin demo"}},
    ]
    for r in supabase.pedidas:
        revisar_encabezados(r)
    usuario, admin = perfil(motor, "Usuario.Demo@Ejemplo.test"), perfil(motor, ADMIN_DEMO)
    assert (usuario.rol, usuario.es_demo, usuario.nombre) == ("usuario", True, "Usuario demo")
    assert (admin.rol, admin.es_demo) == ("admin", True)
    with Session(motor) as s:
        assert s.scalars(select(m.Servidor.id)).all() == servidores_antes  # no crea servidores de más
    assert all("actualizada" in linea for linea in lineas)

    # Correrlo otra vez deja todo igual.
    correr(motor, supabase)
    assert (perfil(motor, ADMIN_DEMO).rol, perfil(motor, ADMIN_DEMO).es_demo) == ("admin", True)


def test_usuario_demo_que_era_admin_recibe_servidor_y_juego(motor, supabase):
    id_ = uuid4()
    with motor.begin() as c:  # como si su correo estuviera en admins_iniciales: admin y sin servidor
        c.execute(insert(m.Perfil).values(id=id_, correo=USUARIO_DEMO, nombre=None, rol="admin", proveedor="email"))
    correr(motor, supabase)
    usuario = perfil(motor, USUARIO_DEMO)
    assert (usuario.rol, usuario.es_demo) == ("usuario", True)
    with Session(motor) as s:
        assert s.get(m.Servidor, usuario.servidor_id).alias == "Usuario"
        assert s.get(m.Juego, usuario.servidor_id).racha == 0


def test_si_supabase_rechaza_explica_sin_la_clave(motor, supabase):
    existe = {
        "code": 422, "error_code": "email_exists", "msg": "A user with this email address has already been registered",
    }
    supabase.responder = lambda req: httpx.Response(422, json=existe)
    with pytest.raises(crear_demo.ErrorDemo) as e:
        correr(motor, supabase)
    mensaje = str(e.value)
    assert "crear usuario.demo@ejemplo.test (HTTP 422)" in mensaje
    assert "existe en Auth pero no tiene perfil" in mensaje
    assert CLAVE not in mensaje and SERVICIO not in mensaje


@pytest.mark.parametrize(
    "respuesta",
    [
        httpx.Response(401, json={"message": "Invalid API key"}),
        httpx.Response(500, text="error"),
        httpx.Response(200, json={}),  # sin id
    ],
)
def test_otras_fallas_al_crear(motor, supabase, respuesta):
    supabase.responder = lambda req: respuesta
    with pytest.raises(crear_demo.ErrorDemo) as e:
        correr(motor, supabase)
    assert "usuario.demo@ejemplo.test" in str(e.value)
    assert CLAVE not in str(e.value)


def test_sin_disparador_avisa(motor):
    with pytest.raises(crear_demo.ErrorDemo, match="disparador crear_perfil"):
        correr(motor, Supabase(motor, con_disparador=False))


def test_si_falla_la_segunda_la_primera_queda_guardada(motor, supabase):
    def segunda_falla(req):
        if json.loads(req.content).get("email") == ADMIN_DEMO:
            return httpx.Response(500, json={"msg": "Database error"})
        return supabase.como_supabase(req)

    supabase.responder = segunda_falla
    with pytest.raises(crear_demo.ErrorDemo, match="crear admin.demo@ejemplo.test"):
        correr(motor, supabase)
    assert perfil(motor, USUARIO_DEMO).es_demo is True


# main ---------------------------------------------------------------------------------------


def test_main_sin_variables_no_se_conecta(capsys, monkeypatch):
    monkeypatch.setattr(httpx, "Client", lambda *a, **k: pytest.fail("no debía abrir conexiones"))
    assert crear_demo.main([], cfg=Config(_env_file=None, demo_clave=CLAVE)) == 2
    err = capsys.readouterr().err
    faltan = "SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, DEMO_USUARIO_CORREO, DEMO_ADMIN_CORREO, DATABASE_URL"
    assert f"Faltan variables: {faltan}." in err
    assert CLAVE not in err


def test_main_correos_iguales(capsys):
    cfg = CFG.model_copy(update={"demo_admin_correo": "USUARIO.demo@ejemplo.test"})
    assert crear_demo.main([], cfg=cfg) == 2
    assert "deben ser distintos" in capsys.readouterr().err


@pytest.fixture
def main_simulado(monkeypatch, motor, supabase):
    """main con el cliente HTTP simulado y la base SQLite, sin tocar Supabase ni Postgres."""
    Cliente = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **k: Cliente(transport=httpx.MockTransport(supabase), **k))
    monkeypatch.setattr(modulo_sesion, "fabrica", lambda: sessionmaker(bind=motor))
    return supabase


def test_main_completo_no_imprime_claves(main_simulado, capsys, motor):
    assert crear_demo.main([], cfg=CFG) == 0
    salida = capsys.readouterr()
    assert "Usuario demo: usuario.demo@ejemplo.test creada" in salida.out
    assert "Admin demo: admin.demo@ejemplo.test creada" in salida.out
    for secreto in (CLAVE, SERVICIO):
        assert secreto not in salida.out + salida.err
    assert perfil(motor, ADMIN_DEMO).rol == "admin"


def test_main_sin_red(main_simulado, capsys):
    def sin_red(req):
        raise httpx.ConnectError("sin conexión", request=req)

    main_simulado.responder = sin_red
    assert crear_demo.main([], cfg=CFG) == 1
    assert "no hubo respuesta de Supabase (ConnectError)" in capsys.readouterr().err
