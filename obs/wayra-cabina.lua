--[[
wayra-cabina.lua — el mando de OBS desde la cabina de Wayra (2026-12-05, tras el EP10 de la radio).

Durante una transmisión nadie debería tener que hacer clic en OBS ni reiniciarlo. La cabina de Wayra (Qillqa →
Transmisiones → Cabina) deja ÓRDENES en <carpeta>/obs/ordenes.json; este script las lee cada 0,3 s y las cumple, y
cada segundo escribe lo que ve en <carpeta>/obs/estado.json (escenas, audios, si transmite). Sin puertos ni
contraseñas: dos archivos en la carpeta de estado del usuario (por omisión ~/.local/state/wayra).

Órdenes que entiende (las valida Wayra, wayra/control.py; aquí se vuelven a mirar):
  escena {escena, vista}   pone la escena al aire («programa») o en la vista previa del modo estudio («previa»)
  silenciar {fuente, valor} silencia (true) o activa (false) una fuente de audio
  recargar {fuente}        recarga una fuente de navegador (p. ej. el diputado en VDO.Ninja sin imagen)
  reiniciar_video {fuente} vuelve a empezar una fuente de video
  url {fuente, url}        cambia la dirección de una fuente de navegador (el código de VDO.Ninja del diputado)
  entrada {fuente, url}    cambia la entrada en línea de una fuente multimedia (la señal de la radio)
  captura {fuente?}        guarda una imagen de lo que está al aire, o de una escena o fuente (en la carpeta de grabaciones)

Además, la escena ESPEJO (por omisión «TikTok · Programa», del lienzo vertical) sigue sola al programa: de las
escenas que lleva anidadas, muestra solo la que está al aire.

Instalación: Herramientas → Scripts → «+» → este archivo (dotfiles lo deja registrado en la colección de escenas).
]]
local obs = obslua

local carpeta = ""
local fuente_vdo = "Diputado · VDO.Ninja"   -- el diputado: la cabina muestra su código y su enlace
local fuente_apoyo = "Apoyo · VDO.Ninja"    -- el apoyo desde su celular: también
local fuente_radio = "Audio · Señal de la radio"  -- la señal en línea de la radio: la revisión previa la prueba
local escena_espejo = "TikTok · Programa"    -- la vertical: muestra la escena que esté al aire
local lienzo_vertical = "Aitum Vertical"     -- desde OBS 31, las escenas de otro lienzo se buscan en él
local ultimo_id = -1          -- -1: aún no se leyó la cola (al arrancar no se repiten órdenes viejas)
local resultado = ""
local VIGENCIA = 30           -- una orden con más de 30 s ya no se cumple (OBS estaba cerrado cuando se dio)

local function carpeta_por_omision()
    return (os.getenv("HOME") or "") .. "/.local/state/wayra"
end

local function leer(ruta)
    local f = io.open(ruta, "r")
    if not f then return nil end
    local texto = f:read("*a")
    f:close()
    return texto
end

local function escribir(ruta, texto)
    local temporal = ruta .. ".tmp"
    local f = io.open(temporal, "w")
    if not f then return false end
    f:write(texto)
    f:close()
    return os.rename(temporal, ruta)
end

-- Una fuente o escena por su nombre: primero en el lienzo principal y, si no, en el lienzo vertical.
local function buscar(nombre)
    local fuente = obs.obs_get_source_by_name(nombre)
    if fuente ~= nil or not obs.obs_get_canvas_by_name then return fuente end
    local lienzo = obs.obs_get_canvas_by_name(lienzo_vertical)
    if lienzo == nil then return nil end
    fuente = obs.obs_canvas_get_source_by_name(lienzo, nombre)
    obs.obs_canvas_release(lienzo)
    return fuente
end

local function con_fuente(nombre, hacer)
    local fuente = buscar(nombre)
    if fuente == nil then
        resultado = "No existe la fuente «" .. nombre .. "»"
        return false
    end
    local ok = hacer(fuente)
    obs.obs_source_release(fuente)
    return ok ~= false
end

local function cambiar_ajuste(fuente, clave, valor, extra)
    local ajustes = obs.obs_source_get_settings(fuente)
    obs.obs_data_set_string(ajustes, clave, valor)
    if extra then extra(ajustes) end
    obs.obs_source_update(fuente, ajustes)
    obs.obs_data_release(ajustes)
end

local function nombre_actual_programa()
    local fuente = obs.obs_frontend_get_current_scene()
    if fuente == nil then return "" end
    local nombre = obs.obs_source_get_name(fuente)
    obs.obs_source_release(fuente)
    return nombre
end

local acciones = {}

function acciones.escena(o)
    local nombre = obs.obs_data_get_string(o, "escena")
    local vista = obs.obs_data_get_string(o, "vista")
    return con_fuente(nombre, function(fuente)
        if vista == "previa" and obs.obs_frontend_preview_program_mode_active() then
            obs.obs_frontend_set_current_preview_scene(fuente)
        else
            obs.obs_frontend_set_current_scene(fuente)  -- en modo estudio, transiciona el programa
        end
        resultado = "Escena: " .. nombre
    end)
end

function acciones.silenciar(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    local valor = obs.obs_data_get_bool(o, "valor")
    return con_fuente(nombre, function(fuente)
        obs.obs_source_set_muted(fuente, valor)
        resultado = (valor and "Silenciado: " or "Activado: ") .. nombre
    end)
end

function acciones.recargar(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    return con_fuente(nombre, function(fuente)
        -- Recargar = volver a cargar la misma dirección con una marca nueva (el navegador no la tiene en caché).
        local ajustes = obs.obs_source_get_settings(fuente)
        local url = obs.obs_data_get_string(ajustes, "url")
        obs.obs_data_release(ajustes)
        if url == "" then resultado = "«" .. nombre .. "» no es una fuente de navegador"; return false end
        url = url:gsub("[?&]wayra=%d+", "")
        url = url .. (url:find("?", 1, true) and "&" or "?") .. "wayra=" .. os.time()
        cambiar_ajuste(fuente, "url", url)
        resultado = "Recargada: " .. nombre
    end)
end

function acciones.reiniciar_video(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    return con_fuente(nombre, function(fuente)
        obs.obs_source_media_restart(fuente)
        resultado = "Desde el inicio: " .. nombre
    end)
end

function acciones.url(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    local url = obs.obs_data_get_string(o, "url")
    if not (url:match("^https://") or url:match("^http://127%.0%.0%.1[:/]") or url:match("^http://localhost[:/]")) then
        resultado = "Dirección rechazada"
        return false
    end
    return con_fuente(nombre, function(fuente)
        cambiar_ajuste(fuente, "url", url)
        resultado = "Nueva dirección: " .. nombre
    end)
end

function acciones.entrada(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    local url = obs.obs_data_get_string(o, "url")
    if url ~= "" and not url:match("^https?://") then resultado = "Dirección rechazada"; return false end
    return con_fuente(nombre, function(fuente)
        cambiar_ajuste(fuente, "input", url, function(ajustes)
            obs.obs_data_set_bool(ajustes, "is_local_file", false)
        end)
        resultado = "Nueva señal: " .. nombre
    end)
end

function acciones.captura(o)
    local nombre = obs.obs_data_get_string(o, "fuente")
    if nombre == "" then
        obs.obs_frontend_take_screenshot()
        resultado = "Captura de lo que está al aire"
        return
    end
    return con_fuente(nombre, function(fuente)
        obs.obs_frontend_take_source_screenshot(fuente)
        resultado = "Captura de " .. nombre
    end)
end

-- La escena espejo (la vertical de TikTok) lleva anidadas las escenas del programa: se ve solo la que está al aire.
local function seguir_programa()
    local espejo = buscar(escena_espejo)
    if espejo == nil then return end
    local programa = nombre_actual_programa()
    local escena = obs.obs_scene_from_source(espejo)
    local items = escena and obs.obs_scene_enum_items(escena) or nil
    if items then
        for _, item in ipairs(items) do
            local fuente = obs.obs_sceneitem_get_source(item)
            if obs.obs_source_get_unversioned_id(fuente) == "scene" then
                local ver = obs.obs_source_get_name(fuente) == programa
                if obs.obs_sceneitem_visible(item) ~= ver then obs.obs_sceneitem_set_visible(item, ver) end
            end
        end
        obs.sceneitem_list_release(items)
    end
    obs.obs_source_release(espejo)
end

local function cumplir_ordenes()
    if carpeta == "" then return end
    local texto = leer(carpeta .. "/obs/ordenes.json")
    if not texto or texto == "" then
        if ultimo_id < 0 then ultimo_id = 0 end
        return
    end
    local datos = obs.obs_data_create_from_json(texto)
    if datos == nil then return end
    local lista = obs.obs_data_get_array(datos, "ordenes")
    local n = obs.obs_data_array_count(lista)
    local maximo = ultimo_id
    for i = 0, n - 1 do
        local o = obs.obs_data_array_item(lista, i)
        local id = obs.obs_data_get_int(o, "id")
        if ultimo_id >= 0 and id > ultimo_id then
            local creada = obs.obs_data_get_double(o, "creada")
            local accion = obs.obs_data_get_string(o, "accion")
            if os.time() - creada <= VIGENCIA and acciones[accion] then
                local ok, err = pcall(acciones[accion], o)
                if not ok then resultado = "Error: " .. tostring(err) end
                obs.script_log(obs.LOG_INFO, "[cabina] " .. accion .. " #" .. id .. ": " .. resultado)
            end
        end
        if id > maximo then maximo = id end
        obs.obs_data_release(o)
    end
    ultimo_id = math.max(maximo, 0)
    obs.obs_data_array_release(lista)
    obs.obs_data_release(datos)
end

local function nombre_de(fuente)
    if fuente == nil then return "" end
    local nombre = obs.obs_source_get_name(fuente)
    obs.obs_source_release(fuente)
    return nombre
end

local function contar_estado()
    seguir_programa()
    if carpeta == "" then return end
    local datos = obs.obs_data_create()
    obs.obs_data_set_int(datos, "actualizado", os.time())
    obs.obs_data_set_string(datos, "programa", nombre_de(obs.obs_frontend_get_current_scene()))
    local estudio = obs.obs_frontend_preview_program_mode_active()
    obs.obs_data_set_bool(datos, "estudio", estudio)
    if estudio then
        obs.obs_data_set_string(datos, "previa", nombre_de(obs.obs_frontend_get_current_preview_scene()))
    end
    obs.obs_data_set_bool(datos, "transmitiendo", obs.obs_frontend_streaming_active())
    obs.obs_data_set_bool(datos, "grabando", obs.obs_frontend_recording_active())
    obs.obs_data_set_int(datos, "ultima_orden", math.max(ultimo_id, 0))
    obs.obs_data_set_string(datos, "resultado", resultado)
    for clave, nombre in pairs({vdo_url = fuente_vdo, apoyo_url = fuente_apoyo, radio_url = fuente_radio}) do
        local fuente = obs.obs_get_source_by_name(nombre)
        if fuente ~= nil then
            local ajustes = obs.obs_source_get_settings(fuente)
            local valor = obs.obs_data_get_string(ajustes, "url")
            if valor == "" then valor = obs.obs_data_get_string(ajustes, "input") end  -- fuente multimedia
            obs.obs_data_set_string(datos, clave, valor)
            obs.obs_data_release(ajustes)
            obs.obs_source_release(fuente)
        end
    end

    local escenas = obs.obs_data_array_create()
    for _, nombre in ipairs(obs.obs_frontend_get_scene_names() or {}) do
        local e = obs.obs_data_create()
        obs.obs_data_set_string(e, "nombre", nombre)
        obs.obs_data_array_push_back(escenas, e)
        obs.obs_data_release(e)
    end
    obs.obs_data_set_array(datos, "escenas", escenas)
    obs.obs_data_array_release(escenas)

    local audios = obs.obs_data_array_create()
    local fuentes = obs.obs_enum_sources()
    if fuentes then
        for _, fuente in ipairs(fuentes) do
            local banderas = obs.obs_source_get_output_flags(fuente)
            -- Solo lo que suena: con audio y asignado a alguna pista del mezclador (las páginas de rótulos no).
            if bit.band(banderas, obs.OBS_SOURCE_AUDIO) ~= 0 and obs.obs_source_get_audio_mixers(fuente) ~= 0 then
                local a = obs.obs_data_create()
                obs.obs_data_set_string(a, "nombre", obs.obs_source_get_name(fuente))
                obs.obs_data_set_bool(a, "silenciado", obs.obs_source_muted(fuente))
                obs.obs_data_set_bool(a, "activo", obs.obs_source_active(fuente))
                obs.obs_data_set_double(a, "volumen", obs.obs_source_get_volume(fuente))
                obs.obs_data_array_push_back(audios, a)
                obs.obs_data_release(a)
            end
        end
        obs.source_list_release(fuentes)
    end
    obs.obs_data_set_array(datos, "audios", audios)
    obs.obs_data_array_release(audios)

    escribir(carpeta .. "/obs/estado.json", obs.obs_data_get_json(datos))
    obs.obs_data_release(datos)
end

local function preparar_carpeta()
    if carpeta == "" then return end
    os.execute("mkdir -p '" .. (carpeta .. "/obs"):gsub("'", "'\\''") .. "'")
end

function script_description()
    return "Mando de OBS desde la cabina de Wayra: cumple sus órdenes (escena, silencio, recarga, diputado, señal) "
        .. "y le cuenta el estado de OBS. Sin puertos ni contraseñas: lee y escribe en la carpeta de estado de Wayra."
end

function script_properties()
    local p = obs.obs_properties_create()
    obs.obs_properties_add_text(p, "carpeta", "Carpeta de estado de Wayra", obs.OBS_TEXT_DEFAULT)
    obs.obs_properties_add_text(p, "fuente_vdo", "Fuente del diputado (VDO.Ninja)", obs.OBS_TEXT_DEFAULT)
    obs.obs_properties_add_text(p, "fuente_apoyo", "Fuente del apoyo (VDO.Ninja)", obs.OBS_TEXT_DEFAULT)
    obs.obs_properties_add_text(p, "escena_espejo", "Escena que sigue al programa (vertical)", obs.OBS_TEXT_DEFAULT)
    return p
end

function script_defaults(ajustes)
    obs.obs_data_set_default_string(ajustes, "carpeta", carpeta_por_omision())
    obs.obs_data_set_default_string(ajustes, "fuente_vdo", "Diputado · VDO.Ninja")
    obs.obs_data_set_default_string(ajustes, "fuente_apoyo", "Apoyo · VDO.Ninja")
    obs.obs_data_set_default_string(ajustes, "escena_espejo", "TikTok · Programa")
end

function script_update(ajustes)
    carpeta = obs.obs_data_get_string(ajustes, "carpeta")
    if carpeta == "" then carpeta = carpeta_por_omision() end
    fuente_vdo = obs.obs_data_get_string(ajustes, "fuente_vdo")
    fuente_apoyo = obs.obs_data_get_string(ajustes, "fuente_apoyo")
    escena_espejo = obs.obs_data_get_string(ajustes, "escena_espejo")
    preparar_carpeta()
end

local function al_evento(evento)
    if evento == obs.OBS_FRONTEND_EVENT_SCENE_CHANGED then seguir_programa() end
end

function script_load(ajustes)
    script_update(ajustes)
    obs.obs_frontend_add_event_callback(al_evento)
    obs.timer_add(cumplir_ordenes, 300)
    obs.timer_add(contar_estado, 1000)
end

function script_unload()
    obs.timer_remove(cumplir_ordenes)
    obs.timer_remove(contar_estado)
end
