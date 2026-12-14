---
tipo: changelog
estado: activo
---
# CHANGELOG — wayra

## [Unreleased]

- **El panel del kit toma las superficies del mosaico** (2026-12-13, el lenguaje del Inicio de Qillqa): Transmisiones
  lleva su franja con el título y las acciones, y la Cabina en vivo sigue el mismo trazo; los overlays no cambian.

- **Los overlays, a nivel de señal** (2026-12-10, Edison: «que mejores visualmente todos los overlays, tiene que tener
  un alto nivel»): la hoja común (`kit/_base/obs.css`) cambia de lenguaje sin cambiar una sola clase ni el HTML de las
  piezas. Cuatro gestos, los mismos en todo el kit: **material** (los paneles oscuros llevan luz arriba, filo claro y
  sombra larga, no un bloque liso), **corte** (rótulos y etiquetas terminan en diagonal), **línea de marca** (una raya
  puka que acaba en q'illu remata franjas, tarjetas y pantallas) y **luz** (las pantallas completas tienen foco,
  penumbra y el punto de marca como resplandor; con retrato, se le pone detrás como contraluz ámbar). Los rótulos
  entran por barrido y el texto sube detrás; «EN VIVO» emite una onda; el marco de video son cuatro esquinas; el reloj
  y las redes van en fichas. El vertical (`pantallas/vertical.html`) habla el mismo lenguaje. Una etiqueta que la
  cabina deja en blanco ya no dibuja un bloque vacío. Solo `transform`, `opacity` y `clip-path` en movimiento (OBS
  pinta sin aceleración). Verificado con capturas de las 16 escenas y del lienzo vertical en OBS.

- **Textos de las escenas y qué está al aire** (2026-12-05, Edison: «que también se puedan cambiar los textos y
  títulos desde la cabina y los logos»; «saber cuáles se están usando en la transmisión»): sección «Textos de las
  escenas» con los campos de cada pantalla de OBS, leídos de su colección activa; `/api/obs/al-aire` reúne imágenes
  y textos en una sola consulta; ranura nueva «Logotipo del programa»; cada tarjeta dice en qué escenas está y si
  está al aire, muestra ejemplos en sus campos y en la vista previa, y trae «Usar el ejemplo» y «Vaciar».

- **Imágenes de marca al aire** (2026-12-05, Edison: «poder cambiar esas imágenes desde la cabina sin reiniciar»):
  sección «Imágenes de marca» de la cabina con cuatro ranuras (retrato, cuerpo entero, consigna, logotipo) y la
  galería de la carpeta de marca; las escenas las siguen con un fundido (`data-ranura`, `seguirMarca` en `obs.js`).
  El modo radio toma su retrato de la ranura (sale el campo `retrato` de su tarjeta) y el vertical lleva la consigna
  al pie, no un segundo retrato.

- **Marca en las piezas** (2026-12-05): Wayra sirve las imágenes de la carpeta de marca (`/api/obs/marca/…`,
  `WAYRA_MARCA`); el modo radio lleva el retrato del titular (ocupa el lugar de las ondas) y el vertical, retrato
  o consigna al pie, que se ocultan cuando sale la frase en grande.

- **Cabina en vivo** (2026-12-05, tras el EP10 de la radio: el video del invitado no se veía, los tres videos pedidos a
  última hora no estaban, en la pausa se oyó la cabina de la radio y cada ajuste obligó a reiniciar OBS): la cabina
  manda en OBS sin clics (escenas, pausa publicitaria, silencios, invitado de VDO.Ninja, señal de la radio) por el
  script `obs/wayra-cabina.lua`; publica en vivo frase en grande, titular, dato, pregunta, comentario destacado,
  proyecto de ley, cintillo y modo radio (piezas nuevas `tarjetas/frase.html`, `tarjetas/comentario.html`,
  `pantallas/modo-radio.html`); descarga videos por enlace a tres ranuras que OBS ya muestra; y revisa la transmisión
  antes de salir. `obs.js` repite la animación de entrada al cambiar y desvanece al ocultar.

- **Cabina de radio** (2026-12-04): publica u oculta los rótulos de invitado, tema, Parlamento y participación popular
  desde Qillqa. OBS consulta una URL fija por rótulo y conserva lo que ya estaba mostrando si se corta la conexión.

- **La fuente de «El Dato», en APA 7** (2026-11-16, Edison: «las fuentes deben ser estrictamente en sistema APA, en todo el
  sistema Qillqa y sus brazos»; qillqa/docs/decisiones.md §Toda fuente, en APA 7): la tarjeta sigue recibiendo la fuente
  como texto, pero su ejemplo y la ayuda del panel son una referencia APA 7 entera (autor con su nombre, año, título y URL),
  el título entre asteriscos sale en cursiva, la URL parte línea en vez de desbordar y el panel avisa sin bloquear si lo
  escrito no tiene la forma (`pareceApa` de `@qillqa/tiqsi/apa`; campos `apa` y `ayuda` del catálogo).

- **Diseño medido en el kit** (2026-11-14, qillqa/docs/plataforma/rediseno-macos.md §Todas las disciplinas): medido el
  panel (cuatro categorías, a 1280 y 375 px, sin fallos) y el contraste del texto de las 22 piezas y de cada modo de
  color. La marca (`.wordmark.on-dark`) salía en tinta sobre tinta en las pantallas oscuras y en la franja de firma del
  marco base (1,00:1): la regla solo miraba un `.on-dark` antepasado. El texto tenue sobre papel y blanco pasa a
  `--obs-tenue` (neutral-700, 5,1:1); el `--text-secondary` de la marca daba 3,4 y 3,9. La línea en quechua, sin la
  opacidad que le restaba contraste. La escala de 11 a 24 px no rige en las piezas: son gráficos de 1920 × 1080 para
  video, como las piezas de Awana.
### 2026-11-14 · Los textos del despacho, del perfil de marca

- Ninguna pieza del kit escribe ya lo del despacho: el titular, el cargo, la organización, la región, la sede y el lema
  son marcadores `{{…}}` (los de las plantillas de Unancha) que `kit/_base/obs.js` llena con `GET /api/obs/perfil`, los
  textos del perfil de marca (`IDENTIDAD_PERFIL`, `wayra/config.py::textos_del_perfil`; nunca sus rutas). Lo que llega
  por la URL manda; sin perfil, los neutros. La pieza espera oculta y sin animar hasta tenerlos (1,5 s como mucho).
- En el panel, esos campos arrancan vacíos con «Del perfil de marca» (`perfil: true` en `kit/catalogo.json`): vacíos
  no viajan en la URL y la pieza toma el perfil. Quien guardó en su aparato los textos de ejemplo de antes los quita con
  «Volver a los textos de ejemplo».
- Los ejemplos de los comentarios ya no nombran una provincia concreta.
- `/api/obs/perfil` es pública, como el resto del kit (OBS no inicia sesión): en Qillqa va declarada en
  `backend/tests/test_mesa_virtual.py` (`PUBLICAS_CONOCIDAS`), que debe fusionarse antes.

### 2026-11-13 · Efecto Von Restorff

- Los «Copiar» de cada pieza, delineados: con todos rellenos, ninguno resaltaba como la acción de la pantalla.

### Cambiado

- **El kit, oscuro en los dos modos** (2026-10-27, Edison): la pantalla va dentro de `SiempreOscuro` de Tiqsi, con el
  tema oscuro de Qillqa aunque el resto esté en claro, y su `Marco` va `oscuro` (también las barras).

- **El panel del kit, una pantalla de Qillqa** (2026-10-27, Edison: «integrar por completo a Qillqa como lo hicimos con el
  observatorio»). `web/src/paginas/Transmisiones.tsx` deja de mostrar `kit/index.html` en un marco (su fondo tinta fijo,
  sus tres letras de Google y el vino como acento) y dibuja el panel con los componentes, el modo claro u oscuro y los
  avisos del anfitrión: las cuatro categorías como opciones de la franja (`?cat=`), cada pieza a escala con sus campos y
  «Copiar» (copia oculta primero: vale sin HTTPS), lo escrito recordado en el aparato. El catálogo de las 22 piezas sale
  del HTML a `kit/catalogo.json` (lo sirve la ruta de siempre). Las piezas no cambian. `kit/index.html` se retiró al
  publicarse la web nueva (2026-10-27, 21:51).

### Añadido

- **Wayra nace** (2026-10-21, fase 10.3 de Qillqa): el kit de transmisiones sale de Qillqa (commit `397fe30`) con su
  backend (`wayra/`), su kit (`kit/`), sus pruebas, su paquete web `@qillqa/wayra`, su página sola y la receta de su
  demo (`demo/`, sobre `tiqsi.demo`); su prueba de fronteras exige que no importe nada de Qillqa.
