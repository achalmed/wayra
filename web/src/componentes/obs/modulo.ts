/**
 * El módulo web del kit de transmisiones (proyecto Wayra, editores E1; fase 10.2b del contrato de Tiqsi, 2026-10-20): su
 * pantalla, su ruta y cómo entra al menú del anfitrión. Qillqa arma con esto su entrada en el menú (navegacion.ts) y su
 * ruta (App.tsx); la página del kit SOLO (src/wayra_sola.tsx), su cáscara mínima. Más adelante, Prensa podría reunirlo con los otros
 * tres editores.
 *
 * Rótulos, tarjetas, overlays y pantallas para las transmisiones: cada pieza es una página que OBS carga como Fuente de
 * navegador (1920×1080), con sus textos en la URL. Desde el 2026-10-27 la pantalla es del anfitrión (no un marco): sus
 * opciones son las cuatro categorías del catálogo (`kit/catalogo.json`), por la consulta (`?cat=`).
 */
import TuneOutlinedIcon from '@mui/icons-material/TuneOutlined'
import VideocamOutlinedIcon from '@mui/icons-material/VideocamOutlined'
import SlideshowOutlinedIcon from '@mui/icons-material/SlideshowOutlined'
import LayersOutlinedIcon from '@mui/icons-material/LayersOutlined'
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined'
import ViewCarouselOutlinedIcon from '@mui/icons-material/ViewCarouselOutlined'
import { definirModuloWeb } from '@qillqa/tiqsi'

export const WAYRA = definirModuloWeb({
  id: 'obs',
  nombre: 'Kit de transmisiones',
  corto: 'OBS',
  ruta: '/transmisiones',
  icono: VideocamOutlinedIcon,
  descripcion: 'Rótulos, tarjetas y overlays para transmitir con OBS y una cabina para publicar cambios en vivo.',
  opciones: [
    { etiqueta: 'Cabina de radio', ruta: '/transmisiones?cat=cabina', icono: TuneOutlinedIcon, ayuda: 'Mando de OBS, rótulos, tarjetas, modo radio y videos, en vivo' },
    { etiqueta: 'Pantallas', ruta: '/transmisiones', icono: SlideshowOutlinedIcon, ayuda: 'Escenas de espera, pausa, cierre y portada' },
    { etiqueta: 'Overlays', ruta: '/transmisiones?cat=overlays', icono: LayersOutlinedIcon, ayuda: 'Marco, «En vivo», mosca, reloj y cintillo sobre el video' },
    { etiqueta: 'Rótulos', ruta: '/transmisiones?cat=rotulos', icono: BadgeOutlinedIcon, ayuda: 'Quién habla, desde dónde y de qué tema' },
    { etiqueta: 'Tarjetas', ruta: '/transmisiones?cat=tarjetas', icono: ViewCarouselOutlinedIcon, ayuda: 'Última hora, cita, dato, proyecto de ley y pregunta' },
  ],
  cargar: () => import('../../paginas/Transmisiones'),
})
