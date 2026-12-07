# Wayra — un kit de transmisiones para OBS

Wayra («viento» en quechua: «al aire») es un kit de gráficos para transmisiones en vivo con OBS Studio: rótulos,
tarjetas, overlays y pantallas que OBS carga como Fuente de navegador, con sus textos en la URL, y un panel que arma la
URL de cada pieza. Es un módulo de [Tiqsi](https://github.com/achalmed/tiqsi): funciona solo, con el anfitrión mínimo
de Tiqsi, o dentro de una plataforma que lo monte por su manifiesto (como Qillqa).

**Recorrido interactivo:** <https://achalmed.github.io/wayra/> (el código del sitio está en [`sitio/`](sitio/)).

```bash
/usr/bin/python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e '.[pruebas,sola]'   # requiere tiqsi
.venv/bin/python -m pytest -q tests
npm install && npm run web:construir
WAYRA_DIR=/ruta/wayra JWT_SECRET=<32 o más caracteres> WAYRA_WEB=web/dist .venv/bin/uvicorn wayra.sola:app --port 8036
```

Los colores y la letra de las piezas salen de un kit de identidad (`UNANCHA_DIR`). Esta es una **versión de
demostración**. Licencia: AGPL-3.0 (`LICENSE`).
