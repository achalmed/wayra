/**
 * KIT DE TRANSMISIONES (proyecto Wayra) — una pantalla del anfitrión, no una página en un marco (2026-10-27; Edison: «el
 * módulo de kit de OBS… hay que integrar por completo a Qillqa como lo hicimos con el observatorio»). Antes el panel era
 * `kit/index.html` en un marco, con sus propios colores, su letra y su modo oscuro fijo; ahora esta pantalla lo dibuja con
 * los componentes, la letra, el modo y los avisos de quien la muestra, y el catálogo de piezas sale de `kit/catalogo.json`.
 *
 * Las PIEZAS sí llevan la identidad de la marca (son lo que se ve en la transmisión): cada tarjeta muestra la pieza real a
 * escala, deja escribir sus textos y copia la URL lista para OBS («Fuentes → Navegador», 1920×1080). Las sirve la API del
 * módulo (`/api/obs/`), pública: OBS no inicia sesión.
 *
 *   /transmisiones                 Pantallas
 *   /transmisiones?cat=overlays    Overlays · ?cat=rotulos Rótulos · ?cat=tarjetas Tarjetas
 *
 * Lo escrito en cada pieza se recuerda en este aparato (el operador repite nombres y cargos). La pantalla es OSCURA en
 * los dos modos (Edison 2026-10-27: «la mediateca y kit de transmisiones por defecto deben ser modo oscuro, incluso
 * cuando los demás estén en modo claro»): el marco va `oscuro` (barras incluidas) y el contenido en `SiempreOscuro`.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import {
  Alert, Box, Button, Chip, CircularProgress, IconButton, MenuItem, Paper, Snackbar, TextField, Tooltip, Typography,
} from '@mui/material'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import RestoreIcon from '@mui/icons-material/Restore'
import { BotonAyuda, FranjaTitulo, Marco, api, servicio, usarPaleta } from '@qillqa/tiqsi'
import { SiempreOscuro } from '@qillqa/tiqsi/estilo'
import { pareceApa } from '@qillqa/tiqsi/apa'
import { ImagenesDeMarca, MandoObs, RanurasVideo, RevisionPrevia, TextosDeEscenas, UsoEnObs, usarEstadoObs } from './CabinaEnVivo'

/** Donde el kit (Wayra) sirve sus piezas y su catálogo. */
const KIT = '/api/obs/video/obs-studio/'
const CLAVE_VALORES = 'wayra_valores'
const EVENTO_AVISO = 'wayra:aviso'

interface Campo {
  clave: string
  etiqueta: string
  /** El texto de ejemplo con que arranca el campo. */
  ejemplo?: string
  /** Si la pieza solo admite unos valores (el primero es el de la pieza sin nada). */
  opciones?: string[]
  /** Vacío, la pieza lo toma del perfil de marca (titular, cargo, lema…): el campo arranca vacío y no viaja. */
  perfil?: boolean
  /** Una línea de ayuda bajo el campo. */
  ayuda?: string
  /** Es una fuente: se escribe en APA 7 y, si no tiene la forma, se avisa sin bloquear (2026-11-16). */
  apa?: boolean
}
interface Pieza {
  categoria: string
  archivo: string
  titulo: string
  descripcion: string
  /** Ocupa toda la pantalla (fondo opaco); si no, es transparente y va sobre el video. */
  pantalla: boolean
  campos: Campo[]
}
interface Catalogo {
  categorias: { nombre: string; descripcion: string }[]
  piezas: Pieza[]
}
type Valores = Record<string, string>

/** «Rótulos» → «rotulos»: la clave de la categoría en la dirección. */
const clave = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

function valoresIniciales(p: Pieza): Valores {
  return Object.fromEntries(p.campos.map((c) => [c.clave, c.opciones ? '' : c.ejemplo ?? '']))
}

function leerGuardados(): Record<string, Valores> {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_VALORES) || '{}')
  } catch {
    return {}
  }
}

function guardar(archivo: string, valores: Valores | null) {
  try {
    const todos = leerGuardados()
    if (valores) todos[archivo] = valores
    else delete todos[archivo]
    localStorage.setItem(CLAVE_VALORES, JSON.stringify(todos))
  } catch {
    /* sin almacenamiento, no se recuerda */
  }
}

/** La URL de una pieza con sus textos: la que se pega en OBS (lo vacío no viaja). */
function urlDe(p: Pieza, valores: Valores): string {
  const consulta = new URLSearchParams()
  for (const c of p.campos) if (valores[c.clave]) consulta.set(c.clave, valores[c.clave])
  const base = new URL(KIT + p.archivo, window.location.origin).href
  return consulta.size ? `${base}?${consulta}` : base
}

function avisarBreve(texto: string) {
  let f: ((t: string) => void) | undefined
  try {
    f = servicio<(t: string) => void>('avisos.breve')
  } catch {
    f = undefined
  }
  if (f) f(texto)
  else window.dispatchEvent(new CustomEvent(EVENTO_AVISO, { detail: texto }))
}

/** Copia el enlace: primero con una copia oculta (como Ctrl+C: vale dentro del clic aunque el sitio no tenga HTTPS o el
 *  permiso del portapapeles esté negado, como en la red del despacho) y, si el navegador no la admite, con el moderno. */
async function copiar(texto: string) {
  const copia = document.createElement('textarea')
  copia.value = texto
  copia.setAttribute('readonly', '')
  Object.assign(copia.style, { position: 'fixed', left: '-10000px', top: '0' })
  document.body.appendChild(copia)
  copia.select()
  copia.setSelectionRange(0, texto.length)
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  } finally {
    copia.remove()
  }
  if (!ok) {
    try {
      await navigator.clipboard.writeText(texto)
      ok = true
    } catch {
      ok = false
    }
  }
  avisarBreve(ok ? 'Enlace copiado' : 'No se pudo copiar: abra la pieza y copie su dirección')
}

/** La pieza real a escala: un lienzo de 1920×1080 encogido al ancho de la tarjeta. */
function Vista({ pieza, url }: { pieza: Pieza; url: string }) {
  const PALETA = usarPaleta()
  const caja = useRef<HTMLDivElement>(null)
  const [escala, setEscala] = useState(0)
  // Se espera a que se deje de escribir para no recargar la pieza en cada tecla.
  const [src, setSrc] = useState(url)
  useEffect(() => {
    const t = window.setTimeout(() => setSrc(url), 350)
    return () => window.clearTimeout(t)
  }, [url])
  useEffect(() => {
    const el = caja.current
    if (!el) return
    const medir = () => setEscala(el.clientWidth / 1920)
    medir()
    const ro = new ResizeObserver(medir)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return (
    <Box
      ref={caja}
      sx={{
        position: 'relative', aspectRatio: '16 / 9', overflow: 'hidden', bgcolor: PALETA.oscuroVisor,
        // Un fondo de video neutro, oscuro en los dos modos, para ver la transparencia de los overlays.
        backgroundImage: pieza.pantalla ? 'none'
          : `linear-gradient(135deg, ${PALETA.oscuroVisor}, color-mix(in srgb, ${PALETA.oscuroVisor} 55%, ${PALETA.textoTenue}))`,
        borderBottom: '1px solid', borderColor: 'divider',
      }}
    >
      {escala > 0 && (
        <Box
          component="iframe"
          title={pieza.titulo}
          src={src}
          loading="lazy"
          tabIndex={-1}
          sx={{
            position: 'absolute', top: 0, left: 0, width: 1920, height: 1080, border: 0, pointerEvents: 'none',
            transform: `scale(${escala})`, transformOrigin: 'top left',
            // El mismo esquema que la pieza: si difiere (Qillqa en oscuro), el navegador pinta el marco opaco y un overlay
            // transparente se vería sobre blanco.
            colorScheme: 'light',
          }}
        />
      )}
    </Box>
  )
}

function Tarjeta({ pieza }: { pieza: Pieza }) {
  const iniciales = valoresIniciales(pieza)
  const [valores, setValores] = useState<Valores>(() => ({ ...iniciales, ...leerGuardados()[pieza.archivo] }))
  const url = urlDe(pieza, valores)
  // La vista previa muestra siempre algo: lo escrito o, si está vacío, el ejemplo.
  const urlVista = urlDe(pieza, Object.fromEntries(pieza.campos.map((c) => [c.clave, valores[c.clave] || (c.opciones?.[0] ?? c.ejemplo ?? '')])))
  const tocado = pieza.campos.some((c) => (valores[c.clave] ?? '') !== iniciales[c.clave])
  const impar = pieza.campos.length % 2 === 1

  const poner = (k: string, v: string) => {
    const nuevos = { ...valores, [k]: v }
    setValores(nuevos)
    guardar(pieza.archivo, nuevos)
  }
  const restablecer = () => {
    setValores(iniciales)
    guardar(pieza.archivo, null)
  }

  return (
    <Paper variant="outlined" sx={{ display: 'flex', flexDirection: 'column', overflow: 'hidden', borderRadius: '16px' }}>
      <Vista pieza={pieza} url={urlVista} />
      <Box sx={{ p: 2, display: 'flex', flexDirection: 'column', gap: 1.5, flex: 1 }}>
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography sx={{ fontWeight: 600, flex: 1, minWidth: 0 }} noWrap>{pieza.titulo}</Typography>
            <Chip size="small" label={pieza.pantalla ? 'Pantalla' : 'Sobre el video'} sx={{ bgcolor: 'action.hover', color: 'text.secondary' }} />
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>{pieza.descripcion}</Typography>
        </Box>
        <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, flex: 1, alignContent: 'start' }}>
          {pieza.campos.map((c, i) => {
            // El último de un número impar de campos ocupa la fila entera.
            const ancho = impar && i === pieza.campos.length - 1 ? { gridColumn: { sm: '1 / -1' } } : undefined
            return c.opciones ? (
              <TextField key={c.clave} select size="small" label={c.etiqueta} value={valores[c.clave] || c.opciones[0]} sx={ancho}
                onChange={(e) => poner(c.clave, e.target.value === c.opciones![0] ? '' : e.target.value)}>
                {c.opciones.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
              </TextField>
            ) : (
              <TextField key={c.clave} size="small" label={c.etiqueta} value={valores[c.clave] ?? ''} sx={ancho}
                placeholder={c.perfil ? 'Del perfil de marca' : c.ejemplo} multiline={c.apa} maxRows={c.apa ? 4 : undefined}
                // Una fuente, en APA 7 (2026-11-16, qillqa/docs/decisiones.md §Toda fuente, en APA 7): la ayuda y, si lo
                // escrito no tiene la forma, un aviso que no bloquea.
                helperText={c.apa && (valores[c.clave] ?? '').trim() && !pareceApa(valores[c.clave] ?? '')
                  ? 'No parece una referencia APA 7: autor, el año entre paréntesis, el título y la URL.' : c.ayuda}
                FormHelperTextProps={{ sx: { color: c.apa && (valores[c.clave] ?? '').trim() && !pareceApa(valores[c.clave] ?? '') ? 'warning.main' : undefined } }}
                onChange={(e) => poner(c.clave, e.target.value)} />
            )
          })}
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, bgcolor: 'action.hover', borderRadius: 2, pl: 1.25, pr: 0.5, py: 0.5 }}>
          <Typography variant="caption" color="text.secondary" noWrap title={url} sx={{ flex: 1, minWidth: 0, fontFamily: 'ui-monospace, monospace' }}>
            {url.replace(/^https?:\/\/[^/]+/, '')}
          </Typography>
          <Tooltip title="Abrir en una pestaña nueva">
            <IconButton size="small" component="a" href={url} target="_blank" rel="noopener" aria-label="Abrir en una pestaña nueva">
              <OpenInNewIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          {tocado && (
            <Tooltip title="Volver a los textos de ejemplo">
              <IconButton size="small" onClick={restablecer} aria-label="Volver a los textos de ejemplo">
                <RestoreIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          )}
          {/* Delineado (2026-11-12, efecto Von Restorff): cada pieza tiene su «Copiar»; si todos fueran rellenos, ninguno resaltaría. */}
          <Button size="small" variant="outlined" startIcon={<ContentCopyOutlinedIcon fontSize="small" />} onClick={() => copiar(url)}
            sx={{ whiteSpace: 'nowrap' }}>
            Copiar
          </Button>
        </Box>
      </Box>
    </Paper>
  )
}

const API_CABINA = '/api/obs/cabina'

interface EstadoAlAire {
  visible: boolean
  campos: Valores
  revision: string
}

interface FuenteCabina {
  id: string
  titulo: string
  archivo: string
  campos: string[]
  /** El campo sin el cual no se publica (lo define el servidor, wayra/cabina.py). */
  principal: string
  grupo: 'rotulos' | 'tarjetas' | 'pantalla'
  estado: EstadoAlAire
  /** Las escenas de OBS donde está (las lee el servidor de la colección activa). */
  escenas?: string[]
}

const GRUPOS: { id: FuenteCabina['grupo']; titulo: string; ayuda: string }[] = [
  { id: 'rotulos', titulo: 'Rótulos', ayuda: 'Quién habla y de qué tema.' },
  { id: 'tarjetas', titulo: 'Tarjetas en vivo', ayuda: 'Frase en grande, titular, dato, pregunta, comentario, proyecto y cintillo: se publican y se ocultan al instante.' },
  { id: 'pantalla', titulo: 'Pantalla', ayuda: 'El modo radio cubre el video del diputado cuando solo llega su audio.' },
]

function ControlRotulo({ fuente, pieza, programa, onCambio }: {
  fuente: FuenteCabina; pieza: Pieza; programa?: string; onCambio?: (e: EstadoAlAire) => void
}) {
  const [estado, setEstadoLocal] = useState(fuente.estado)
  const setEstado = (e: EstadoAlAire) => { setEstadoLocal(e); onCambio?.(e) }
  useEffect(() => { setEstadoLocal(fuente.estado) }, [fuente.estado])
  const completar = (valores: Valores) =>
    Object.fromEntries(fuente.campos.map((clave) => [clave, valores[clave] ?? '']))
  const campos = pieza.campos.filter((c) => fuente.campos.includes(c.clave))
  const [borrador, setBorrador] = useState(() => completar(fuente.estado.campos))
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  const urlFija = new URL(KIT + fuente.archivo, window.location.origin)
  urlFija.searchParams.set('cabina', fuente.id)
  const previa = new URL(KIT + fuente.archivo, window.location.origin)
  // Vacía, la vista previa muestra el ejemplo de cada campo (y lo dice): nunca un recuadro en blanco.
  const deEjemplo = !borrador[fuente.principal]?.trim()
  const vista = deEjemplo ? Object.fromEntries(campos.map((c) => [c.clave, borrador[c.clave]?.trim() || c.ejemplo || ''])) : borrador
  previa.search = new URLSearchParams({ borrador: '1', principal: fuente.principal, ...vista }).toString()
  const principal = fuente.principal
  const hayCambios = campos.some(({ clave }) => borrador[clave].trim() !== (estado.campos[clave] ?? ''))

  async function enviar(visible: boolean) {
    setOcupado(true)
    setError('')
    try {
      const nuevo = await api<EstadoAlAire>(`${API_CABINA}/${fuente.id}`, {
        method: 'PUT',
        body: JSON.stringify({ visible, campos: visible ? borrador : completar(estado.campos) }),
      })
      setEstado(nuevo)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo actualizar el rótulo.')
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Paper variant="outlined" sx={{ overflow: 'hidden', borderRadius: '16px' }}>
      <Box sx={{ px: 2, py: 1.5, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
        <Typography component="h3" variant="subtitle1" fontWeight={700}>{fuente.titulo}</Typography>
        <Chip size="small" color={estado.visible ? 'success' : 'default'} label={estado.visible ? 'Publicado' : 'Oculto'} />
      </Box>
      <Box sx={{ bgcolor: 'background.default' }}>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 2, py: 0.75 }}>
          {deEjemplo ? 'Vista previa · Ejemplo (escribe arriba el tuyo)' : estado.visible && hayCambios ? 'Vista previa · Cambios sin publicar' : 'Vista previa'}
        </Typography>
        <Box sx={{ maxWidth: 460, mx: 'auto' }}>
          <Vista pieza={pieza} url={previa.href} />
        </Box>
      </Box>
      <Box sx={{ p: 2, display: 'grid', gap: 1.5 }}>
        <UsoEnObs escenas={fuente.escenas ?? []} programa={programa} publicada={estado.visible} />
        {campos.map((campo) => (
          <TextField key={campo.clave} size="small" label={campo.etiqueta} value={borrador[campo.clave]}
            placeholder={campo.ejemplo ? `Ej.: ${campo.ejemplo}` : undefined} helperText={campo.ayuda}
            inputProps={{ maxLength: 280 }} multiline={campo.clave === 'texto'}
            onChange={(e) => setBorrador({ ...borrador, [campo.clave]: e.target.value })} />
        ))}
        {error && <Alert severity="error">{error}</Alert>}
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
          <Button variant="contained" disabled={ocupado || !borrador[principal]?.trim()} onClick={() => enviar(true)}>
            Poner al aire
          </Button>
          <Button disabled={ocupado || !estado.visible} onClick={() => enviar(false)}>Ocultar</Button>
          <Button size="small" disabled={ocupado} onClick={() => setBorrador(Object.fromEntries(campos.map((c) => [c.clave, c.ejemplo ?? ''])) as Valores)}>
            Usar el ejemplo
          </Button>
          <Button size="small" disabled={ocupado || campos.every((c) => !borrador[c.clave])} onClick={() => setBorrador(completar({}))}>Vaciar</Button>
          <Button startIcon={<ContentCopyOutlinedIcon />} onClick={() => copiar(urlFija.href)}>Copiar URL fija</Button>
        </Box>
      </Box>
    </Paper>
  )
}

function Cabina({ catalogo }: { catalogo: Catalogo }) {
  const [fuentes, setFuentes] = useState<FuenteCabina[]>()
  const [error, setError] = useState('')
  const estadoObs = usarEstadoObs()
  useEffect(() => {
    const solicitud = new AbortController()
    api<FuenteCabina[]>(API_CABINA, { signal: solicitud.signal }).then(setFuentes).catch((e: unknown) => {
      if (!solicitud.signal.aborted) setError(e instanceof Error ? e.message : 'No se pudo abrir la cabina.')
    })
    return () => solicitud.abort()
  }, [])

  const radio = fuentes?.find((f) => f.id === 'modo_radio')
  const actualizar = (id: string, estado: EstadoAlAire) =>
    setFuentes((fs) => fs?.map((f) => (f.id === id ? { ...f, estado } : f)))

  /** El interruptor del mando: publica u oculta el modo radio con los textos que ya tiene. */
  async function modoRadio(encender: boolean) {
    if (!radio) return
    const campos = Object.fromEntries(radio.campos.map((c) => [c, radio.estado.campos[c] ?? '']))
    if (encender && !campos[radio.principal]?.trim()) throw new Error('Escribe el título del modo radio en su tarjeta (abajo).')
    const nuevo = await api<EstadoAlAire>(`${API_CABINA}/modo_radio`, { method: 'PUT', body: JSON.stringify({ visible: encender, campos }) })
    actualizar('modo_radio', nuevo)
  }

  return (
    <Box sx={{ flex: 1, overflow: 'auto', px: { xs: 2, sm: 3 }, py: 2 }}>
      <FranjaTitulo titulo="Cabina en vivo" nota="Todo en vivo, sin tocar OBS: el mando cambia escenas y audios, las piezas se publican y se ocultan al instante"
        contexto={fuentes ? [
          { n: fuentes.filter((f) => f.estado.visible).length, texto: 'piezas al aire', uno: 'pieza al aire' },
          { n: fuentes.length, texto: 'piezas en la cabina', uno: 'pieza en la cabina' },
        ] : undefined} />
      {error && <Alert severity="error">{error}</Alert>}
      {!error && !fuentes && <CircularProgress size={28} />}
      <Box sx={{ display: 'grid', gap: 2, mt: 2 }}>
        <MandoObs estado={estadoObs} modoRadio={!!radio?.estado.visible} onModoRadio={modoRadio} />
        <RanurasVideo estado={estadoObs} />
        <ImagenesDeMarca />
        <TextosDeEscenas estado={estadoObs} />
        <RevisionPrevia />
      </Box>
      {fuentes && GRUPOS.map((grupo) => (
        <Box key={grupo.id} sx={{ mt: 3 }}>
          <Typography component="h2" variant="h6" fontWeight={700}>{grupo.titulo}</Typography>
          <Typography variant="body2" color="text.secondary">{grupo.ayuda}</Typography>
          <Box sx={{
            display: 'grid', gap: 2, mt: 1.5,
            gridTemplateColumns: { xs: '1fr', sm: 'repeat(auto-fill, minmax(340px, 1fr))' },
          }}>
            {fuentes.filter((f) => f.grupo === grupo.id).map((fuente) => {
              const pieza = catalogo.piezas.find((p) => p.archivo === fuente.archivo)
              return pieza ? <ControlRotulo key={fuente.id} fuente={fuente} pieza={pieza} programa={estadoObs?.programa} onCambio={(e) => actualizar(fuente.id, e)} /> : (
                <Alert key={fuente.id} severity="error">Falta la plantilla para «{fuente.titulo}».</Alert>
              )
            })}
          </Box>
        </Box>
      ))}
    </Box>
  )
}

export default function Transmisiones() {
  const [catalogo, setCatalogo] = useState<Catalogo | null | undefined>(undefined)
  const [par] = useSearchParams()
  const [aviso, setAviso] = useState('')
  const cabinaActiva = par.get('cat') === 'cabina'

  useEffect(() => {
    fetch(`${KIT}catalogo.json`, { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setCatalogo)
      .catch(() => setCatalogo(null))
  }, [])

  // El aviso breve cuando el anfitrión no tiene el suyo (Wayra sola).
  useEffect(() => {
    const f = (e: Event) => setAviso(String((e as CustomEvent).detail))
    window.addEventListener(EVENTO_AVISO, f)
    return () => window.removeEventListener(EVENTO_AVISO, f)
  }, [])

  const categoria = useMemo(() => {
    if (!catalogo) return null
    const pedida = par.get('cat') ?? ''
    return catalogo.categorias.find((c) => clave(c.nombre) === pedida) ?? catalogo.categorias[0]
  }, [catalogo, par])
  const piezas = catalogo && categoria ? catalogo.piezas.filter((p) => p.categoria === categoria.nombre) : []

  return (
    <Marco modulo="obs" oscuro>
      <SiempreOscuro>
        {catalogo === undefined && (
          <Box sx={{ flex: 1, display: 'grid', placeItems: 'center', py: 8 }}>
            <CircularProgress size={28} />
          </Box>
        )}
        {catalogo === null && (
          <Box sx={{ p: { xs: 2, sm: 3 }, maxWidth: 720 }}>
            <Alert severity="error">No se pudo leer el catálogo del kit de transmisiones.</Alert>
          </Box>
        )}
        {catalogo && cabinaActiva && <Cabina catalogo={catalogo} />}
        {catalogo && categoria && !cabinaActiva && (
          <>
            <Box sx={{ px: { xs: 1.5, sm: 3 }, pt: { xs: 1.5, sm: 2 }, flexShrink: 0 }}>
              <FranjaTitulo key={categoria.nombre} titulo={categoria.nombre} nota={String(categoria.descripcion ?? '').replace(/\.$/, '') || undefined}
                contexto={[{ n: piezas.length, texto: 'piezas', uno: 'pieza', siempre: true }]}>
                <BotonAyuda titulo="Cómo usarlo en OBS" etiqueta="Cómo usarlo">
                  Escriba los textos de la pieza y pulse «Copiar». En OBS: Fuentes, «+», Navegador; pegue el enlace en URL, con
                  ancho 1920 y alto 1080, encima de la cámara. Para cambiar un rótulo en vivo, edite la URL y pulse «Actualizar»
                  en OBS. Lo que escriba aquí se recuerda en este equipo.
                </BotonAyuda>
              </FranjaTitulo>
            </Box>
            <Box sx={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
              <Box sx={{
                maxWidth: 1600, mx: 'auto', px: { xs: 1.5, sm: 3 }, py: { xs: 2, sm: 3 }, pb: 8,
                display: 'grid', gap: { xs: 2, sm: 2.5 }, gridTemplateColumns: { xs: '1fr', sm: 'repeat(auto-fill, minmax(340px, 1fr))' },
              }}>
                {piezas.map((p) => <Tarjeta key={p.archivo} pieza={p} />)}
              </Box>
            </Box>
          </>
        )}
        <Snackbar open={!!aviso} autoHideDuration={2500} onClose={() => setAviso('')} message={aviso} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }} />
      </SiempreOscuro>
    </Marco>
  )
}
