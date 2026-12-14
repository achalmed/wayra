---
tipo: readme
estado: activo
---
# obs-studio/ — kit de gráficos para OBS Studio: pantallas, rótulos, tarjetas y overlays

Banners, overlays, rótulos (lower thirds), pantallas de transición y tarjetas para las transmisiones. Cada pieza
es una página web ligera que OBS carga como **Fuente de navegador** y que hereda colores y tipografías de
los tokens de Unancha (`tokens.css`, que sirve `/api/obs/tokens/`): si cambia un token, cambia todo el kit. Frente a PNG sueltos, da tres cosas: la misma
identidad que el resto del material, un mismo rótulo para infinitas personas (los textos van en la **URL**,
`?nombre=…&rol=…`) y elementos vivos (reloj, «EN VIVO» pulsante, ticker, animaciones de entrada).

**Todo trabaja en lienzo 1920×1080**: cada fuente mide lo mismo; los overlays son transparentes y pintan solo su
esquina o franja. El operador **apila** fuentes, no las reposiciona.

## Uso

1. Abre el **Kit de transmisiones** en Qillqa (o Wayra sola): el panel muestra todas las piezas por categoría, deja
   escribir los textos y **copia la URL lista para OBS**. Su lista de piezas, con sus campos y sus textos de ejemplo,
   es `catalogo.json`: una pieza nueva se agrega ahí.
2. En OBS: **Fuentes → ➕ → Navegador**; «Archivo local» con el `.html`, o la **URL** copiada del panel (mejor
   para rótulos con textos propios). **Ancho `1920` · Alto `1080`**, encima de la cámara.
3. Activa «Actualizar el navegador cuando la escena se active» para que las animaciones de entrada se repitan.

## Inventario

### 🖥️ Pantallas completas (`pantallas/`) — fondo opaco, ocupan todo
| Pieza | Para qué | Parámetros de URL |
|---|---|---|
| `en-breve.html` | «En breve comenzamos» (apertura) con reloj o cuenta regresiva | `evento`, `cuenta` (MM:SS), `cargo` |
| `portada.html` | Título/intro de cualquier acto | `acto`, `titulo`, `meta`, `modo` (papel·rojo·tinta·vino) |
| `pausa.html` | «Regresamos en breve» | `titulo`, `sub`, `cargo` |
| `problemas-tecnicos.html` | Interrupción técnica (ícono + texto) | `titulo`, `sub`, `cargo` |
| `cierre.html` | Despedida con redes | `titulo`, `sub`, `red1..red3`, `cargo` |
| `contacto.html` | Pantalla de contacto y redes | `titulo`, `sub`, `red1..red4` |

### 🎬 Overlays (`overlays/`) — transparentes, van SIEMPRE sobre el video
| Pieza | Para qué | Parámetros de URL |
|---|---|---|
| `marco-base.html` | **Frame base**: mosca de marca + franja de firma. Base de toda cobertura | `cargo`, `redes` |
| `en-vivo.html` | Indicador «EN VIVO» pulsante (esquina) | `texto`, `modo` (vivo·grabando) |
| `logo-bug.html` | Mosca/logo en esquina, sin franja inferior | `cargo` |
| `sello.html` | **Sello** del perfil fijo en esquina (mono o a color); el arte no está en el repo: llega por la URL desde las rutas del perfil (`rutas.sello`, `rutas.sello_color`) | `arte`, `arte_color`, `estilo` (placa·blanco·tinta·color·color-placa), `pos` (sup-der·sup-izq·inf-der·inf-izq), `ancho`, `opacidad` |
| `reloj.html` | Reloj + fecha en vivo | `pos` (arriba·abajo), `seg` (si·no) |
| `ticker.html` | Cintillo inferior con mensajes que corren | `etq`, `t1`..`t6` |

### 🏷️ Rótulos / lower thirds (`rotulos/`) — identifican, se rellenan por URL
| Pieza | Para qué | Parámetros de URL |
|---|---|---|
| `diputado.html` | Identifica al titular (nombre y cargo, del perfil) | `kicker`, `nombre`, `rol`, `quechua` |
| `entrevistado.html` | Identifica a cualquier persona | `kicker`, `nombre`, `rol` |
| `ubicacion.html` | Lugar + nombre del evento | `kicker`, `lugar`, `evento` |
| `tema.html` | Eje temático (Educación, Salud…) | `kicker`, `tema`, `bajada` |

### 🗂️ Tarjetas / chyrons (`tarjetas/`) — contenido puntual sobre el video
| Pieza | Para qué | Parámetros de URL |
|---|---|---|
| `breaking.html` | Última hora / comunicado / anuncio | `etq`, `subetq`, `titular`, `sub`, `modo` (puka·vino·amarillo) |
| `cita.html` | Frase destacada | `texto`, `autor` |
| `dato.html` | «El Dato» (estadística con fuente) | `kicker`, `cifra`, `label`, `fuente`, `llenas`, `total`, `modo` |
| `proyecto-ley.html` | Proyecto de ley / iniciativa | `estado`, `kicker`, `titulo`, `meta` |
| `pregunta.html` | Pregunta en pantalla (entrevistas) | `etq`, `texto` |
| `video-marco.html` | Marco «reproduciendo material» | `etq`, `credito` |

## Recetas

**Receta base (cobertura en vivo):** `cámara` + `overlays/marco-base` + `overlays/en-vivo` + el rótulo que toque
(+ `overlays/ticker`).

| situación | qué usar |
|---|---|
| entrevista en medios | receta base + `rotulos/entrevistado` + `rotulos/diputado` + `tarjetas/pregunta` |
| reunión institucional, con organizaciones o visita | receta base + `rotulos/ubicacion` + `rotulos/tema` o `rotulos/entrevistado` |
| conferencia de prensa | `pantallas/portada` → receta base + `rotulos/diputado` + `tarjetas/breaking` + `tarjetas/pregunta` |
| declaraciones, campo, traslado | `overlays/marco-base` + `rotulos/ubicacion` o `rotulos/diputado` (+ `overlays/reloj`) |
| antes, pausa, problemas, cierre | `pantallas/en-breve` · `pantallas/pausa` · `pantallas/problemas-tecnicos` · `pantallas/cierre` |
| anuncio, dato, cita, documento, video | `tarjetas/breaking` · `tarjetas/dato` · `tarjetas/cita` · `tarjetas/proyecto-ley` · `tarjetas/video-marco` |

Escenas que conviene crear una vez: **ESPERA** (`en-breve`), **INTRO** (`portada`), **EN VIVO** (receta base, con
los rótulos y tarjetas como fuentes ocultas que se muestran con el «ojito»), **PAUSA**, **PROBLEMAS** y **CIERRE**.

## Reglas de marca y de uso

- Color, tipografía, «el punto» y la franja de firma vienen del sistema (`puka.600`, `qillu.400`, Vino, Tinta,
  Papel; Archivo, Source Sans 3, Inter): nada de HEX sueltos ni de un color cambiado en una sola pieza.
- Sobriedad: sin iconografía militante ni cenefas; el rojo es acento, no fondo; el rojo de «EN VIVO» es la
  convención de televisión.
- `tarjetas/dato` exige fuente visible; en `tarjetas/breaking` para aclaraciones, el titular afirma el hecho
  verdadero y nunca repite el bulo (las plantillas `aclaracion/` de Unancha).
- En colegios y con menores: consentimiento por escrito y sin rostros identificables.
- Las redes reales se pasan por los parámetros `redes` / `red1..red4`; por defecto llevan valores de ejemplo.

## Estructura

| carpeta o archivo | qué es |
|---|---|
| `catalogo.json` | las piezas del panel (en Qillqa, Kit de transmisiones): archivo, categoría, campos y textos de ejemplo |
| `_base/obs.css` · `_base/obs.js` | estilos del kit (heredan de `tokens.css`; su cabecera describe el lenguaje visual: material, corte, línea de marca y luz) · parámetros por URL, reloj, ticker, cuenta regresiva |
| `pantallas/` · `overlays/` · `rotulos/` · `tarjetas/` | las piezas del inventario |

## Límites

- Las tipografías llegan de Google Fonts: sin conexión, caen al respaldo de los tokens (Arial, Calibri) y se ven
  algo distintas.
- El arte del sello no está en el repo: `overlays/sello.html` lo recibe por la URL desde el perfil.
- Ninguna pieza escribe lo de la entidad: el titular, el cargo, la organización, la región, la sede y el lema son
  marcadores `{{titular}}`, `{{cargo}}`, `{{organizacion}}`, `{{region}}`, `{{sede}}`, `{{lema}}` que `_base/obs.js`
  llena con `GET /api/obs/perfil` (el perfil de marca, `IDENTIDAD_PERFIL`); lo que llega por la URL manda. Sin
  servidor ni perfil salen los neutros. Mientras llegan (1,5 s como mucho), la pieza espera oculta y sin animar.
- Para cambiar un texto en vivo se cambia la URL de la fuente y se pulsa «Actualizar» en sus propiedades.
