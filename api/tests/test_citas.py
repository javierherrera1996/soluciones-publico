from app.preguntas.citas import cita_en_texto, fuentes_verificadas, normalizar

DOC = (
    "Protocolo de atención a personas alteradas.\n"
    "El servidor debe mantener la calma, escuchar sin interrumpir y\n"
    "reconocer la emoción de la ciudadanía antes de dar la información del trámite."
)


def test_normaliza_espacios_comillas_guiones_y_mayusculas():
    assert normalizar("  «Escuchar”  sin\n\tinterrumpir — ya ") == '"escuchar" sin interrumpir - ya'


def test_une_palabras_cortadas_al_final_de_linea():
    assert normalizar("aten-\nción") == "atención"


def test_encuentra_la_cita_aunque_cambien_los_saltos_de_linea_y_las_mayusculas():
    assert cita_en_texto("escuchar sin interrumpir y reconocer la emoción", DOC)
    assert cita_en_texto("«Mantener la calma, escuchar sin interrumpir».", DOC)


def test_no_acepta_otra_palabra_otra_tilde_ni_citas_cortas():
    assert not cita_en_texto("escuchar sin interrumpir y validar la emoción", DOC)
    assert not cita_en_texto("reconocer la emocion de la ciudadania", DOC)
    assert not cita_en_texto("la calma", DOC)
    assert not cita_en_texto(None, DOC)
    assert not cita_en_texto("escuchar sin interrumpir", None)


def test_fuentes_verificadas_compara_solo_las_de_documento():
    docs = {"d1": DOC}
    buena = {"tipo": "documento", "documento_id": "d1", "referencia": "Doc", "texto": "mantener la calma, escuchar sin interrumpir"}
    inventada = {**buena, "texto": "mantener la calma y llamar a seguridad de inmediato"}
    sin_doc = {**buena, "documento_id": "no-existe"}
    manual = {"tipo": "manual", "referencia": "Manual V3, cap. III, p. 60", "texto": "cualquier cosa"}
    assert fuentes_verificadas([buena, manual], docs.get)
    assert not fuentes_verificadas([buena, inventada], docs.get)
    assert not fuentes_verificadas([sin_doc], docs.get)
    assert not fuentes_verificadas([], docs.get)
    assert fuentes_verificadas([manual], docs.get)
