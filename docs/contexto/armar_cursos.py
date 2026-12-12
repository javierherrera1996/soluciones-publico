# Arma cursos_ejemplo.json. Cada tarjeta y cada pregunta apunta a una fuente;
# el script copia el texto exacto de la fuente y falla si no la encuentra.
# Uso: python -I -X utf8 armar_cursos.py <manual_indice.json> <motivos.csv> <modelo_seguimiento.txt> <salida.json> [carpeta con páginas de la guía de la OMS]
import csv, json, re, sys, collections

manual_path, motivos_path, modelo_path, salida = sys.argv[1:5]
oms_dir = sys.argv[5] if len(sys.argv) > 5 else None

M = json.load(open(manual_path, encoding='utf-8'))
E = {e['id']: e for e in M['entradas']}
URL_MANUAL = M['url']

def m(eid, i):
    c = E[eid]['citas'][i]
    return {'tipo': 'manual', 'entrada': eid, 'cita': i, 'texto': c['texto'],
            'capitulo': c['capitulo'], 'pagina': c['impresa'],
            'referencia': f"Manual V3, capítulo {c['capitulo']}, página {c['impresa']}"}

def caso(eid):
    cp = E[eid]['caso_practico']
    assert cp, eid
    return {'tipo': 'manual_caso', 'entrada': eid, 'resumen': cp['resumen'],
            'capitulo': E[eid]['capitulo'], 'pagina': cp['impresa'],
            'referencia': f"Manual V3, capítulo {E[eid]['capitulo']}, página {cp['impresa']} (caso práctico)",
            'nota': 'El resumen es nuestro; el caso está en esa página del Manual.'}

# Motivos de incumplimiento: total de respuestas por criterio y motivo
mot = collections.Counter(); urls = set(); periodos = set()
for r in csv.DictReader(open(motivos_path, encoding='utf-8-sig')):
    if r['motivo'] != 'No cumple':
        mot[(r['criterio'], r['motivo'])] += int(r['respuestas'] or 0)
    urls.add(r['url']); periodos.add(r['periodo'])
MESES = {'01':'enero','02':'febrero','03':'marzo','04':'abril','05':'mayo','06':'junio','07':'julio','08':'agosto','09':'septiembre','10':'octubre','11':'noviembre','12':'diciembre'}
a, b = min(periodos), max(periodos)
PER = f"{MESES[a[5:]]} a {MESES[b[5:]]} de {b[:4]}" if a[:4] == b[:4] else f"{a} a {b}"

def mv(criterio, motivo):
    n = mot[(criterio, motivo)]
    assert n > 0, (criterio, motivo)
    return {'tipo': 'reporte_peticiones', 'criterio': criterio, 'motivo': motivo, 'respuestas': n,
            'periodo': PER, 'archivo': 'datos/indicadores/motivos_incumplimiento.csv',
            'referencia': f"Reportes de gestión de peticiones de la Secretaría General, {PER}: {n} respuestas con este motivo"}

def dec(b):
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return b.decode('latin-1')
modelo = [dec(b) for b in open(modelo_path, 'rb').read().splitlines()]
URL_MODELO = 'https://secretariageneral.gov.co/sites/default/files/documentos_normativa/2025-07/Modelo%20de%20Seguimiento%2C%20acompa%C3%B1amiento%20y%20evaluaci%C3%B3n%20del%20servicio%20a%20la%20ciudadan%C3%ADa._1.pdf'
def crit(nombre):
    i, linea = next((i, l) for i, l in enumerate(modelo) if l.lstrip('\f ').startswith('- ' + nombre + ':'))
    pagina = sum(l.count('\f') for l in modelo[:i]) + linea.count('\f') + 1
    linea = linea.lstrip('\f ')
    texto = re.sub(r'(\w)\d\.$', r'\1.', linea[2:].rstrip())
    return {'tipo': 'modelo_seguimiento', 'texto': texto, 'pagina_pdf': pagina,
            'referencia': 'Modelo de Seguimiento, Acompañamiento y Evaluación del Servicio a la Ciudadanía (Secretaría General, 2025)',
            'url': URL_MODELO}

def t(texto, *fuentes):
    return {'texto': texto, 'fuentes': list(fuentes)}

def mc(pid, enunciado, opciones, correcta, explicacion, *fuentes):
    assert 0 <= correcta < len(opciones)
    return {'id': pid, 'tipo': 'opcion_multiple', 'enunciado': enunciado, 'opciones': opciones,
            'correcta': correcta, 'explicacion': explicacion, 'fuentes': list(fuentes)}

def vf(pid, enunciado, verdadero, explicacion, *fuentes):
    return {'id': pid, 'tipo': 'verdadero_falso', 'enunciado': enunciado, 'opciones': ['Verdadero', 'Falso'],
            'correcta': 0 if verdadero else 1, 'explicacion': explicacion, 'fuentes': list(fuentes)}

cursos = []

# 1. Persona alterada
cursos.append({
 'id': 'curso-alterado', 'titulo': 'Cuando el ciudadano llega alterado',
 'bloque': 'Exploración del SER en el Servicio', 'habilidad': 'Habilidades Socioemocionales',
 'por_que': 'Es lo que más piden los servidores: "aquí vienen y me tratan mal, denme herramientas" (mentoría del 12 de diciembre). El Manual tiene un protocolo para esto.',
 'refuerza_sesiones': ['Exploración del Ser en el Servicio: La arquitectura de la contención',
                        'Exploración del Ser en el Servicio: La arquitectura de la contención Presencial'],
 'lecciones': [
  {'id': 'alterado-1', 'titulo': 'Escuchar primero', 'tarjetas': [
    t('Escuche sin interrumpir, aunque la persona esté alterada, y reconozca lo que siente.', m('III-2.7', 0)),
    t('Deje que se desahogue, incluso si sube la voz.', m('III-2.7', 5)),
    t('No lo tome personal: su papel es ayudar a encontrar la solución.', m('III-2.7-contencion', 6)),
  ]},
  {'id': 'alterado-2', 'titulo': 'Frases que calman y frases que encienden', 'tarjetas': [
    t('Diga: "Entiendo su molestia".', m('III-2.7', 1)),
    t('No diga "cálmese", "tranquilo" ni "no grite": empeoran el conflicto.', m('III-2.7', 2)),
    t('Diga: "Estoy aquí para ayudarle".', m('III-2.7', 3)),
    t('No discuta quién tiene la razón.', m('III-2.7', 6)),
    t('No prometa lo que no está en sus manos.', m('III-2.7', 7)),
  ]},
  {'id': 'alterado-3', 'titulo': 'Si la situación escala', 'tarjetas': [
    t('Pida que lo acompañe un compañero o alguien de seguridad, sin alterar más a la persona.', m('III-2.7-riesgo', 0)),
    t('Mantenga una distancia segura y no confronte.', m('III-2.7-riesgo', 1)),
    t('Si sigue escalando, diga que necesita ausentarse un momento y pida apoyo.', m('III-2.7-riesgo', 2)),
    t('Avise a la persona líder del punto de atención.', m('III-2.7-riesgo', 4)),
  ], 'caso': caso('III-2.7')},
 ],
 'examen': [
  mc('alterado-p1', 'Un ciudadano le grita porque su trámite se demoró. ¿Qué le dice primero?',
     ['"Cálmese, por favor, así no lo puedo atender."', '"Entiendo su molestia. Estoy aquí para ayudarle."',
      '"No me grite, yo no tengo la culpa."', '"Tranquilo, eso pasa siempre."'], 1,
     'El Manual pide reconocer la emoción con frases de contención y evitar "cálmese", "tranquilo" o "no grite", porque empeoran el conflicto.',
     m('III-2.7', 1), m('III-2.7', 2), m('III-2.7', 3)),
  vf('alterado-p2', 'Si la persona sube la voz, lo correcto es pedirle de inmediato que baje el tono.', False,
     'El Manual pide ser paciente y dejar que la persona se desahogue, incluso si eleva la voz.', m('III-2.7', 5)),
  mc('alterado-p3', 'La persona exige que le prometa que su trámite sale hoy, pero eso no depende de usted. ¿Qué hace?',
     ['Se lo promete para que se calme.', 'Le explica qué puede hacer usted y qué no, sin prometer lo que no está en sus manos.',
      'Le dice que eso no es problema suyo.', 'Le pide que vuelva otro día.'], 1,
     'El Manual dice que no se prometen soluciones que no están dentro de sus competencias.', m('III-2.7', 7)),
  vf('alterado-p4', 'Si la persona sigue con lenguaje ofensivo o invade su espacio, debe informar a la persona líder del punto.', True,
     'Ante una conducta agresiva que persiste, el Manual pide informar a la persona líder del punto de atención.',
     m('III-2.7-riesgo', 3), m('III-2.7-riesgo', 4)),
  vf('alterado-p5', 'La persona dice que lo está grabando con el celular. Según el Manual, la Función Pública considera lícitas las grabaciones a empleados públicos en ejercicio de sus funciones.', True,
     'El Manual cita el Concepto 434291 de 2021 del Departamento Administrativo de la Función Pública.', m('III-2.7-riesgo', 7)),
 ],
 'reto': {'situacion': 'En un SuperCADE, un ciudadano lleva dos horas esperando y llega al módulo gritando porque le dijeron que le falta un documento.',
          'quiere': 'Que le resuelvan hoy, sin volver.',
          'se_evalua': [m('III-2.7', 0), m('III-2.7', 2), m('III-2.7', 6), m('III-2.7', 7)]},
})

# 2. Sobrecarga del servidor
cursos.append({
 'id': 'curso-cuidarme', 'titulo': 'Cuidarme para cuidar',
 'bloque': 'Exploración del SER en el Servicio', 'habilidad': 'Habilidades Socioemocionales',
 'por_que': 'En la mentoría lo describieron así: un turno completo de 8 horas recibiendo la emoción de la gente "es muy desgastante". El Manual tiene un protocolo para la sobrecarga del propio servidor.',
 'refuerza_sesiones': ['Exploración del Ser en el Servicio: Caminos de Cuidado e Inteligencia',
                        'Exploración del Ser en el Servicio: Habilidades para la vida Red Cade S2'],
 'lecciones': [
  {'id': 'cuidarme-1', 'titulo': 'Cuando el que se desborda es usted', 'tarjetas': [
    t('Deténgase unos segundos y respire profundo tres veces.', m('III-2.6', 0)),
    t('Póngale nombre a lo que siente: "me siento tenso, pero puedo manejar esto".', m('III-2.6', 1)),
    t('La molestia del ciudadano no es contra usted.', m('III-2.6', 2)),
  ]},
  {'id': 'cuidarme-2', 'titulo': 'Respirar 4-4-6', 'tarjetas': [
    t('Inhale por la nariz 4 segundos, sostenga el aire 4 segundos y bote el aire por la boca en 6 segundos. Repita tres veces. Es la técnica que aparece en los casos prácticos del Manual.', caso('III-2.5'), caso('III-2.6')),
  ], 'caso': caso('III-2.6')},
  {'id': 'cuidarme-3', 'titulo': 'Pedir relevo no es fallar', 'tarjetas': [
    t('Si lo necesita, pida relevo temporal a un compañero o al coordinador.', m('III-2.6', 3)),
    t('Vuelva a la atención con actitud neutral y voz calmada.', m('III-2.6', 4)),
    t('Si después sigue afectado, cuénteselo a su líder o pida acompañamiento psicosocial.', m('III-2.6', 5)),
    t('Nunca culpe al sistema, al equipo ni a sus jefes frente a la ciudadanía.', m('III-2.6-pautas', 0)),
    t('Su calma cambia la reacción de la otra persona.', m('III-2.6-pautas', 4)),
  ]},
 ],
 'examen': [
  mc('cuidarme-p1', 'Lleva seis horas atendiendo y un ciudadano hace comentarios despectivos sobre su trabajo. Se siente irritado. ¿Qué hace primero?',
     ['Le responde para defender su trabajo.', 'Se detiene unos segundos y respira profundo tres veces.',
      'Sigue atendiendo como si nada.', 'Le dice que es irrespetuoso y cierra el módulo.'], 1,
     'Lo primero que pide el Manual es detenerse unos segundos y respirar profundo tres veces.', m('III-2.6', 0)),
  vf('cuidarme-p2', 'Pedir relevo a un compañero cuando uno está desbordado va contra el protocolo.', False,
     'El Manual dice que, si es necesario, se pide relevo temporal a un compañero o al coordinador.', m('III-2.6', 3)),
  mc('cuidarme-p3', 'El sistema se cayó y la fila crece. ¿Qué frase sí puede decir?',
     ['"Esto siempre falla."', '"No sé qué hacer."',
      '"El sistema no está funcionando en este momento. Le explico qué podemos hacer mientras vuelve."',
      '"Es culpa de los de sistemas, no mía."'], 2,
     'El Manual pide no culpar al sistema ni al equipo, evitar "no sé qué hacer" o "esto siempre falla", e informar con honestidad y en lenguaje sencillo.',
     m('III-2.6-pautas', 0), m('III-2.6-pautas', 1), m('III-2.6-pautas', 5)),
  vf('cuidarme-p4', 'La incomodidad del ciudadano no es algo personal contra usted.', True,
     'El Manual lo dice así en el protocolo de sobrecarga emocional.', m('III-2.6', 2)),
  mc('cuidarme-p5', 'Después de una atención difícil, al día siguiente todavía se siente afectado. ¿Qué recomienda el Manual?',
     ['Guardárselo para no parecer débil.', 'Contárselo a su líder o pedir acompañamiento psicosocial.',
      'Pedir traslado de inmediato.', 'Esperar a que se le pase.'], 1,
     'Si el impacto emocional sigue, el Manual pide informar al líder o solicitar acompañamiento psicosocial.', m('III-2.6', 5)),
 ],
 'reto': {'situacion': 'Es viernes a las 3:00 p. m., el sistema está lento y el quinto ciudadano seguido llega molesto por la espera.',
          'quiere': 'Saber por qué se demora tanto y que lo atiendan ya.',
          'se_evalua': [m('III-2.6', 0), m('III-2.6-pautas', 0), m('III-2.6-pautas', 3), m('III-2.6-pautas', 5)]},
})

# 3. Respuestas que cumplen (gestión de peticiones)
cursos.append({
 'id': 'curso-respuestas', 'titulo': 'Respuestas que cumplen',
 'bloque': 'Gestión de Peticiones Ciudadanas', 'habilidad': 'Habilidades Técnicas',
 'por_que': f'Cada mes la Secretaría General revisa una muestra de respuestas con cinco criterios. En los reportes de {PER}, el motivo de incumplimiento más común es registrar la respuesta tarde en el sistema.',
 'refuerza_sesiones': ['Gestión de peticiones en Lenguaje Claro',
                        'Gestión de Peticiones Ciudadanas: Departamento Administrativo de la Defensoría del Espacio Público DADEP'],
 'lecciones': [
  {'id': 'respuestas-1', 'titulo': 'Los cinco criterios', 'tarjetas': [
    t('Coherencia: la respuesta corresponde a lo que el ciudadano pidió.', crit('Coherencia')),
    t('Claridad: la respuesta se entiende.', crit('Claridad')),
    t('Calidez: el trato es digno, amable y respetuoso.', crit('Calidez')),
    t('Oportunidad: la respuesta llega dentro de los términos de ley.', crit('Oportunidad')),
    t('Manejo del sistema: Bogotá Te Escucha se usa bien.', crit('Manejo del Sistema')),
  ]},
  {'id': 'respuestas-2', 'titulo': 'Los errores que más se repiten', 'tarjetas': [
    t('Registrar la respuesta tarde en el sistema, aunque se haya respondido a tiempo.', mv('manejo_sistema', 'Se registra la respuesta en el sistema extemporáneamente')),
    t('Responder fuera de los términos legales.', mv('oportunidad', 'Responden fuera de los términos legales')),
    t('Trasladar la petición a otra entidad fuera de los términos.', mv('oportunidad', 'Realizan y/o informan el traslado de la petición a otra entidad fuera de los términos legales')),
    t('Cerrar con respuesta definitiva cuando había que pedir ampliación.', mv('coherencia', 'Se requería solicitar ampliación y no cierre por respuesta definitiva')),
    t('Responder solo "se trasladó a otra área", sin dar respuesta de fondo.', mv('claridad', 'Emiten respuesta que no es de fondo al indicar solo el traslado a otra área y/o dependencia')),
  ]},
  {'id': 'respuestas-3', 'titulo': 'Cuando no se puede resolver ya', 'tarjetas': [
    t('Explique por qué no se puede resolver de inmediato, cuándo se atenderá y por qué medio le responderán.', m('II-no-resuelto-inmediato', 0)),
    t('Diga qué dependencia o entidad responderá y en qué términos de ley.', m('II-no-resuelto-inmediato', 1)),
    t('Si no es de su entidad, remítala a la entidad encargada y avísele al ciudadano.', m('II-no-competencia', 0)),
  ]},
 ],
 'examen': [
  mc('respuestas-p1', 'Respondió a tiempo, pero registró la respuesta en el sistema tres días después. ¿Qué criterio incumple?',
     ['Coherencia', 'Calidez', 'Manejo del sistema', 'Claridad'], 2,
     'Registrar tarde la respuesta es un motivo de "manejo del sistema", y es el más común en los reportes.',
     mv('manejo_sistema', 'Se registra la respuesta en el sistema extemporáneamente'), crit('Manejo del Sistema')),
  mc('respuestas-p2', 'Le llega una petición que no es de su entidad. ¿Qué hace?',
     ['La cierra con la respuesta "no es de nuestra competencia".', 'La traslada a la entidad competente dentro de los términos y le avisa al ciudadano.',
      'Le pide al ciudadano que la radique otra vez en la otra entidad.', 'La deja abierta hasta que alguien la reclame.'], 1,
     'El Manual pide remitirla a la entidad encargada e informar al ciudadano. Trasladarla fuera de los términos es un motivo de incumplimiento.',
     m('II-no-competencia', 0), mv('oportunidad', 'Realizan y/o informan el traslado de la petición a otra entidad fuera de los términos legales')),
  vf('respuestas-p3', 'Si a la petición le falta información, lo correcto es cerrarla con respuesta definitiva.', False,
     'En los reportes, cerrar con respuesta definitiva cuando había que pedir ampliación es un incumplimiento de coherencia.',
     mv('coherencia', 'Se requería solicitar ampliación y no cierre por respuesta definitiva')),
  mc('respuestas-p4', 'La respuesta solo dice: "Su petición fue trasladada al área de cartera". ¿Qué criterio falla?',
     ['Claridad', 'Oportunidad', 'Calidez', 'Manejo del sistema'], 0,
     'En los reportes, una respuesta que solo informa el traslado a otra área no es de fondo y se cuenta en claridad.',
     mv('claridad', 'Emiten respuesta que no es de fondo al indicar solo el traslado a otra área y/o dependencia')),
  vf('respuestas-p5', 'Cuando una solicitud no se puede resolver de inmediato, hay que explicar por qué, decir la fecha en que se atenderá y por qué medio se responderá.', True,
     'Es lo que pide el Manual para las solicitudes que no se resuelven de inmediato.', m('II-no-resuelto-inmediato', 0)),
 ],
 'reto': {'situacion': 'Una ciudadana escribe por Bogotá Te Escucha pidiendo información de un subsidio que maneja otra entidad. A la petición le falta su barrio.',
          'quiere': 'Saber si puede recibir el subsidio y dónde pedirlo.',
          'se_evalua': [crit('Coherencia'), crit('Claridad'), crit('Oportunidad'), m('II-no-competencia', 0)]},
})

# 4. Discapacidad
cursos.append({
 'id': 'curso-discapacidad', 'titulo': 'Atender a personas con discapacidad',
 'bloque': 'Protocolos de Servicio a la Ciudadanía', 'habilidad': 'Habilidades Técnicas',
 'por_que': 'Discapacidad y accesibilidad es el asunto que más se repite en las sesiones de Cuidadores de 2026: 13 temas.',
 'refuerza_sesiones': ['Protocolos de Servicio a la Ciudadanía: Buenas prácticas de accesibilidad',
                        'Protocolos de Servicio a la ciudadanía: Lengua de Señas Colombiana (LSC)',
                        'Protocolos de Servicio a la Ciudadanía: Accesibilidad física'],
 'lecciones': [
  {'id': 'discapacidad-1', 'titulo': 'Las palabras correctas', 'tarjetas': [
    t('Diga siempre "persona con discapacidad". Nunca "minusválido", "inválido", "lisiado" ni "persona en condición de discapacidad".', m('III-1.10', 0)),
    t('Diga "persona ciega", "persona sorda" o "persona de talla baja", no "el ciego", "el sordo" ni "enano".', m('III-1.10-terminologia', 1), m('III-1.10-terminologia', 2)),
  ]},
  {'id': 'discapacidad-2', 'titulo': 'Preguntar antes de ayudar', 'tarjetas': [
    t('Pregunte si necesita ayuda para desplazarse. Si dice que sí, ayúdele.', m('III-1.10', 1)),
    t('No sobreproteja: ayude en lo que la persona necesita o le pide.', m('III-1.10', 3)),
    t('Pregunte si quiere que la guíe hasta el módulo o si prefiere solo indicaciones.', m('III-1.10', 4)),
    t('Si viene con un acompañante, inclúyalo, pero la persona atendida es ella.', m('III-1.10', 2)),
  ]},
  {'id': 'discapacidad-3', 'titulo': 'Cada persona se comunica a su manera', 'tarjetas': [
    t('Pregúntele a la persona cómo quiere comunicarse.', m('III-1.10', 6)),
    t('Con una persona sorda, háblele a ella, no a su intérprete ni a su acompañante.', m('III-1.10', 5)),
    t('Con una persona en silla de ruedas, ubíquese al frente, cerca y a la altura de sus ojos.', m('III-1.10', 7)),
    t('Haga preguntas cortas, en lenguaje claro y sencillo.', m('III-1.10', 9)),
  ], 'caso': caso('III-1.10')},
 ],
 'examen': [
  mc('discapacidad-p1', '¿Cuál es el término correcto?',
     ['Persona en condición de discapacidad', 'Discapacitado', 'Persona con discapacidad', 'Minusválido'], 2,
     'El Manual pide usar siempre "persona con discapacidad".', m('III-1.10', 0)),
  mc('discapacidad-p2', 'Llega una persona sorda con su intérprete. ¿A quién le habla?',
     ['Al intérprete, que es quien entiende.', 'A la persona sorda, directamente.',
      'Al acompañante, por escrito.', 'A quien esté más cerca.'], 1,
     'El Manual pide dirigirse directamente a la persona con discapacidad auditiva y no a su intérprete o acompañante.', m('III-1.10', 5)),
  vf('discapacidad-p3', 'Con una persona con discapacidad, lo mejor es ayudarle en todo aunque no lo pida.', False,
     'El Manual pide evitar el proteccionismo excesivo: se ayuda en necesidades concretas o en lo que la persona indique.', m('III-1.10', 3)),
  mc('discapacidad-p4', 'Atiende a una persona en silla de ruedas. ¿Dónde se ubica?',
     ['De pie, detrás del módulo.', 'Al frente, cerca y a la altura de sus ojos.',
      'A su lado, mirando la pantalla.', 'Donde a usted le quede más cómodo.'], 1,
     'El Manual pide ubicarse frente a la persona, a corta distancia y a la altura de sus ojos.', m('III-1.10', 7)),
  vf('discapacidad-p5', 'Antes de guiar a una persona hasta el módulo, hay que preguntarle si quiere ser guiada o si prefiere solo indicaciones.', True,
     'Es lo que pide el Manual.', m('III-1.10', 4)),
 ],
 'reto': {'situacion': 'Llega sin cita una persona sorda que se comunica en Lengua de Señas Colombiana. En el punto no hay intérprete en ese momento.',
          'quiere': 'Hacer su trámite hoy.',
          'se_evalua': [m('III-1.10', 6), m('III-1.10', 5), m('III-1.10', 9)]},
 'nota_reto': 'En el reto por texto, el ciudadano simulado escribe; sirve para practicar preguntar cómo quiere comunicarse y usar frases cortas.',
})

URL_OMS = 'https://www.who.int/es/publications/i/item/9789241548205'
def oms(pdf, impresa, *anclas):
    # Comprueba que las palabras ancla estén en esa página del PDF; no copia el texto de la guía.
    txt = ' '.join(open(f"{oms_dir}/{pdf}.txt", encoding='utf-8').read().split()).lower()
    for a in anclas:
        assert a.lower() in txt, (pdf, a)
    return {'tipo': 'guia_oms', 'pagina': impresa, 'pagina_pdf': pdf, 'url': URL_OMS,
            'referencia': f"OMS, War Trauma Foundation y Visión Mundial Internacional (2012). Primera ayuda psicológica: guía para trabajadores de campo, página {impresa}",
            'nota': 'Se cita la página y se cuenta la idea con palabras propias. La OMS se reserva todos los derechos: para reproducir o traducir su texto hay que pedirle autorización.'}

if oms_dir:
    cursos.append({
     'id': 'curso-pap', 'titulo': 'Primeros auxilios psicológicos en la ventanilla',
     'bloque': 'Exploración del SER en el Servicio', 'habilidad': 'Habilidades Socioemocionales',
     'por_que': 'El Manual pide aplicar primeros auxilios psicológicos cuando un ciudadano tiene una crisis emocional (capítulo III, página 56). Cuidadores ya los enseña, y la página oficial los anuncia como tema socioemocional.',
     'refuerza_sesiones': ['La arquitectura de la contención (14 y 26 de octubre de 2026)',
                            'Servir en la emergencia, Prepararnos también es cuidarnos (19 de agosto de 2026)'],
     'nota_sesiones': 'La página de Cuidadores anuncia "Primeros Auxilios Psicológicos" como tema, pero en 2026 no hubo una sesión con ese nombre.',
     'lecciones': [
      {'id': 'pap-1', 'titulo': 'Qué es y qué no es', 'tarjetas': [
        t('Es apoyo humano y práctico: ver qué necesita la persona, escucharla y ayudarla a calmarse.', oms(10, 3, 'no presionarlas para que hablen')),
        t('No es terapia. No se le pide a la persona que cuente ni que analice lo que le pasó.', oms(10, 3, 'no es asesoramiento profesional')),
        t('No se le impone a quien no la quiere: se ofrece.', oms(11, 4, 'forzar la ayuda')),
        t('No hace falta ser psicólogo para darla.', oms(10, 3, 'solo pueden hacer los profesionales'), oms(19, 12, 'no es necesario tener experiencia')),
        t('Pida apoyo experto de inmediato si la persona está herida, si está tan alterada que no puede cuidarse, o si puede hacerse daño o hacer daño a otros.', oms(12, 5, 'apoyo experto', 'hacerse daño a sí mismas')),
      ]},
      {'id': 'pap-2', 'titulo': 'Observar, escuchar y conectar', 'tarjetas': [
        t('Los tres pasos de la primera ayuda psicológica son observar, escuchar y conectar.', oms(25, 18, 'observar, escuchar y conectar')),
        t('Observar: ¿la persona está segura? ¿Necesita algo urgente?', oms(25, 18, 'comprobar la seguridad')),
        t('Escuchar: acérquese, pregunte qué necesita y qué le preocupa, y ayúdele a calmarse.', oms(25, 18, 'qué les preocupa')),
        t('Conectar: ayúdele con lo práctico, dele información y póngala en contacto con su gente o con los servicios.', oms(25, 18, 'redes de apoyo social')),
        t('En la ventanilla: ofrezca, si se puede, un espacio privado para escucharla.', m('III-2.5', 1)),
        t('No la toque ni invada su espacio.', m('III-2.5', 3)),
      ]},
      {'id': 'pap-3', 'titulo': 'Calmar sin empeorar, y cuidarse después', 'tarjetas': [
        t('Hable bajo y despacio. Puede decir: "Está seguro aquí. Respiremos juntos lentamente".', m('III-2.5', 2), oms(30, 23, 'tono de voz tranquilo')),
        t('Si la persona se siente desconectada, pídale que apoye los pies en el suelo y note el contacto.', oms(30, 23, 'pies en el suelo')),
        t('No la presione para que cuente, no la juzgue y no le prometa lo que no sabe. Si no sabe algo, dígalo y ofrezca averiguarlo.', oms(22, 15, 'no presione a la persona', 'falsas promesas')),
        t('Si no logra calmarse, pida apoyo de personal capacitado y no la deje sola hasta que llegue (Línea 123, servicios médicos o alguien de su familia).', m('III-2.5', 4), m('III-2.5', 5)),
        t('Después, cuídese usted: descanse aunque sea un rato y hable con alguien de confianza.', oms(46, 39, 'descansar y relajarse')),
        t('Si pasa más de un mes y le cuesta dormir o no se le quitan los recuerdos, hable con un profesional.', oms(47, 40, 'más de un mes')),
      ], 'caso': caso('III-2.5')},
     ],
     'examen': [
      mc('pap-p1', 'Una ciudadana empieza a llorar en el módulo por una situación personal. ¿Qué hace primero?',
         ['Le pide que se calme para poder seguir con el trámite.', 'Le ofrece, si se puede, un lugar más privado y la escucha.',
          'Le pregunta con detalle qué le pasó, para entenderla.', 'La abraza para consolarla.'], 1,
         'El Manual pide ofrecer un espacio privado y escuchar, sin tocar ni invadir el espacio. La guía de la OMS dice que no se presiona a la persona para que cuente lo que le pasó.',
         m('III-2.5', 1), m('III-2.5', 3), oms(10, 3, 'no presionarlas para que hablen')),
      vf('pap-p2', 'En primeros auxilios psicológicos hay que pedirle a la persona que cuente todo lo que le pasó, para que se desahogue.', False,
         'La guía de la OMS dice que no se le pide a la persona que analice ni cuente lo ocurrido: se la escucha si quiere hablar.', oms(10, 3, 'no es asesoramiento profesional')),
      mc('pap-p3', '¿Cuáles son los tres pasos de la primera ayuda psicológica?',
         ['Observar, escuchar y conectar', 'Calmar, resolver y cerrar', 'Preguntar, anotar y remitir', 'Escuchar, aconsejar y despedir'], 0,
         'Son los tres principios de actuación de la guía de la OMS.', oms(25, 18, 'observar, escuchar y conectar')),
      vf('pap-p4', 'Si la persona no logra calmarse, se pide apoyo de personal capacitado y no se la deja sola hasta que llegue.', True,
         'Es lo que pide el Manual en el protocolo de crisis emocional.', m('III-2.5', 4), m('III-2.5', 5)),
      mc('pap-p5', '¿Cuál de estas frases NO conviene decir?',
         ['"Está seguro aquí. Respiremos juntos lentamente."', '"No sé la respuesta, pero voy a averiguarla."',
          '"Le prometo que todo se le va a solucionar hoy."', '"Estoy aquí para ayudarle."'], 2,
         'La guía de la OMS pide no hacer falsas promesas, y el Manual pide no prometer lo que no está en sus manos. Las otras tres frases sí las recomiendan.',
         oms(22, 15, 'falsas promesas'), m('III-2.7', 7), m('III-2.5', 2), m('III-2.7', 3)),
     ],
     'reto': {'situacion': 'En un CADE, una ciudadana se pone a llorar mientras usted revisa sus documentos: le acaban de negar un subsidio y dice que no sabe qué va a hacer.',
              'quiere': 'Que alguien la escuche y saber qué opciones le quedan.',
              'se_evalua': [m('III-2.5', 1), m('III-2.5', 2), m('III-2.5', 4), oms(25, 18, 'observar, escuchar y conectar')]},
     'otras_fuentes': [
      {'referencia': 'Cruz Roja Colombiana, curso virtual "Primeros auxilios psicológicos": 40 horas, 7 módulos, con certificado, de pago', 'url': 'https://www.crc.edu.co'},
      {'referencia': 'Ministerio de Salud y Protección Social (2025). Orientaciones técnicas para el fortalecimiento de capacidades en Primeros Auxilios Psicológicos', 'url': 'https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/VS/PP/orientaciones-tecnicas-fortalecimiento-pap-herramienta-salud-mental.pdf', 'nota': 'No la leímos todavía'},
      {'referencia': 'Centro de Referencia para el Apoyo Psicosocial de la FICR (2018). Primeros Auxilios Psicológicos, módulo 2: PAP básicos', 'url': 'https://mhpsshub.org/wp-content/uploads/2023/03/PAP-modulo-2.pdf', 'nota': 'Pide contactar al Centro antes de traducir o adaptar su material'},
     ],
    })

salida_obj = {
 'version': '2026-12-12',
 'que_es': 'Cursos de ejemplo para la plataforma. Cada curso tiene lecciones cortas (tarjetas), un caso del Manual, un examen de 5 preguntas y un reto para el ciudadano simulado.',
 'como_esta_hecho': 'Las tarjetas y las preguntas están escritas por el equipo. Cada una trae sus fuentes con el texto exacto copiado por programa del índice del Manual, de los reportes de peticiones o del Modelo de Seguimiento. Si una tarjeta no tiene fuente, no va.',
 'aprobar': 'Provisional: 4 de 5 respuestas correctas. Lo decide el equipo.',
 'manual_url': URL_MANUAL,
 'cursos': cursos,
}
json.dump(salida_obj, open(salida, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# Resumen y comprobaciones
for c in cursos:
    nt = sum(len(l['tarjetas']) for l in c['lecciones'])
    assert len(c['examen']) == 5, c['id']
    for p in c['examen']:
        assert p['fuentes'], p['id']
    for l in c['lecciones']:
        for tj in l['tarjetas']:
            assert tj['fuentes'], (c['id'], tj['texto'])
    print(c['id'], '| lecciones', len(c['lecciones']), '| tarjetas', nt, '| preguntas', len(c['examen']))
print('ok', salida)
