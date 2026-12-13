# ConfiApp · Identidad visual: diagnóstico, investigación y dirección B «Cielo»

13 de diciembre de 2026. La propuesta tenía tres direcciones (rama `identidad-propuestas`); **el Product Owner eligió la B «Cielo»** y quedó por defecto en `web/src/estilos.css` (rama `paleta-cielo`). Aquí solo queda la B. Cambio frente a la lámina: los títulos van en Atkinson Hyperlegible Next 800 y no en Nunito, porque la I de Nunito se confunde con la l («la IA» se leería «lA»).

## 1. Diagnóstico de `web/src` (en `origin/main` 7d1cb89)

**Cuántos colores hay hoy**
- 91 hex distintos, 68 valores `rgb()`/`rgba()` distintos y 57 variables CSS de color y superficie.
- Unas 60 apariciones de hex fuera de `estilos.css`, repartidas en 23 archivos. Los que más tienen son `pausa/Figuras.tsx` (11), `componentes/Logos.tsx` (8, aceptable: logos de Google y Microsoft), `paginas/ingresar.css` (7), `componentes/componentes.css` (5) y `liga/liga.css` (4).
- **Fuentes:** Inter, declarada dos veces con respaldos distintos (`estilos.css` y `reels/reels.css`), y monoespaciada en `preguntas.css`. Inter no distingue la I mayúscula de la l minúscula, y por eso «ConfiApp» se lee «ConflA».

**Incoherencias**
1. **El logo nuevo no está en la app.** `Marca.tsx` era solo el texto «ConfiApp», y el ingreso usaba un destello (✦) como ícono.
2. **Los íconos PWA todavía son verdes:** `icono-192/512.png` usaban `#58CC02` con borde `#46A302`, el verde de Duolingo. `icono.svg` era otro diseño, un corazón sobre `#1463A9`. Había tres marcas distintas entre el ícono, la app y el logo de Valentina.
3. **La flecha del ingreso iba de azul a morado y a amarillo** (`--primario` → `--morado` → `--acento`). Mezclaba tres familias en el primer pantallazo, y ninguna sale del logo.
4. **Restos del verde estilo Duolingo:**
   - el comentario de `Boton.tsx` («verde con borde inferior #46A302»);
   - `--verde-profundo`, que vale azul `#1463a9` (el nombre ya no dice la verdad);
   - la llama de `Racha.tsx` en `#ff9600`/`#ffc800` y el confeti de `Celebraciones.tsx` en `#ffc800`, ambos de la paleta de Duolingo;
   - el fondo `rgba(19,31,36,.85)` de `pregunta.css`, que es el `#131F24` del modo oscuro de Duolingo.
5. **Colores fijos fuera de las variables:**
   - el degradado del ícono de ingreso (`#2a7fd8 → #0f4f8f`) y el velo del panel (`rgb(15 79 143 / …)`);
   - `#4aa3ec` en las barras de avance, en 3 archivos;
   - `#fff` fijo en héroes y avatares;
   - medallas de liga (`#f7e6d6`, `#fff6cc`…);
   - gráficas de impacto (`#4fbbf5`, `#7b3bb0`, `#1393d0`);
   - Pausa activa (`#a9cdf0`, `#0a3a6e`) y confianza (`#ffd27a`, `#ffb020`).
6. **Dos azules que no son los del logo.** La app usa `#1463a9` («azul Bogotá») y el logo `#80C0FA` y `#011C6B`. La barra del navegador (`theme-color`) y el manifiesto también fijan `#1463A9`.
7. **Demasiados acentos:** amarillo, morado, naranja, verde y rojo compiten con el azul. El morado aparece en insignias, avisos de admin, la flecha y la liga.

**Lo que se limpió en la rama** (sirve con cualquier dirección y no cambia la lógica)
- `Marca.tsx` ahora muestra el logo y el wordmark. El ingreso la usa.
- Íconos PWA y `icono.svg` regenerados: el logo sobre placa blanca.
- Colores fijos que pasaron a variables:
  - flecha del ingreso → `--primario`/`--azul`;
  - ícono y velo del ingreso → `--heroe`/`--ingreso-velo`;
  - `#4aa3ec` → `--azul-brillo`;
  - `#fff` del avatar → `--sobre-primario-profundo`;
  - botón del héroe → `--heroe-boton*`.
- La fuente quedó en variables: `--fuente-cuerpo`, `--fuente-titulos` y `--fuente-marca`.

## 2. Investigación breve

- **GOV.CO (MinTIC), Kit UI 9.2, agosto de 2025** ([artículo](https://www.mintic.gov.co/portal/715/w3-article-406089.html), [PDF](https://www.mintic.gov.co/portal/715/articles-406089_recurso_1.pdf)):
  - **Color.** La barra superior usa un solo azul, Cobalt `#0943B5`. El gris `#4C4C4C` reemplaza el color de la entidad cuando este no cumple el contraste.
  - **Letra.** Usa solo dos: Nunito Sans para títulos y Verdana para párrafos (H1 de 42/50 px y cuerpo de 15/22 px).
  - **La versión anterior, 8.1 (2022),** usaba `#004884`, `#3366CC`, Work Sans y Montserrat.
  - **Lectura para ConfiApp:** lo «institucional colombiano» es un azul profundo y saturado sobre blanco, con letra simple. Nuestro marino `#011C6B` es de esa familia sin copiar su marca. No usamos su barra ni sus logos.
- **Accesibilidad exigida en Colombia:** la Resolución 1519 de 2020 de MinTIC exige WCAG 2.1 nivel AA desde 2022 ([texto](https://www.unidadvictimas.gov.co/wp-content/uploads/Documentos/resoluciones/RESOLUCI%c3%93N_1519_2020.pdf), [W3C](https://www.w3.org/WAI/policies/colombia/)). El Kit 9.2 pide un área táctil de 44 × 44 px.
- **WCAG 2.2 AA:**
  - [1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): 4,5:1 para texto normal y 3:1 para texto grande (unos 24 px, o 18,5 px en negrita).
  - [1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): 3:1 para componentes y gráficos.
  - [2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html): objetivos de al menos 24 × 24 px.
  - Los logos no tienen requisito de contraste, pero igual hicimos que el wordmark pase 3:1.
- **Letra legible: Atkinson Hyperlegible Next.**
  - La hizo el [Braille Institute](https://www.brailleinstitute.org/freefont/) para baja visión; salió en 2025 y la original es de 2019.
  - Está en [Google Fonts](https://fonts.google.com/specimen/Atkinson+Hyperlegible+Next) con licencia OFL.
  - Distingue a propósito «1Iil», «B8» y «O0»: la I lleva remates y el cero va barrado.
  - Encaja con el usuario: un servidor en ventanilla, en celular, a veces con mala luz.
  - **Alternativa de títulos:** IBM Plex Sans, con I con remates y l con cola ([Typewolf](https://www.typewolf.com/ibm-plex-sans)).
  - **Ojo con Nunito:** su I y su l son palos iguales. Solo sirve en títulos, y el wordmark nunca va en Nunito.

## 3. Logo: colores exactos y reglas de uso

- **Colores exactos** (medidos con Pillow sobre el PNG de 625 × 495):
  - **cielo `#80C0FA`** (65 mil píxeles, más 9 mil de `#7FC0FA` por el suavizado);
  - **marino `#011C6B`** (58 mil píxeles).
  - Los huecos del corazón son transparentes, no blancos.
- **Exportado sin redibujar** en `web/public/marca/`: `logo-confia.png` (recortado a 617 × 465) y versiones de 512, 256, 128 y 64 px de alto, más el favicon.
  - **Íconos PWA:** 192, 512, enmascarables y `apple-touch-icon`.
  - **Sin SVG vectorial:** aquí no hay `potrace` ni `vtracer`. `icono.svg` lleva el PNG incrustado. Para tener un SVG fiel hay que pedirle a Valentina el vector original.
- **Reglas:**
  1. Nunca se redibuja, se recolorea, se gira ni se deforma. Siempre a escala proporcional.
  2. **Sobre fondo claro** (blanco o celeste) va directo.
  3. **Sobre fondo oscuro o azul, siempre en placa blanca** con esquinas de 0,42 em: la mitad marina desaparece sobre marino y los huecos transparentes se oscurecen. Así quedó en el héroe del ingreso en celular y en el modo oscuro.
  4. Aire libre alrededor de al menos ¼ del alto del logo. Tamaño mínimo de 24 px de alto en pantalla; en la barra va a 32 px.
  5. **Wordmark:** «Conf» en marino (o blanco en oscuro) e «IA» en azul. En claro el azul es `#2A7FD6`, porque el cielo `#80C0FA` sobre blanco da 1,9:1 y no se lee; en oscuro es el cielo exacto `#80C0FA`, que da 8,4:1. Siempre en una fuente con la I con remates (Atkinson Next o Plex), para que se lea «IA» y no «lA». Los lectores de pantalla oyen «ConfiApp» de corrido.
  6. El logo sale solo en la marca (barra lateral, cabecera del celular, ingreso), en los íconos y en las láminas. No va de fondo ni de patrón.

## 4. Dirección B «Cielo» (la elegida)

- **Dónde está:** valores por defecto en `:root` (claro) y `:root[data-tema="oscuro"]` de `web/src/estilos.css`. Ya no hay selector `?identidad=` ni carpeta `estilos/temas/`.
- **Mismos nombres de variable de antes.** No se renombró ninguna. Se agregaron:
  - `--marca-marino`, `--marca-cielo`, `--wordmark-conf`, `--wordmark-ia`, `--marca-placa`, `--marca-placa-relleno`;
  - `--fuente-cuerpo`, `--fuente-titulos`, `--fuente-marca`, `--rasgos-fuente`;
  - `--heroe-boton`, `--heroe-boton-hover`, `--heroe-boton-sobre`, `--heroe-cifra`;
  - `--azul-brillo`, `--ingreso-velo`, `--sobre-primario-profundo`, `--velo`, `--velo-suave`;
  - `--grafica-ronda-1/2/3`, `--grafica-con`, `--grafica-sin`, `--grafica-superficie`;
  - `--xp`, `--racha`, `--insignia` (alias).
- **Correspondencia entre roles y variables:**

| Rol pedido | Variable que ya usan los componentes |
| --- | --- |
| Primario | `--primario`, `--primario-hover`, `--sobre-primario` |
| Secundario / información | `--azul`, `--azul-texto`, `--azul-fondo` |
| Superficies | `--fondo`, `--tarjeta`, `--linea` (+ `--vidrio*`) |
| Texto principal / secundario | `--texto`, `--secundario` (+ `--apagado`) |
| Éxito / aviso / error | `--verde*`, `--naranja*`, `--rojo*` |
| XP / racha / insignia | `--acento` (`--xp`), `--naranja` (`--racha`), `--morado` (`--insignia`) |

| | B · Cielo |
| --- | --- |
| Base | Celeste `#EAF4FE` con brillos cielo |
| Botón principal | Cielo `#80C0FA`, letra marina |
| Héroe | Azul `#1F6FC8 → #0B3479`, con botón ámbar |
| Acentos de juego | Ámbar, naranja y violeta, más vivos |
| Títulos / cuerpo | Atkinson Next 800 / Atkinson Next 500 (la lámina decía Nunito 800) |
| Radio | 22 px |
| Vidrio | Medio (blur 14 px) |

**Lámina:** `lamina-b.png` (en esta carpeta). Sus títulos todavía están en Nunito: en la app ya van en Atkinson.

## 5. Contraste AA verificado

- Se calculó con la fórmula de luminancia de WCAG sobre los tokens de la dirección B.
- **Tipos de par:**
  - «normal»: texto de 17 px o menos, mínimo 4,5:1;
  - «grande»: el wordmark, mínimo 3:1;
  - «gráfico»: barras, foco y bordes de estado, mínimo 3:1.
- **Héroe:** el texto blanco se midió contra cada parada del degradado.
- **Resultado: 0 fallos en 72 pares** (24 de la propuesta y 12 agregados al dejar B por defecto, en cada modo).

### B · Cielo


**Modo claro**

| Texto o elemento | Fondo | Colores | Razón | Mínimo | ¿AA? |
| --- | --- | --- | --- | --- | --- |
| texto | fondo | #011C6B / #EAF4FE | 13.68:1 | 4.5:1 (normal) | Sí |
| texto | tarjeta | #011C6B / #FFFFFF | 15.22:1 | 4.5:1 (normal) | Sí |
| secundario | fondo | #3B4F7E / #EAF4FE | 7.24:1 | 4.5:1 (normal) | Sí |
| secundario | tarjeta | #3B4F7E / #FFFFFF | 8.06:1 | 4.5:1 (normal) | Sí |
| apagado | tarjeta | #566A93 / #FFFFFF | 5.41:1 | 4.5:1 (normal) | Sí |
| sobre-primario | primario | #011C6B / #80C0FA | 7.86:1 | 4.5:1 (normal) | Sí |
| sobre-primario | primario-hover | #011C6B / #6BB4F8 | 6.89:1 | 4.5:1 (normal) | Sí |
| azul-texto | tarjeta | #155FB0 / #FFFFFF | 6.37:1 | 4.5:1 (normal) | Sí |
| azul-texto | azul-fondo | #155FB0 / #D6EAFD | 5.17:1 | 4.5:1 (normal) | Sí |
| verde-texto | verde-fondo | #137247 / #E3F6EC | 5.29:1 | 4.5:1 (normal) | Sí |
| naranja-texto | naranja-fondo | #9A4E00 / #FFF0DC | 5.41:1 | 4.5:1 (normal) | Sí |
| rojo-texto | rojo-fondo | #B42318 / #FDECEC | 5.76:1 | 4.5:1 (normal) | Sí |
| morado-texto | morado-fondo | #5443C4 / #EFECFE | 6.08:1 | 4.5:1 (normal) | Sí |
| acento-sobre | acento | #011C6B / #FFC94D | 9.94:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe0 | #FFFFFF / #1F6FC8 | 5.04:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe1 | #FFFFFF / #155FB0 | 6.37:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe2 | #FFFFFF / #0B3479 | 11.79:1 | 4.5:1 (normal) | Sí |
| heroe-boton-sobre | heroe-boton | #011C6B / #FFC94D | 9.94:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | verde-profundo | #FFFFFF / #155FB0 | 6.37:1 | 4.5:1 (normal) | Sí |
| wordmark-conf | fondo | #011C6B / #EAF4FE | 13.68:1 | 3.0:1 (grande) | Sí |
| wordmark-ia | fondo | #2A7FD6 / #EAF4FE | 3.7:1 | 3.0:1 (grande) | Sí |
| azul | tarjeta | #2A7FD6 / #FFFFFF | 4.11:1 | 3.0:1 (grafico) | Sí |
| verde | tarjeta | #22A06B / #FFFFFF | 3.33:1 | 3.0:1 (grafico) | Sí |
| rojo | tarjeta | #E5484D / #FFFFFF | 3.91:1 | 3.0:1 (grafico) | Sí |

**Modo oscuro**

| Texto o elemento | Fondo | Colores | Razón | Mínimo | ¿AA? |
| --- | --- | --- | --- | --- | --- |
| texto | fondo | #F0F6FF / #0A1A3F | 15.69:1 | 4.5:1 (normal) | Sí |
| texto | tarjeta | #F0F6FF / #12285A | 13.09:1 | 4.5:1 (normal) | Sí |
| secundario | fondo | #B9CBEA / #0A1A3F | 10.38:1 | 4.5:1 (normal) | Sí |
| secundario | tarjeta | #B9CBEA / #12285A | 8.66:1 | 4.5:1 (normal) | Sí |
| apagado | tarjeta | #93A7CC / #12285A | 5.85:1 | 4.5:1 (normal) | Sí |
| sobre-primario | primario | #011C6B / #80C0FA | 7.86:1 | 4.5:1 (normal) | Sí |
| sobre-primario | primario-hover | #011C6B / #A3D2FB | 9.54:1 | 4.5:1 (normal) | Sí |
| azul-texto | tarjeta | #A9D4FC / #12285A | 9.15:1 | 4.5:1 (normal) | Sí |
| azul-texto | azul-fondo | #A9D4FC / #173A70 | 7.2:1 | 4.5:1 (normal) | Sí |
| verde-texto | verde-fondo | #84DDB1 / #0F3427 | 8.41:1 | 4.5:1 (normal) | Sí |
| naranja-texto | naranja-fondo | #FFC27A / #3A2810 | 8.89:1 | 4.5:1 (normal) | Sí |
| rojo-texto | rojo-fondo | #FFA3A3 / #3D1A22 | 8.05:1 | 4.5:1 (normal) | Sí |
| morado-texto | morado-fondo | #C8C5FF / #24215A | 8.95:1 | 4.5:1 (normal) | Sí |
| acento-sobre | acento | #011C6B / #FFC94D | 9.94:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe0 | #FFFFFF / #1F6FC8 | 5.04:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe1 | #FFFFFF / #155FB0 | 6.37:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | heroe2 | #FFFFFF / #0B3479 | 11.79:1 | 4.5:1 (normal) | Sí |
| heroe-boton-sobre | heroe-boton | #011C6B / #FFC94D | 9.94:1 | 4.5:1 (normal) | Sí |
| #FFFFFF | verde-profundo | #FFFFFF / #155FB0 | 6.37:1 | 4.5:1 (normal) | Sí |
| wordmark-conf | fondo | #FFFFFF / #0A1A3F | 17.04:1 | 3.0:1 (grande) | Sí |
| wordmark-ia | fondo | #80C0FA / #0A1A3F | 8.79:1 | 3.0:1 (grande) | Sí |
| azul | tarjeta | #80C0FA / #12285A | 7.34:1 | 3.0:1 (grafico) | Sí |
| verde | tarjeta | #3DBE84 / #12285A | 6.02:1 | 3.0:1 (grafico) | Sí |
| rojo | tarjeta | #F0686C / #12285A | 4.67:1 | 3.0:1 (grafico) | Sí |

### Pares agregados al dejar B por defecto (13-dic)

Al pasar a variables los colores fijos que quedaban, cambiaron estos pares. Ninguno falla.

**Modo claro**

| Texto o elemento | Fondo | Colores | Razón | Mínimo | ¿AA? |
| --- | --- | --- | --- | --- | --- |
| persona-numero / juego-paso: sobre-primario | primario | #011C6B / #80C0FA | 7.86:1 | 4.5:1 (normal) | Sí |
| avatar: sobre-primario | primario-hover | #011C6B / #6BB4F8 | 6.89:1 | 4.5:1 (normal) | Sí |
| insignia de nivel: marino (24 px, 800) | morado | #011C6B / #7B6CF0 | 3.80:1 | 3.0:1 (grande) | Sí |
| triple-por: marino | naranja | #011C6B / #F08C1A | 6.14:1 | 4.5:1 (normal) | Sí |
| cifra del resultado: heroe-cifra | blanco | #155FB0 / #FFFFFF | 6.37:1 | 4.5:1 (normal) | Sí |
| azul-texto (enlaces, summary) | fondo | #155FB0 / #EAF4FE | 5.73:1 | 4.5:1 (normal) | Sí |
| grafica-ronda-1 | tarjeta | #3F8FE0 / #FFFFFF | 3.38:1 | 3.0:1 (gráfico) | Sí |
| grafica-ronda-2 | tarjeta | #1A5FAE / #FFFFFF | 6.38:1 | 3.0:1 (gráfico) | Sí |
| grafica-ronda-3 | tarjeta | #0B3479 / #FFFFFF | 11.79:1 | 3.0:1 (gráfico) | Sí |
| grafica-con | tarjeta | #5443C4 / #FFFFFF | 7.05:1 | 3.0:1 (gráfico) | Sí |
| grafica-sin | tarjeta | #2A7FD6 / #FFFFFF | 4.11:1 | 3.0:1 (gráfico) | Sí |
| llama de la racha (fija) | tarjeta | #C46A00 / #FFFFFF | 3.88:1 | 3.0:1 (gráfico) | Sí |

**Modo oscuro**

| Texto o elemento | Fondo | Colores | Razón | Mínimo | ¿AA? |
| --- | --- | --- | --- | --- | --- |
| persona-numero / juego-paso: sobre-primario | primario | #011C6B / #80C0FA | 7.86:1 | 4.5:1 (normal) | Sí |
| avatar: sobre-primario | primario-hover | #011C6B / #A3D2FB | 9.54:1 | 4.5:1 (normal) | Sí |
| insignia de nivel: marino (24 px, 800) | morado | #011C6B / #9C98FF | 6.05:1 | 3.0:1 (grande) | Sí |
| triple-por: marino | naranja | #011C6B / #F59E2E | 7.11:1 | 4.5:1 (normal) | Sí |
| cifra del resultado: heroe-cifra | blanco | #155FB0 / #FFFFFF | 6.37:1 | 4.5:1 (normal) | Sí |
| azul-texto (enlaces, summary) | fondo | #A9D4FC / #0A1A3F | 10.96:1 | 4.5:1 (normal) | Sí |
| grafica-ronda-1 | tarjeta | #B5DAFC / #12285A | 9.75:1 | 3.0:1 (gráfico) | Sí |
| grafica-ronda-2 | tarjeta | #80C0FA / #12285A | 7.34:1 | 3.0:1 (gráfico) | Sí |
| grafica-ronda-3 | tarjeta | #3F8FE0 / #12285A | 4.21:1 | 3.0:1 (gráfico) | Sí |
| grafica-con | tarjeta | #B7A8FF / #12285A | 6.81:1 | 3.0:1 (gráfico) | Sí |
| grafica-sin | tarjeta | #6BB4F8 / #12285A | 6.44:1 | 3.0:1 (gráfico) | Sí |
| llama de la racha (fija) | tarjeta | #F08C1A / #12285A | 5.74:1 | 3.0:1 (gráfico) | Sí |

## 6. Decisión

**B · «Cielo»**, elegida por el Product Owner el 13 de diciembre. La recomendación original era la A («Confianza clara»); el PO prefirió la B por ser más lúdica. Se cambió su letra de títulos: Atkinson Next 800 en vez de Nunito.

## 7. Qué falta o conviene revisar
- **El cero barrado.** Atkinson Next escribe el cero barrado (Ø), por ejemplo en «1Ø7 XP». La versión publicada no trae una alternativa OpenType para el cero sin barra (rasgos: `ccmp`, `frac`, `locl`, `pnum` y `tnum`), así que se deja como viene.
- **Colores fijos que quedan, a propósito:**
  - medallas de la liga (oro, plata y bronce) y llama de la racha: son semánticas;
  - logos de Google y Microsoft, y la ilustración de Pausa activa (piel, pelo y silla);
  - `theme-color` en `tema.ts`, `index.html` y el manifiesto (sigue en `#1463A9`): lo cambia el PR de la barra lateral y la marca.
- **SVG fiel del logo:** pedirle el vector a Valentina.
