/**
 * CABINA EN VIVO (2026-12-05, tras el EP10 de la radio). Lo que aquella mañana obligó a hacer clic en OBS o a
 * reiniciarlo, aquí es un botón:
 *
 * - MANDO DE OBS: las escenas, «Pausa publicitaria» (va a la tanda y silencia al diputado y al micrófono: en la pausa de
 *   la radio se oyó al aire la conversación de la cabina con el diputado) y «Volver con el diputado», los audios, el
 *   modo radio y el diputado en VDO.Ninja (su enlace, su código y recargar su imagen). Lo cumple el script de OBS
 *   (`obs/wayra-cabina.lua`), que lee las órdenes de Wayra (`/api/obs/control`).
 * - VIDEOS POR ENLACE: tres ranuras; se pega el enlace (Facebook, YouTube…) y Wayra lo descarga a la ranura que la
 *   escena «Video N» de OBS ya muestra (`/api/obs/videos`).
 * - REVISIÓN PREVIA: un botón que mira OBS, el equipo, la red, Facebook, VDO.Ninja y los videos (`/api/obs/previa`).
 */
import { useCallback, useEffect, useState } from 'react'
import {
  Alert, Box, Button, Chip, CircularProgress, LinearProgress, Paper, Stack, Switch, TextField, ToggleButton,
  ToggleButtonGroup, Typography,
} from '@mui/material'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline'
import MicIcon from '@mui/icons-material/Mic'
import MicOffIcon from '@mui/icons-material/MicOff'
import PauseCircleOutlineIcon from '@mui/icons-material/PauseCircleOutline'
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutline'
import RefreshIcon from '@mui/icons-material/Refresh'
import ReplayIcon from '@mui/icons-material/Replay'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import { api } from '@qillqa/tiqsi'

const API = '/api/obs'
const CLAVE_ANTES_DE_PAUSA = 'wayra_antes_de_pausa'
const MICROFONO = 'Audio · Cabina'
/** Con qué micrófono habla el apoyo: el de la laptop o su celular por VDO.Ninja (mejor audio). Se recuerda aquí. */
const CLAVE_MICROFONO = 'wayra_microfono'
type Micro = 'laptop' | 'celular'
/** Lecturas siempre frescas: con `signal`, `api` no muestra «lo último visto» ni reusa lo leído hace segundos
 *  (Qillqa lo hace para que todo abra rápido; aquí sería mostrar OBS como estaba antes). */
const fresco = (ms: number): RequestInit => ({ signal: AbortSignal.timeout(ms) })

interface Audio { nombre: string; silenciado: boolean; activo: boolean; volumen: number }
export interface EstadoObs {
  vivo: boolean
  programa?: string
  previa?: string
  estudio?: boolean
  transmitiendo?: boolean
  grabando?: boolean
  resultado?: string
  escenas?: { nombre: string }[]
  audios?: Audio[]
  vdo_url?: string
  apoyo_url?: string
  fuente_vdo: string
  fuente_apoyo: string
  fuente_radio: string
}
type Orden = Record<string, string | boolean>

export async function ordenar(...ordenes: Orden[]) {
  await api(`${API}/control`, { method: 'POST', body: JSON.stringify({ ordenes }) })
}

/** El estado de OBS cada segundo y medio (lo escribe su script). */
export function usarEstadoObs(): EstadoObs | null {
  const [estado, setEstado] = useState<EstadoObs | null>(null)
  useEffect(() => {
    let vivo = true
    const leer = () => api<EstadoObs>(`${API}/control`, fresco(5000)).then((e) => vivo && setEstado(e)).catch(() => undefined)
    leer()
    const id = window.setInterval(leer, 1500)
    return () => { vivo = false; window.clearInterval(id) }
  }, [])
  return estado
}

function codigoVdo(url?: string): string {
  try {
    return url ? new URL(url).searchParams.get('view') ?? '' : ''
  } catch {
    return ''
  }
}

async function copiarTexto(texto: string) {
  try {
    await navigator.clipboard.writeText(texto)
  } catch {
    const t = document.createElement('textarea')
    t.value = texto
    document.body.appendChild(t)
    t.select()
    document.execCommand('copy')
    t.remove()
  }
}

function Seccion({ titulo, children, accion }: { titulo: string; children: React.ReactNode; accion?: React.ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: 2, display: 'grid', gap: 1.5, borderRadius: { xs: '16px', sm: '20px' } }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 1, flexWrap: 'wrap' }}>
        <Typography component="h3" variant="subtitle1" fontWeight={700}>{titulo}</Typography>
        {accion}
      </Box>
      {children}
    </Paper>
  )
}

export function MandoObs({ estado, modoRadio, onModoRadio }: {
  estado: EstadoObs | null
  modoRadio: boolean
  onModoRadio: (encender: boolean) => Promise<void>
}) {
  const [error, setError] = useState('')
  const [codigo, setCodigo] = useState('')
  const [senal, setSenal] = useState('')
  const [micro, setMicro] = useState<Micro>(() => {
    try { return (localStorage.getItem(CLAVE_MICROFONO) as Micro) || 'celular' } catch { return 'celular' }
  })
  const hacer = useCallback(async (...ordenes: Orden[]) => {
    setError('')
    try {
      await ordenar(...ordenes)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'OBS no recibió la orden.')
    }
  }, [])

  if (!estado) return <CircularProgress size={24} />
  const escenas = estado.escenas ?? []
  const tanda = escenas.find((e) => /tanda|pausa publi/i.test(e.nombre))?.nombre
  const hayCelular = !!estado.audios?.some((a) => a.nombre === estado.fuente_apoyo)
  const usaCelular = micro === 'celular' && hayCelular
  const fuenteMicro = usaCelular ? estado.fuente_apoyo : MICROFONO
  const otraFuente = usaCelular ? MICROFONO : estado.fuente_apoyo
  const microfono = estado.audios?.find((a) => a.nombre === fuenteMicro)
  const codigoApoyo = codigoVdo(estado.apoyo_url)
  // El celular solo manda audio (videodevice=0): no gasta su red en video.
  const enlaceApoyo = codigoApoyo ? `https://vdo.ninja/?push=${codigoApoyo}&videodevice=0` : ''

  async function elegirMicro(m: Micro) {
    setMicro(m)
    try { localStorage.setItem(CLAVE_MICROFONO, m) } catch { /* sin almacenamiento */ }
    // Nunca suenan los dos a la vez; y si estabas AL AIRE, sigues al aire con el otro (si el celular falla en
    // medio de una frase, un clic en «Laptop» y no te quedas callado).
    const alAire = microfono?.silenciado === false
    const nueva = m === 'celular' ? estado!.fuente_apoyo : MICROFONO
    const vieja = m === 'celular' ? MICROFONO : estado!.fuente_apoyo
    await hacer({ accion: 'silenciar', fuente: vieja, valor: true }, { accion: 'silenciar', fuente: nueva, valor: !alAire })
  }
  const invitado = estado.audios?.find((a) => a.nombre === estado.fuente_vdo)
  const codigoActual = codigoVdo(estado.vdo_url)
  const enlaceInvitado = codigoActual ? `https://vdo.ninja/?push=${codigoActual}` : ''

  async function pausa() {
    if (!tanda) return setError('No hay una escena de tanda o pausa publicitaria.')
    if (estado?.programa && estado.programa !== tanda) {
      try { localStorage.setItem(CLAVE_ANTES_DE_PAUSA, estado.programa) } catch { /* sin almacenamiento */ }
    }
    await hacer({ accion: 'escena', escena: tanda }, { accion: 'silenciar', fuente: estado!.fuente_vdo, valor: true },
      { accion: 'silenciar', fuente: MICROFONO, valor: true },
      ...(hayCelular ? [{ accion: 'silenciar', fuente: estado!.fuente_apoyo, valor: true }] : []))
  }

  async function volver() {
    let destino = ''
    try { destino = localStorage.getItem(CLAVE_ANTES_DE_PAUSA) ?? '' } catch { /* sin almacenamiento */ }
    if (!escenas.some((e) => e.nombre === destino)) destino = escenas.find((e) => e.nombre.startsWith('02'))?.nombre ?? ''
    if (!destino) return setError('Elige la escena a la que vuelves.')
    await hacer({ accion: 'escena', escena: destino }, { accion: 'silenciar', fuente: estado!.fuente_vdo, valor: false })
  }

  return (
    <Seccion titulo="Mando de OBS" accion={
      <Stack direction="row" spacing={1}>
        <Chip size="small" color={estado.vivo ? 'success' : 'error'} label={estado.vivo ? 'OBS conectado' : 'OBS sin conexión'} />
        {estado.transmitiendo && <Chip size="small" color="error" label="● EN VIVO" />}
        {estado.grabando && <Chip size="small" color="warning" label="Grabando" />}
      </Stack>
    }>
      {!estado.vivo && (
        <Alert severity="warning">
          Abre OBS con la colección del programa. Si ya está abierto, falta el script «wayra-cabina.lua» en Herramientas → Scripts.
        </Alert>
      )}
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
      {estado.vivo && (
        <>
          <Typography variant="body2" color="text.secondary">
            Al aire: <b>{estado.programa || '—'}</b>
            {estado.estudio && estado.previa ? <> · Vista previa: {estado.previa}</> : null}
            {estado.resultado ? <> · Último: {estado.resultado}</> : null}
          </Typography>
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            <Button variant="contained" color="warning" startIcon={<PauseCircleOutlineIcon />} onClick={pausa}>
              Pausa publicitaria
            </Button>
            <Button variant="contained" color="success" startIcon={<PlayCircleOutlineIcon />} onClick={volver}>
              Volver con el diputado
            </Button>
            <Button variant={microfono?.silenciado === false ? 'contained' : 'outlined'} color="error"
              startIcon={microfono?.silenciado === false ? <MicIcon /> : <MicOffIcon />}
              disabled={!microfono}
              onClick={() => hacer({ accion: 'silenciar', fuente: fuenteMicro, valor: !microfono?.silenciado },
                ...(hayCelular ? [{ accion: 'silenciar', fuente: otraFuente, valor: true }] : []))}>
              {microfono?.silenciado === false ? 'Mi micrófono: AL AIRE' : 'Mi micrófono: apagado'}
            </Button>
            {hayCelular && (
              <ToggleButtonGroup size="small" exclusive value={usaCelular ? 'celular' : 'laptop'} aria-label="Con qué micrófono hablo"
                onChange={(_, m: Micro | null) => { if (m) elegirMicro(m) }}>
                <ToggleButton value="celular">Celular</ToggleButton>
                <ToggleButton value="laptop">Laptop</ToggleButton>
              </ToggleButtonGroup>
            )}
            {hayCelular && usaCelular && (
              <Typography variant="caption" color="text.secondary" sx={{ alignSelf: 'center' }}>
                ¿Falla el celular? Pulsa «Laptop»: sigues al aire con la laptop.
              </Typography>
            )}
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, px: 1 }}>
              <Switch checked={modoRadio} inputProps={{ 'aria-label': 'Modo radio (sin video)' }} onChange={(_, v) => { onModoRadio(v).catch((e) => setError(String(e))) }} />
              <Typography variant="body2">Modo radio (sin video)</Typography>
            </Box>
          </Stack>
          <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: '1fr 1fr', sm: 'repeat(auto-fill, minmax(190px, 1fr))' } }}>
            {escenas.map(({ nombre }) => (
              <Button key={nombre} size="small" variant={nombre === estado.programa ? 'contained' : 'outlined'}
                color={nombre === estado.programa ? 'error' : 'inherit'} sx={{ justifyContent: 'flex-start', textTransform: 'none' }}
                onClick={() => hacer({ accion: 'escena', escena: nombre })}>
                {nombre}
              </Button>
            ))}
          </Box>
          <Typography variant="subtitle2" sx={{ mt: 1 }}>Audios</Typography>
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            {(estado.audios ?? []).map((a) => (
              <Chip key={a.nombre} icon={a.silenciado ? <MicOffIcon /> : <MicIcon />}
                color={a.silenciado ? 'default' : a.activo ? 'success' : 'info'} variant={a.silenciado ? 'outlined' : 'filled'}
                label={`${a.nombre}${a.silenciado ? ' · silenciado' : a.activo ? ' · al aire' : ''}`}
                onClick={() => hacer({ accion: 'silenciar', fuente: a.nombre, valor: !a.silenciado })} />
            ))}
          </Stack>
          {hayCelular && (
            <>
              <Typography variant="subtitle2" sx={{ mt: 1 }}>Tu celular como micrófono (VDO.Ninja)</Typography>
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ sm: 'center' }}>
                <TextField size="small" label="Ábrelo en tu celular, con audífonos" value={enlaceApoyo} InputProps={{ readOnly: true }} sx={{ flex: 1 }} />
                <Button startIcon={<ContentCopyOutlinedIcon />} disabled={!enlaceApoyo} onClick={() => copiarTexto(enlaceApoyo)}>Copiar</Button>
                <Button startIcon={<RefreshIcon />} onClick={() => hacer({ accion: 'recargar', fuente: estado.fuente_apoyo })}>
                  Reconectar
                </Button>
              </Stack>
            </>
          )}
          <Typography variant="subtitle2" sx={{ mt: 1 }}>Diputado (VDO.Ninja)</Typography>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} alignItems={{ sm: 'center' }}>
            <TextField size="small" label="Enlace para el diputado" value={enlaceInvitado} InputProps={{ readOnly: true }} sx={{ flex: 1 }} />
            <Button startIcon={<ContentCopyOutlinedIcon />} disabled={!enlaceInvitado} onClick={() => copiarTexto(enlaceInvitado)}>Copiar</Button>
            <Button startIcon={<RefreshIcon />} onClick={() => hacer({ accion: 'recargar', fuente: estado.fuente_vdo })}>
              Recargar su imagen
            </Button>
            {invitado && (
              <Button color={invitado.silenciado ? 'success' : 'warning'}
                onClick={() => hacer({ accion: 'silenciar', fuente: estado.fuente_vdo, valor: !invitado.silenciado })}>
                {invitado.silenciado ? 'Activar su voz' : 'Silenciar su voz'}
              </Button>
            )}
          </Stack>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
            <TextField size="small" label="Otro código o enlace de VDO.Ninja" value={codigo} sx={{ flex: 1 }}
              helperText="Si el diputado comparte su propio enlace, pégalo aquí: OBS pasa a verlo."
              onChange={(e) => setCodigo(e.target.value)} />
            <Button variant="outlined" disabled={!codigo.trim()} onClick={async () => {
              const pegado = codigo.trim()
              let c = pegado
              try {
                const u = new URL(pegado)
                c = u.searchParams.get('push') ?? u.searchParams.get('view') ?? u.searchParams.get('id') ?? pegado
              } catch { /* ya es un código */ }
              await hacer({ accion: 'vdo', codigo: c })
              setCodigo('')
            }}>Usar</Button>
          </Stack>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
            <TextField size="small" label="Señal en línea de la radio (http…)" value={senal} sx={{ flex: 1 }}
              helperText="Si el diputado entra por llamada a la radio: la escena «por la radio» retransmite esta señal."
              onChange={(e) => setSenal(e.target.value)} />
            <Button variant="outlined" disabled={!/^https?:\/\//.test(senal.trim())}
              onClick={() => hacer({ accion: 'senal_radio', url: senal.trim() })}>Poner</Button>
          </Stack>
        </>
      )}
    </Seccion>
  )
}

interface Ranura {
  ranura: number
  estado: 'vacia' | 'descargando' | 'lista' | 'error'
  existe: boolean
  titulo?: string
  url?: string
  progreso?: number
  duracion?: number | null
  error?: string
}

function minutos(s?: number | null) {
  if (!s) return ''
  return `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`
}

export function RanurasVideo({ estado }: { estado: EstadoObs | null }) {
  const [ranuras, setRanuras] = useState<Ranura[]>([])
  const [enlaces, setEnlaces] = useState<Record<number, string>>({})
  const [error, setError] = useState('')
  const leer = useCallback(() => api<Ranura[]>(`${API}/videos`, fresco(5000)).then(setRanuras).catch(() => undefined), [])
  useEffect(() => {
    leer()
    const id = window.setInterval(leer, 2000)
    return () => window.clearInterval(id)
  }, [leer])

  async function descargar(n: number) {
    setError('')
    try {
      await api(`${API}/videos/${n}`, { method: 'POST', body: JSON.stringify({ url: (enlaces[n] ?? '').trim() }) })
      setEnlaces({ ...enlaces, [n]: '' })
      leer()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo descargar.')
    }
  }
  const escenaDe = (n: number) => estado?.escenas?.find((e) => e.nombre.startsWith(`V${n} `))?.nombre

  return (
    <Seccion titulo="Videos por enlace">
      <Typography variant="body2" color="text.secondary">
        Pega el enlace (Facebook, YouTube, TikTok…) y pulsa «Descargar». El video queda en su ranura y la escena «Video N» de
        OBS lo muestra desde el inicio cada vez que sale al aire.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
      <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' } }}>
        {ranuras.map((r) => (
          <Paper key={r.ranura} variant="outlined" sx={{ p: 1.5, display: 'grid', gap: 1, borderRadius: '16px' }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography fontWeight={700}>Video {r.ranura}</Typography>
              <Chip size="small" label={{ vacia: 'Vacía', descargando: 'Descargando', lista: 'Lista', error: 'Error' }[r.estado]}
                color={{ vacia: 'default', descargando: 'info', lista: 'success', error: 'error' }[r.estado] as 'default'} />
            </Box>
            {r.titulo && <Typography variant="body2" noWrap title={r.titulo}>{r.titulo} {minutos(r.duracion)}</Typography>}
            {r.estado === 'descargando' && <LinearProgress variant={r.progreso ? 'determinate' : 'indeterminate'} value={r.progreso ?? 0} />}
            {r.estado === 'error' && <Alert severity="error" sx={{ py: 0 }}>{r.error}</Alert>}
            <TextField size="small" label="Enlace del video" value={enlaces[r.ranura] ?? ''}
              onChange={(e) => setEnlaces({ ...enlaces, [r.ranura]: e.target.value })} />
            <Stack direction="row" spacing={1}>
              <Button variant="outlined" size="small" disabled={r.estado === 'descargando' || !(enlaces[r.ranura] ?? '').startsWith('http')}
                onClick={() => descargar(r.ranura)}>Descargar</Button>
              <Button variant="contained" size="small" disabled={!r.existe || !escenaDe(r.ranura) || !estado?.vivo}
                onClick={() => ordenar({ accion: 'escena', escena: escenaDe(r.ranura)! })}>Al aire</Button>
              <Button size="small" startIcon={<ReplayIcon />} disabled={!r.existe || !estado?.vivo}
                onClick={() => ordenar({ accion: 'reiniciar_video', fuente: `Video · Ranura ${r.ranura}` })}>Inicio</Button>
            </Stack>
          </Paper>
        ))}
      </Box>
    </Seccion>
  )
}

interface Prueba { clave: string; titulo: string; estado: 'ok' | 'aviso' | 'fallo'; detalle: string }

export function RevisionPrevia() {
  const [pruebas, setPruebas] = useState<Prueba[]>()
  const [ocupado, setOcupado] = useState(false)
  async function revisar() {
    setOcupado(true)
    try {
      setPruebas(await api<Prueba[]>(`${API}/previa`, fresco(90_000)))
    } finally {
      setOcupado(false)
    }
  }
  const icono = { ok: <CheckCircleOutlineIcon color="success" />, aviso: <WarningAmberIcon color="warning" />, fallo: <ErrorOutlineIcon color="error" /> }
  return (
    <Seccion titulo="Revisión previa" accion={
      <Button variant="outlined" onClick={revisar} disabled={ocupado} startIcon={ocupado ? <CircularProgress size={16} /> : <RefreshIcon />}>
        Revisar ahora
      </Button>
    }>
      <Typography variant="body2" color="text.secondary">
        Hazla una hora antes de salir: OBS y su mando, el equipo sin tareas pesadas, la red, Facebook, VDO.Ninja y los videos.
      </Typography>
      {pruebas?.map((p) => (
        <Box key={p.clave} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
          {icono[p.estado]}
          <Typography variant="body2"><b>{p.titulo}:</b> {p.detalle}</Typography>
        </Box>
      ))}
    </Seccion>
  )
}

// ---- Imágenes de marca al aire (wayra/marca.py): la cabina elige y las escenas las cambian sin recargar ----

interface RanuraMarca { id: string; titulo: string; carpeta: string; ayuda: string }
interface ImagenMarca { ruta: string; carpeta: string; nombre: string }
interface MesaMarca {
  ranuras: RanuraMarca[]
  estado: { ranuras: Record<string, string>; revision: string }
  imagenes: ImagenMarca[]
}

const PROPIA = ''
const NINGUNA = 'ninguna'
const urlImagen = (ruta: string) => `${API}/marca/${ruta.split('/').map(encodeURIComponent).join('/')}`

function Miniatura({ ruta, alto = 96 }: { ruta: string; alto?: number }) {
  return (
    <Box sx={{
      height: alto, borderRadius: 1, display: 'grid', placeItems: 'center', overflow: 'hidden',
      // Damero: las imágenes de marca suelen tener fondo transparente (consignas, logotipos).
      backgroundColor: 'grey.800', backgroundSize: '16px 16px', backgroundPosition: '0 0, 8px 8px',
      backgroundImage: 'linear-gradient(45deg, rgba(255,255,255,.08) 25%, transparent 25%, transparent 75%, rgba(255,255,255,.08) 75%), linear-gradient(45deg, rgba(255,255,255,.08) 25%, transparent 25%, transparent 75%, rgba(255,255,255,.08) 75%)',
    }}>
      <Box component="img" src={urlImagen(ruta)} alt="" loading="lazy" decoding="async"
        sx={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain' }} />
    </Box>
  )
}

export function ImagenesDeMarca() {
  const [mesa, setMesa] = useState<MesaMarca | null>(null)
  const [abierta, setAbierta] = useState<string | null>(null)
  const [carpeta, setCarpeta] = useState('')
  const [enviando, setEnviando] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api<MesaMarca>(`${API}/marca-cabina`, fresco(10_000)).then(setMesa)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : 'No se pudo leer la carpeta de marca.'))
  }, [])

  async function elegir(ranura: string, ruta: string) {
    setError('')
    setEnviando(ranura)
    try {
      const estado = await api<MesaMarca['estado']>(`${API}/marca-al-aire`, {
        method: 'PUT', body: JSON.stringify({ ranuras: { [ranura]: ruta } }),
      })
      setMesa((m) => (m ? { ...m, estado } : m))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo cambiar la imagen.')
    } finally {
      setEnviando('')
    }
  }

  function abrir(r: RanuraMarca) {
    if (abierta === r.id) return setAbierta(null)
    setAbierta(r.id)
    setCarpeta(r.carpeta)
  }

  const carpetas = mesa ? [...new Set(mesa.imagenes.map((i) => i.carpeta))] : []
  const ranuraAbierta = mesa?.ranuras.find((r) => r.id === abierta)
  const enLaCarpeta = mesa?.imagenes.filter((i) => !carpeta || i.carpeta === carpeta) ?? []

  return (
    <Seccion titulo="Imágenes de marca">
      <Typography variant="body2" color="text.secondary">
        El retrato, la consigna y el logotipo de las escenas. Elige otra imagen y cambia al aire en unos segundos, sin
        recargar ni tocar OBS. «La de la escena» deja la que trae cada escena; «Ninguna» la quita.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
      {!mesa && !error && <CircularProgress size={24} />}
      {mesa && (
        <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' } }}>
          {mesa.ranuras.map((r) => {
            const actual = mesa.estado.ranuras[r.id] ?? PROPIA
            return (
              <Paper key={r.id} variant="outlined"
                sx={{ p: 1.5, display: 'grid', gap: 1, alignContent: 'start', borderRadius: '16px', borderColor: abierta === r.id ? 'primary.main' : undefined }}>
                <Typography fontWeight={700}>{r.titulo}</Typography>
                <Typography variant="caption" color="text.secondary">{r.ayuda}</Typography>
                {actual && actual !== NINGUNA
                  ? <Miniatura ruta={actual} />
                  : <Box sx={{ height: 96, borderRadius: 1, border: 1, borderStyle: 'dashed', borderColor: 'divider', display: 'grid', placeItems: 'center' }}>
                      <Typography variant="body2" color="text.secondary">{actual === NINGUNA ? 'Sin imagen' : 'La de cada escena'}</Typography>
                    </Box>}
                <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
                  <Button size="small" variant={abierta === r.id ? 'contained' : 'outlined'} onClick={() => abrir(r)}>
                    {abierta === r.id ? 'Cerrar' : 'Cambiar'}
                  </Button>
                  <Button size="small" disabled={actual === PROPIA || enviando === r.id} onClick={() => elegir(r.id, PROPIA)}>La de la escena</Button>
                  <Button size="small" color="warning" disabled={actual === NINGUNA || enviando === r.id} onClick={() => elegir(r.id, NINGUNA)}>Ninguna</Button>
                </Stack>
              </Paper>
            )
          })}
        </Box>
      )}
      {mesa && ranuraAbierta && (
        <Paper variant="outlined" sx={{ p: 1.5, display: 'grid', gap: 1, borderRadius: '16px' }}>
          <Typography fontWeight={700}>Elige la imagen para «{ranuraAbierta.titulo}»</Typography>
          <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
            {carpetas.map((c) => (
              <Chip key={c || 'raiz'} label={c || 'Sueltas'} size="small" clickable
                color={carpeta === c ? 'primary' : 'default'} onClick={() => setCarpeta(c)} />
            ))}
          </Stack>
          <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', maxHeight: 460, overflow: 'auto' }}>
            {enLaCarpeta.map((i) => {
              const elegida = mesa.estado.ranuras[ranuraAbierta.id] === i.ruta
              return (
                <Box key={i.ruta} component="button" type="button" title={i.ruta} disabled={!!enviando}
                  onClick={() => elegir(ranuraAbierta.id, i.ruta)}
                  sx={{
                    p: 0.5, border: 2, borderRadius: 1.5, cursor: 'pointer', bgcolor: 'transparent', color: 'inherit',
                    borderColor: elegida ? 'primary.main' : 'transparent', textAlign: 'left',
                    '&:hover': { borderColor: elegida ? 'primary.main' : 'divider' },
                  }}>
                  <Miniatura ruta={i.ruta} alto={110} />
                  <Typography variant="caption" noWrap component="div" sx={{ mt: 0.5 }}>
                    {elegida && <CheckCircleOutlineIcon sx={{ fontSize: 14, verticalAlign: 'text-bottom', mr: 0.5 }} color="primary" />}
                    {i.nombre}
                  </Typography>
                </Box>
              )
            })}
          </Box>
        </Paper>
      )}
    </Seccion>
  )
}

// ---- Dónde se usa cada pieza en OBS (wayra/escenas.py lee la colección de escenas activa) ----

/** Las escenas de OBS donde está una pieza y si alguna está al aire ahora. */
export function UsoEnObs({ escenas, programa, publicada }: { escenas: string[]; programa?: string; publicada?: boolean }) {
  const vertical = escenas.some((e) => e.endsWith('(vertical)'))
  const alAire = !!programa && escenas.includes(programa)
  let chip: React.ReactNode
  if (!escenas.length) chip = <Chip size="small" color="warning" variant="outlined" label="No está en ninguna escena de OBS" />
  else if (alAire && publicada !== false) chip = <Chip size="small" color="error" label="● Al aire ahora" />
  else if (alAire) chip = <Chip size="small" variant="outlined" label="Su escena está al aire (oculta)" />
  else if (vertical) chip = <Chip size="small" color="info" variant="outlined" label="En el vertical de TikTok" />
  else chip = <Chip size="small" variant="outlined" label="Su escena no está al aire" />
  return (
    <Box sx={{ display: 'grid', gap: 0.5 }}>
      <Box>{chip}</Box>
      {escenas.length > 0 && (
        <Typography variant="caption" color="text.secondary" title={escenas.join('\n')}
          sx={{ display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          En OBS: {escenas.join(' · ')}
        </Typography>
      )}
    </Box>
  )
}

// ---- Textos de las escenas: títulos, bajadas, firmas y redes de cada pantalla, cambiados al aire sin recargar ----

interface CampoEscena { clave: string; etiqueta: string; por_defecto: string; escena: string; cabina?: string | null }
interface PaginaEscena { pagina: string; fuentes: string[]; escenas: string[]; campos: CampoEscena[] }

function TarjetaDeTextos({ pagina, programa, onCambio }: { pagina: PaginaEscena; programa?: string; onCambio: () => void }) {
  const actual = useCallback(() => Object.fromEntries(pagina.campos.map((c) => [c.clave, c.cabina ?? c.escena])), [pagina])
  const [borrador, setBorrador] = useState<Record<string, string>>(actual)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { setBorrador(actual()) }, [actual])
  const cambiada = pagina.campos.some((c) => c.cabina != null)
  const hayCambios = pagina.campos.some((c) => (borrador[c.clave] ?? '') !== (c.cabina ?? c.escena))
  const titulo = pagina.fuentes.map((n) => n.replace(/^Wayra · /, '')).join(' · ')

  async function enviar(campos: Record<string, string> | null) {
    setOcupado(true)
    setError('')
    try {
      await api(`${API}/textos-al-aire`, { method: 'PUT', body: JSON.stringify({ pagina: pagina.pagina, campos }) })
      onCambio()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo cambiar el texto.')
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 1.5, display: 'grid', gap: 1.25, alignContent: 'start', borderRadius: '16px' }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
        <Typography fontWeight={700}>{titulo}</Typography>
        {cambiada && <Chip size="small" color="primary" variant="outlined" label="Cambiada" />}
      </Box>
      <UsoEnObs escenas={pagina.escenas} programa={programa} />
      {pagina.campos.map((c) => (
        <TextField key={c.clave} size="small" label={c.etiqueta} value={borrador[c.clave] ?? ''}
          placeholder={c.escena || c.por_defecto} inputProps={{ maxLength: 280 }}
          helperText={c.cabina != null && c.cabina !== c.escena ? `En la escena: «${c.escena || 'vacío'}»` : undefined}
          onChange={(e) => setBorrador({ ...borrador, [c.clave]: e.target.value })} />
      ))}
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Button variant="contained" size="small" disabled={ocupado || !hayCambios} onClick={() => enviar(borrador)}>
          Aplicar al aire
        </Button>
        <Button size="small" disabled={ocupado || !cambiada} onClick={() => enviar(null)}>Volver a los de la escena</Button>
      </Stack>
    </Paper>
  )
}

export function TextosDeEscenas({ estado }: { estado: EstadoObs | null }) {
  const [paginas, setPaginas] = useState<PaginaEscena[] | null>(null)
  const [error, setError] = useState('')
  const leer = useCallback(() => api<PaginaEscena[]>(`${API}/textos-cabina`, fresco(10_000)).then(setPaginas)
    .catch((e: unknown) => setError(e instanceof Error ? e.message : 'No se pudo leer las escenas de OBS.')), [])
  useEffect(() => { leer() }, [leer])

  return (
    <Seccion titulo="Textos de las escenas" accion={<Button size="small" startIcon={<RefreshIcon />} onClick={leer}>Releer OBS</Button>}>
      <Typography variant="body2" color="text.secondary">
        Títulos, bajadas, nombre del programa y redes de cada pantalla de OBS. Escribe y pulsa «Aplicar al aire»: el texto
        cambia en unos segundos, sin recargar. «Volver a los de la escena» deja los que trae la escena.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
      {!paginas && !error && <CircularProgress size={24} />}
      {paginas && !paginas.length && (
        <Alert severity="info">No hay escenas de OBS con textos: abre OBS con la colección del programa y pulsa «Releer OBS».</Alert>
      )}
      {paginas && (
        <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr', sm: 'repeat(auto-fill, minmax(300px, 1fr))' } }}>
          {paginas.map((p) => <TarjetaDeTextos key={p.pagina} pagina={p} programa={estado?.programa} onCambio={leer} />)}
        </Box>
      )}
    </Seccion>
  )
}
