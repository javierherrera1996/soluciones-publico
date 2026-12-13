"""2SLS, ITT y primera etapa en numpy (HAC-34, SPEC §8.5): con datos simulados de efecto conocido, el 2SLS lo
recupera dentro de su IC y el MCO simple queda sesgado cuando quien más practica ya venía mejorando."""

import numpy as np
import pytest

from app.impacto.estimacion import SinDatosSuficientes, controles, dos_etapas, estimar, mco

EFECTO = 0.004  # cada práctica sube el resultado en 0,004
ENTIDADES = ("General", "Movilidad", "Hacienda", "Salud", "Educación")


def simular(n: int, semilla: int, seleccion: float = 0.05):
    """Z al azar; D sube con Z (cumplimiento imperfecto) y con la motivación u; Y_t sube con D y también con u
    (eso es la selección: confunde al MCO, no al 2SLS)."""
    rng = np.random.default_rng(semilla)
    z = rng.random(n) < 0.5
    u = rng.normal(size=n)
    cumple = rng.random(n) < 0.7
    grupos = [ENTIDADES[i % 5] for i in range(n)]
    efecto_entidad = np.array([{"General": 0.03, "Movilidad": -0.02}.get(g, 0.0) for g in grupos])
    d = rng.poisson(np.exp(np.log(20) + 0.4 * u + 0.6 * (z & cumple)))
    y0 = 0.4 + 0.05 * u + rng.normal(0, 0.08, n)
    y = 0.1 + 0.8 * y0 + EFECTO * d + seleccion * u + efecto_entidad + rng.normal(0, 0.05, n)
    return y, d, z, y0, grupos


def test_el_2sls_recupera_el_efecto_y_el_mco_esta_sesgado():
    y, d, z, y0, grupos = simular(5000, semilla=7)
    e = estimar(y, d, z, y0, grupos)
    assert e.n == 5000 and e.n_z1 + e.n_z0 == 5000
    assert e.efecto.ic_bajo < EFECTO < e.efecto.ic_alto
    assert e.efecto.valor == pytest.approx(EFECTO, abs=0.001)
    # El MCO se lleva lo de la motivación: se pasa del efecto y el verdadero queda fuera de su IC.
    assert e.mco.valor > EFECTO * 1.3
    assert not (e.mco.ic_bajo < EFECTO < e.mco.ic_alto)
    # Instrumento fuerte: la invitación sube la práctica y la F pasa de 10 de lejos.
    assert e.primera_etapa.valor > 5 and e.f_primera_etapa > 100 and e.f_robusta > 100
    # ITT ≈ primera etapa × efecto (forma reducida = π · β).
    assert e.itt.valor == pytest.approx(e.primera_etapa.valor * e.efecto.valor, rel=0.05)


def test_sin_seleccion_el_mco_y_el_2sls_coinciden():
    y, d, z, y0, grupos = simular(5000, semilla=11, seleccion=0.0)
    e = estimar(y, d, z, y0, grupos)
    assert e.mco.ic_bajo < EFECTO < e.mco.ic_alto
    assert e.efecto.ic_bajo < EFECTO < e.efecto.ic_alto


def test_el_ic_cubre_el_efecto_en_casi_todas_las_muestras():
    # 200 personas, como la demo: en 40 muestras, el IC al 95 % debe cubrir el efecto unas 38 veces.
    cubre = 0
    for semilla in range(40):
        e = estimar(*simular(200, semilla=100 + semilla))
        cubre += e.efecto.ic_bajo < EFECTO < e.efecto.ic_alto
    assert cubre >= 34


def test_dos_etapas_sin_controles_es_el_estimador_de_wald():
    # Con solo la constante, β = cov(Z, Y) / cov(Z, D): diferencia de promedios en Y sobre diferencia en D.
    z = np.array([1, 1, 1, 1, 0, 0, 0, 0], dtype=float)
    d = np.array([6, 5, 7, 6, 2, 3, 1, 2], dtype=float)  # 24 contra 8: +4 prácticas por persona con Z=1
    y = np.array([0.9, 0.8, 1.0, 0.9, 0.5, 0.6, 0.4, 0.5])  # 3,6 contra 2,0: +0,4 por persona
    unos = np.ones(8)
    beta, ee = dos_etapas(y, np.column_stack([unos, d]), np.column_stack([unos, z]))
    assert beta[1] == pytest.approx(0.4 / 4)
    assert ee[1] > 0


def test_mco_da_los_coeficientes_de_minimos_cuadrados():
    rng = np.random.default_rng(3)
    X = np.column_stack([np.ones(50), rng.normal(size=50), rng.normal(size=50)])
    y = X @ np.array([1.0, 2.0, -0.5]) + rng.normal(0, 0.1, 50)
    beta, ee_hc1, ee_clasico = mco(y, X)
    np.testing.assert_allclose(beta, np.linalg.lstsq(X, y, rcond=None)[0])
    assert np.all(ee_hc1 > 0) and np.all(ee_clasico > 0)


def test_controles_llevan_la_base_y_una_columna_por_entidad_menos_una():
    w = controles([0.1, 0.2, 0.3], ["Salud", "General", None])
    # Entidades ordenadas: "" (sin entidad), General, Salud; la primera es la referencia.
    np.testing.assert_allclose(w, [[0.1, 0, 1], [0.2, 1, 0], [0.3, 0, 0]])


def test_sin_datos_suficientes():
    y, d, z, y0, grupos = simular(200, semilla=1)
    with pytest.raises(SinDatosSuficientes):
        estimar(y[:15], d[:15], z[:15], y0[:15], grupos[:15])  # menos de 20 personas
    with pytest.raises(SinDatosSuficientes):
        estimar(y, d, [True] * 195 + [False] * 5, y0, grupos)  # menos de 10 sin invitación
    with pytest.raises(SinDatosSuficientes):
        estimar(y, [5] * 200, z, y0, grupos)  # nadie practicó distinto
    with pytest.raises(ValueError):
        estimar(y, d[:-1], z, y0, grupos)
