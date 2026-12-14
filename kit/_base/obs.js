/* ============================================================
   KIT OBS STUDIO — utilidades compartidas
   -----------------------------------------------------------------
   Hace que un MISMO archivo HTML sirva para infinitos casos:
   los textos se pasan por la URL (query string) y este script
   los inyecta. También mantiene el reloj y las cuentas regresivas.

   Lo que es de la entidad (titular, cargo, organización, región,
   sede, lema…) no está escrito en ninguna pieza: van marcadores
   {{titular}}, {{cargo}}… que se llenan con los textos del perfil
   de marca (GET /api/obs/perfil, IDENTIDAD_PERFIL en el servidor)
   o, sin servidor ni perfil, con los neutros de abajo.

   USO EN OBS (Browser Source):
     rotulos/entrevistado.html?nombre=María%20Quispe&rol=Presidenta%20JASS
   El panel del kit (Kit de transmisiones, en Qillqa) arma estas URLs por ti (solo copias y pegas).
   ============================================================ */
(function () {
  "use strict";

  // Lee un parámetro de la URL con valor por defecto.
  function qp(nombre, porDefecto) {
    var v = new URLSearchParams(location.search).get(nombre);
    return (v === null || v === "") ? (porDefecto == null ? "" : porDefecto) : v;
  }
  window.qp = qp;

  /* Pone un texto en un elemento y resalta (<em>) lo que venga entre *asteriscos*: «el pueblo *no se rinde*». */
  function resaltar(el, texto) {
    el.textContent = "";
    String(texto || "").split(/\*([^*]+)\*/).forEach(function (parte, i) {
      if (!parte) return;
      if (i % 2) { var em = document.createElement("em"); em.textContent = parte; el.appendChild(em); }
      else el.appendChild(document.createTextNode(parte));
    });
  }
  window.resaltar = resaltar;

  /* ---- Textos del perfil ----
     Los mismos marcadores y neutros que las plantillas de Unancha
     (plantillas/base/perfil.js) y el estudio de Prensa (TEXTOS_NEUTROS). */
  var NEUTROS = {titular: "Nombre Apellido", cargo: "Cargo o circunscripción", organizacion: "Nombre de la entidad",
    region: "Región", sede: "Ciudad", lugar: "Lugar del evento", lema: "Lema de la entidad", institucion: "Institución",
    entidad: "Entidad u organismo", correo: "correo@institucion.gob", web: "www.institucion.gob"};
  var RX = /\{\{(\w+)\}\}/g;

  function marcar(texto, textos) {
    return texto == null ? texto : String(texto).replace(RX, function (m, k) { return k in textos ? textos[k] : m; });
  }

  // Los textos del perfil que sirve la API del kit (al lado de la pieza: /api/obs/perfil), sin esperar más de 1,5 s.
  function textosDelPerfil() {
    var textos = Object.assign({}, NEUTROS);
    var ruta = location.pathname.match(/^(.*)\/video\/obs-studio\//);
    if (!/^https?:$/.test(location.protocol) || !ruta || !window.fetch) return Promise.resolve(textos);
    var pedido = fetch(ruta[1] + "/perfil", {cache: "no-store"})
      .then(function (r) { return r.ok ? r.json() : {}; })
      .then(function (d) { return Object.assign(textos, (d && d.textos) || {}); })
      .catch(function () { return textos; });
    var espera = new Promise(function (listo) { setTimeout(function () { listo(textos); }, 1500); });
    return Promise.race([pedido, espera]);
  }

  // Lo que quede con marcadores fuera de un data-param: textos sueltos, alt, title y el título de la página.
  function marcarDocumento(textos) {
    var paseo = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), nodo, lista = [];
    while ((nodo = paseo.nextNode())) if (nodo.nodeValue.indexOf("{{") >= 0) lista.push(nodo);
    lista.forEach(function (n) { n.nodeValue = marcar(n.nodeValue, textos); });
    document.querySelectorAll("[alt*='{{'],[title*='{{']").forEach(function (el) {
      ["alt", "title"].forEach(function (a) { var v = el.getAttribute(a); if (v) el.setAttribute(a, marcar(v, textos)); });
    });
    if (document.title) document.title = marcar(document.title, textos);
  }

  // Meses y días en español para el reloj/fecha.
  var MESES = ["enero","febrero","marzo","abril","mayo","junio","julio",
    "agosto","setiembre","octubre","noviembre","diciembre"];
  var DIAS = ["domingo","lunes","martes","miércoles","jueves","viernes","sábado"];

  function dos(n){ return (n < 10 ? "0" : "") + n; }

  function fechaLarga(d){
    return DIAS[d.getDay()] + ", " + d.getDate() + " de " + MESES[d.getMonth()] +
      " de " + d.getFullYear();
  }
  function horaHM(d){ return dos(d.getHours()) + ":" + dos(d.getMinutes()); }
  function horaHMS(d){ return horaHM(d) + ":" + dos(d.getSeconds()); }

  /* ---- Auto-relleno declarativo ----
     Cualquier elemento con data-param="clave" recibe el valor del query
     string; si no viene, usa su data-default (o el texto ya escrito),
     con sus marcadores {{…}} llenos del perfil.
     data-param-attr permite inyectar en un atributo (p.ej. estilo/color). */
  /* La URL de una imagen de marca servida por Wayra (`/api/obs/marca/…`): solo rutas simples a imágenes. */
  function urlDeMarca(valor) {
    var v = (valor || "").trim();
    if (!/^[\w\-./]+\.(png|jpe?g|webp|svg)$/i.test(v) || v.indexOf("..") >= 0) return "";
    var ruta = location.pathname.match(/^(.*)\/video\/obs-studio\//);
    return ruta ? ruta[1] + "/marca/" + v : "";
  }

  /* ---- Imágenes de marca al aire (ranuras) ----
     Una imagen con data-ranura="retrato|cuerpo|consigna|logo" muestra lo que la cabina eligió para esa ranura
     (`/api/obs/al-aire`, consultada cada 2 s): una ruta de la carpeta de marca, «» (la propia de la escena,
     la de su URL) o «ninguna» (sin imagen). El cambio entra con un fundido corto, sin recargar la fuente. */
  var marcaAlAire = { base: "", elegida: {} };

  function pintarImagen(el, propia) {
    if (propia !== undefined) el.setAttribute("data-propia", propia || "");
    var elegida = marcaAlAire.elegida[el.getAttribute("data-ranura")] || "";
    var src = elegida === "ninguna" ? ""
      : elegida && marcaAlAire.base ? marcaAlAire.base + "/marca/" + elegida.split("/").map(encodeURIComponent).join("/")
      : el.getAttribute("data-propia") || "";
    if ((el.getAttribute("src") || "") === src) return;
    el.setAttribute("data-pedida", src);
    if (!src) { el.removeAttribute("src"); el.style.display = "none"; return; }
    var previa = new Image();
    previa.onload = function () {
      if (el.getAttribute("data-pedida") !== src) return;   // llegó otra elección mientras cargaba
      var habia = el.hasAttribute("src") && el.style.display !== "none";
      function poner() { el.setAttribute("src", src); el.style.display = ""; el.style.opacity = ""; }
      if (!habia) return poner();
      el.style.transition = "opacity .25s ease";
      el.style.opacity = "0";
      setTimeout(poner, 250);
    };
    previa.src = src;
  }

  function baseDeMarca() {
    var ruta = location.pathname.match(/^(.*)\/video\/obs-studio\//);
    if (ruta && /^https?:$/.test(location.protocol)) return ruta[1];
    // Una página local de OBS (file://) pide sus imágenes a Wayra por URL completa: de ahí sale su dirección.
    var conUrl = Array.prototype.map.call(document.querySelectorAll("img[data-ranura]"), function (el) {
      return (el.getAttribute("data-propia") || "").match(/^(https?:\/\/.+?)\/marca\//);
    }).filter(Boolean)[0];
    return conUrl ? conUrl[1] : "http://127.0.0.1:8000/api/obs";
  }

  /* ---- Textos al aire ----
     Una página que no maneja otra tarjeta de la cabina (sin ?cabina=) toma también los textos que la cabina cambió
     para ella (wayra/escenas.py): su clave es su archivo («pantallas/vertical.html» del kit o «local/espera.html»
     para una página local de OBS). Sin cambio, cada elemento vuelve al texto de su escena (el de su URL). */
  function claveDePagina() {
    var ruta = location.pathname.match(/\/video\/obs-studio\/(.+)$/);
    if (ruta && /^https?:$/.test(location.protocol)) return decodeURIComponent(ruta[1]);
    return "local/" + decodeURIComponent(location.pathname.split("/").pop());
  }

  function camposDeTexto() {
    if (qp("cabina")) return [];
    return Array.prototype.filter.call(document.querySelectorAll("[data-param]"), function (el) {
      return el.tagName !== "IMG" && !el.hasAttribute("data-param-attr") && !el.hasAttribute("data-marca")
        && !el.hasAttribute("hidden");
    });
  }

  function pintarTextos(elementos, cambiados, textos) {
    elementos.forEach(function (el) {
      if (!el.hasAttribute("data-escena")) el.setAttribute("data-escena", el.textContent);
      var clave = el.getAttribute("data-param");
      var val = Object.prototype.hasOwnProperty.call(cambiados, clave)
        ? marcar(cambiados[clave], textos) : el.getAttribute("data-escena");
      var ocultar = el.hasAttribute("data-ocultar-si-vacio") && !val;
      if (el.textContent === val && (el.style.display === "none") === ocultar) return;
      el.style.transition = "opacity .2s ease";
      el.style.opacity = "0";
      setTimeout(function () {
        el.textContent = val;
        el.style.display = ocultar ? "none" : "";
        el.style.opacity = "";
      }, 200);
    });
  }

  /* Imágenes por ranura y textos por página: una sola consulta cada 2 s a /api/obs/al-aire. */
  function seguirAlAire(textos) {
    // Solo dentro de OBS (obs-browser define window.obsstudio) o con ?al_aire=1: las vistas previas del panel
    // muestran lo que se está escribiendo, no lo que está al aire.
    if (!window.obsstudio && qp("al_aire") !== "1") return;
    var imagenes = document.querySelectorAll("img[data-ranura]");
    var campos = camposDeTexto();
    if (!imagenes.length && !campos.length) return;
    marcaAlAire.base = baseDeMarca();
    var pagina = claveDePagina(), revision;
    function consultar() {
      fetch(marcaAlAire.base + "/al-aire", { cache: "no-store", signal: AbortSignal.timeout(3000) })
        .then(function (r) { if (!r.ok) throw new Error("Sin Wayra"); return r.json(); })
        .then(function (e) {
          if (e.revision === revision) return;
          revision = e.revision;
          marcaAlAire.elegida = e.ranuras || {};
          imagenes.forEach(function (el) { pintarImagen(el); });
          pintarTextos(campos, (e.textos || {})[pagina] || {}, textos);
        }).catch(function () { /* sin Wayra, cada escena se queda como está */ })
        .finally(function () { setTimeout(consultar, 2000); });
    }
    consultar();
  }

  function autollenar(textos, publicados) {
    document.querySelectorAll("[data-param]").forEach(function (el) {
      var clave = el.getAttribute("data-param");
      var def = el.getAttribute("data-default");
      if (def === null) def = el.textContent; // usa el contenido de plantilla
      var val = publicados ? publicados[clave] || "" : marcar(qp(clave, def), textos);
      var attr = el.getAttribute("data-param-attr");
      if (el.hasAttribute("data-ranura")) {
        // La de la escena queda como propia; la cabina puede cambiarla al aire (pintarImagen).
        pintarImagen(el, el.hasAttribute("data-marca") ? urlDeMarca(val) : (val || "").trim());
        return;
      }
      if (el.hasAttribute("data-marca")) {
        // Una imagen de marca (retrato, logotipo): el valor es su ruta dentro de la carpeta de marca de Wayra.
        var src = urlDeMarca(val);
        if (src) el.setAttribute("src", src); else el.removeAttribute("src");
        el.style.display = src ? "" : "none";
        return;
      }
      if (attr) { if (val) el.setAttribute(attr, val); }
      else { el.textContent = val; }
      // Oculta el elemento si el valor queda vacío y se pidió ocultar.
      if (el.hasAttribute("data-ocultar-si-vacio")) el.style.display = val ? "" : "none";
    });
  }

  /* ---- Reloj en vivo ----
     [data-reloj] → HH:MM ; [data-reloj="seg"] → HH:MM:SS ; [data-fecha] → fecha larga. */
  function tic() {
    var d = new Date();
    document.querySelectorAll("[data-reloj]").forEach(function (el) {
      el.textContent = el.getAttribute("data-reloj") === "seg" ? horaHMS(d) : horaHM(d);
    });
    document.querySelectorAll("[data-fecha]").forEach(function (el) {
      el.textContent = fechaLarga(d);
    });
  }

  /* ---- Cuenta regresiva ----
     Un elemento [data-cuenta="MM:SS"] descuenta hasta 00:00.
     Al llegar a cero dispara el evento "cuenta-fin" en document. */
  function iniciarCuenta() {
    var el = document.querySelector("[data-cuenta]");
    if (!el) return;
    var partes = (el.getAttribute("data-cuenta") || "5:00").split(":");
    var total = (parseInt(partes[0], 10) || 0) * 60 + (parseInt(partes[1], 10) || 0);
    function pinta() {
      var m = Math.floor(total / 60), s = total % 60;
      el.textContent = m + ":" + dos(s);
    }
    pinta();
    var id = setInterval(function () {
      total--;
      if (total <= 0) { total = 0; pinta(); clearInterval(id);
        document.dispatchEvent(new Event("cuenta-fin")); return; }
      pinta();
    }, 1000);
  }

  /* ---- Duplica el contenido del ticker para bucle continuo ----
     El CSS desplaza -50%; por eso el contenido debe estar dos veces. */
  function prepararTicker() {
    var track = document.querySelector(".ticker__track");
    if (track && !track.dataset.dup) {
      track.innerHTML += track.innerHTML;
      track.dataset.dup = "1";
    }
  }

  /* Vuelve a correr las animaciones de entrada (anim-*): un cambio publicado desde la cabina se nota al aire. */
  function reanimar() {
    document.querySelectorAll('[class*="anim-"], [class*="anim-"] *').forEach(function (el) {
      el.style.animation = "none";
      void el.offsetWidth;
      el.style.animation = "";
    });
  }

  function seguirCabina(fuente, ruta, textos) {
    var revision, alAire = false, salida;
    document.body.style.visibility = "hidden";
    function consultar() {
      fetch(ruta[1] + "/cabina/" + encodeURIComponent(fuente), {
        cache: "no-store",
        signal: AbortSignal.timeout(3000)
      }).then(function (r) {
        if (!r.ok) throw new Error("Cabina no disponible");
        return r.json();
      }).then(function (estado) {
        if (estado.archivo !== ruta[2] || estado.revision === revision) return;
        revision = estado.revision;
        clearTimeout(salida);
        if (estado.visible) {
          autollenar(textos, estado.campos);
          document.body.classList.remove("saliendo");
          document.body.style.visibility = "";
          reanimar();
          alAire = true;
        } else if (alAire) {
          // Se desvanece (body.saliendo, en obs.css) y después se oculta.
          document.body.classList.add("saliendo");
          salida = setTimeout(function () {
            document.body.style.visibility = "hidden";
            document.body.classList.remove("saliendo");
          }, 400);
          alAire = false;
        } else {
          document.body.style.visibility = "hidden";
        }
      }).catch(function () {
        // Un corte de red conserva el rótulo que ya estaba al aire.
      }).finally(function () { setTimeout(consultar, 1000); });
    }
    consultar();
  }

  function arranque() {
    textosDelPerfil().then(function (textos) {
      var fuente = qp("cabina");
      var ruta = location.pathname.match(/^(.*)\/video\/obs-studio\/(.+)$/);
      if (fuente && ruta && /^https?:$/.test(location.protocol)) seguirCabina(fuente, ruta, textos);
      else if (qp("borrador") === "1") {
        var campos = Object.fromEntries(new URLSearchParams(location.search));
        // La vista previa de la cabina se ve si tiene su campo principal (?principal=…); sin él, el de los rótulos.
        var principal = qp("principal");
        var texto = principal ? campos[principal] : (campos.nombre || campos.tema);
        document.body.style.visibility = (texto || "").trim() ? "" : "hidden";
        autollenar(textos, campos);
      }
      else autollenar(textos);
      marcarDocumento(textos);
      seguirAlAire(textos);
      prepararTicker();
      tic();
      setInterval(tic, 1000);
      iniciarCuenta();
      document.documentElement.removeAttribute("data-cargando");
    });
  }

  // Hasta tener los textos, la pieza no se ve ni anima (obs.css): en OBS no asoma un marcador ni un neutro.
  document.documentElement.setAttribute("data-cargando", "");

  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", arranque);
  else arranque();
})();
