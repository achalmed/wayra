/**
 * El módulo web del kit de transmisiones (proyecto Wayra, editores E1; fase 10.2b del contrato de Tiqsi, 2026-10-20): su
 * pantalla, su ruta y cómo entra al menú del anfitrión. Qillqa arma con esto su entrada en el menú (navegacion.ts) y su
 * ruta (App.tsx); la página del kit SOLO (src/wayra_sola.tsx), su cáscara mínima. Más adelante, Prensa podría reunirlo con los otros
 * tres editores.
 *
 * Rótulos, tarjetas, overlays y pantallas para las transmisiones: cada pieza es una página que OBS carga como Fuente de
 * navegador (1920×1080), con sus textos en la URL. La pantalla muestra el panel del kit, que arma y copia esa URL.
 */
import VideocamOutlinedIcon from '@mui/icons-material/VideocamOutlined'
import { definirModuloWeb } from '@qillqa/tiqsi'

export const WAYRA = definirModuloWeb({
  id: 'obs',
  nombre: 'Kit de transmisiones',
  corto: 'OBS',
  ruta: '/transmisiones',
  icono: VideocamOutlinedIcon,
  descripcion: 'Rótulos, tarjetas y overlays para transmitir con OBS: se arma la pieza y se copia su enlace.',
  opciones: [
    { etiqueta: 'Panel', ruta: '/transmisiones', icono: VideocamOutlinedIcon, ayuda: 'Todas las piezas, con sus textos y el enlace para OBS' },
  ],
  cargar: () => import('../../paginas/Transmisiones'),
})
