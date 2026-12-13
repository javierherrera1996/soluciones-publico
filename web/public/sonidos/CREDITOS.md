# Créditos de los sonidos

**Sonidos generados con IA (ElevenLabs, endpoint `sound-generation`)** para Cuidadores Play, el 13 de diciembre de 2026.
No usan grabaciones de terceros ni voces. Estilo pedido: cristalinos, suaves y modernos, a juego con la vista azul y de vidrio.

Parámetros: `prompt_influence: 0.6` y la duración indicada. Después, con ffmpeg: recorte del silencio al inicio y al final,
fundido de salida de 30 a 80 ms, normalización a unos −18 LUFS (error y toque a unos −22) con picos bajo −1 dBFS,
y exportación a MP3 mono de 96 kbps.

De acierto, error e insignia se generaron dos variantes y se eligió una con criterios medibles: sin silencio al inicio,
sin recorte (pico bajo 0 dBFS) y duración, ya recortada, dentro del rango pedido. Quedaron: acierto A (la B llegaba a 0 dBFS),
error B (la A duraba 0,39 s y era muy baja) e insignia A (la B duraba 1,14 s).

| Archivo | Momento | Duración pedida | Prompt |
| --- | --- | --- | --- |
| `acierto.mp3` | Respuesta correcta en los juegos | 0,8 s | Soft crystalline glass chime, two quick ascending bell notes, clean modern app UI success sound, gentle and bright, short, no music, no voice |
| `error.mp3` | Respuesta incorrecta (suave, no regaña) | 0,6 s | Gentle soft rounded bloop going down in pitch, subtle neutral UI sound for a wrong answer, warm and quiet, no buzz, no alarm, no voice |
| `insignia.mp3` | Insignia ganada en Mis credenciales | 1,8 s | Elegant crystalline achievement sound, shimmering glass chimes rising into a soft sparkling resolve, modern app badge unlocked, airy, no brass fanfare, no voice |
| `subir_nivel.mp3` | Subir de nivel | 1,8 s | Level up sound for a modern app: rising soft glassy synth arpeggio with airy shimmer ending on a bright bell chord, elegant, not arcade, no voice |
| `meta_cumplida.mp3` | Meta del día cumplida | 1,5 s | Daily goal complete UI sound: warm soft chime chord with gentle glassy sparkle, satisfying and calm, modern minimal, no voice |
| `racha.mp3` | La racha crece | 1,0 s | Streak increase UI sound: quick soft upward glass whoosh ending in a small bright crystal ping, modern and subtle, no voice |
| `xp.mp3` | XP que vuela al contador | 0,6 s | Points gained UI sound: soft rising glass sparkle with a tiny airy shimmer, subtle and modern, not a coin, no voice |
| `empezar.mp3` | Empezar la práctica | 0,6 s | Start game UI sound: soft airy upward swoosh with a clean glass tick, modern and light, no voice |
| `siguiente.mp3` | Pasar al siguiente juego de la sesión | 0,5 s | Next screen UI transition: short soft glassy swipe whoosh, subtle and quick, modern, no voice |
| `sesion_completada.mp3` | Sesión completada | 2,0 s | Session complete UI celebration: gentle ascending glass marimba and bell chime phrase resolving on a warm major chord with soft shimmer, elegant and calm, not cartoon, no voice |
| `toque.mp3` | Toque de botón principal | 0,5 s | Very subtle soft UI button tap, one tiny clean glass click, minimal and quiet, no voice |
| `notificacion.mp3` | Reel del día disponible | 0,5 s | Soft modern notification sound: two gentle crystalline bell tones, light and friendly, clean, no voice |

Variantes descartadas:

- `acierto_b` (0,7 s): Gentle modern UI correct answer sound: a single clear glass ping followed by a higher soft sparkle, airy and minimal, no voice
- `error_a` (0,7 s): Soft muted glass tap, two gentle descending low notes, calm and friendly app UI incorrect answer sound, not harsh, no buzzer, no voice
- `insignia_b` (1,8 s): Modern UI badge earned sound: soft glass bell arpeggio ascending with gentle shimmer and a warm pad, clean and premium, not cartoon, no voice

El toque se generó a 0,5 s (mínimo de la API) y quedó en 0,1 s de sonido audible tras el recorte.
