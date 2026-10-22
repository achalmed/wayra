/* ============================================================
   KIT OBS STUDIO — utilidades compartidas · Despacho congresal
   -----------------------------------------------------------------
   Hace que un MISMO archivo HTML sirva para infinitos casos:
   los textos se pasan por la URL (query string) y este script
   los inyecta. También mantiene el reloj y las cuentas regresivas.

   USO EN OBS (Browser Source):
     rotulos/entrevistado.html?nombre=María%20Quispe&rol=Presidenta%20JASS
   El index.html arma estas URLs por ti (solo copias y pegas).
   ============================================================ */
(function () {
  "use strict";

  // Lee un parámetro de la URL con valor por defecto.
  function qp(nombre, porDefecto) {
    var v = new URLSearchParams(location.search).get(nombre);
    return (v === null || v === "") ? (porDefecto == null ? "" : porDefecto) : v;
  }
  window.qp = qp;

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
     string; si no viene, usa su data-default (o el texto ya escrito).
     data-param-attr permite inyectar en un atributo (p.ej. estilo/color). */
  function autollenar() {
    document.querySelectorAll("[data-param]").forEach(function (el) {
      var clave = el.getAttribute("data-param");
      var def = el.getAttribute("data-default");
      if (def === null) def = el.textContent; // usa el contenido de plantilla
      var val = qp(clave, def);
      var attr = el.getAttribute("data-param-attr");
      if (attr) { if (val) el.setAttribute(attr, val); }
      else { el.textContent = val; }
      // Oculta el elemento si el valor queda vacío y se pidió ocultar.
      if (!val && el.hasAttribute("data-ocultar-si-vacio")) el.style.display = "none";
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

  function arranque() {
    autollenar();
    prepararTicker();
    tic();
    setInterval(tic, 1000);
    iniciarCuenta();
  }

  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", arranque);
  else arranque();
})();
