/**
 * KIT DE TRANSMISIONES (proyecto Wayra, editores E1; fase 10.2b, 2026-10-20) — el panel del kit de OBS en el marco del
 * anfitrión. El panel (`index.html` del kit) muestra cada pieza, deja escribir sus textos y copia la URL lista para pegar en
 * OBS («Fuentes → Navegador», 1920×1080). Lo sirve la API del módulo (`/api/obs/`), pública: OBS no inicia sesión.
 */
import { Box } from '@mui/material'
import { Marco } from '@qillqa/tiqsi'

/** Donde el kit (Wayra) sirve su panel y sus piezas. */
const PANEL = '/api/obs/video/obs-studio/index.html'

export default function Transmisiones() {
  return (
    <Marco modulo="obs">
      <Box
        component="iframe"
        title="Kit de transmisiones para OBS"
        src={PANEL}
        sx={{ flex: 1, width: '100%', border: 0, display: 'block', bgcolor: 'background.default' }}
      />
    </Marco>
  )
}
