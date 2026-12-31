import re
import uuid
from urllib.parse import parse_qs, urlparse

TIPOS_BLOQUE_VALIDOS = (
    'titulo',
    'parrafo',
    'lista',
    'imagen',
    'video',
    'documento',
    'enlace_externo',
)

HOSTS_YOUTUBE_VALIDOS = frozenset({
    'youtube.com',
    'www.youtube.com',
    'm.youtube.com',
    'youtu.be',
})

HOSTS_GOOGLE_DRIVE_VALIDOS = frozenset({
    'drive.google.com',
    'docs.google.com',
})

REGEX_YOUTUBE_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
REGEX_DRIVE_FILE_PATH = re.compile(r'^/file/d/([A-Za-z0-9_-]{10,})(?:/(?:view|edit|preview))?/?$')
REGEX_DOCS_PATH = re.compile(
    r'^/(document|spreadsheets|presentation|drawings)/d/([A-Za-z0-9_-]{10,})(?:/(?:view|edit|preview|pub))?/?$'
)

# Rechaza etiquetas HTML abiertas/cerradas o prefijos peligrosos sin bloquear comparaciones como "a < b"
REGEX_HTML_TAG = re.compile(
    r'<\s*/?\s*(?:script|iframe|svg|img|a|style|div|span|object|embed|link|meta|form|input|body|html|head|p|br|hr|table|video|audio)\b'
    r'|<\s*/?\s*[a-zA-Z][a-zA-Z0-9_-]*(?:\s[^>]*)?>',
    re.IGNORECASE,
)

# Rechaza enlaces [texto](url) e imágenes ![alt](url) en sintaxis Markdown
REGEX_MARKDOWN_LINK_O_IMG = re.compile(r'!?\[[^\]]*\]\([^)]*\)')


class CursoSchemaError(Exception):
    def __init__(self, mensaje, codigo='contenido_bloques_invalido'):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


def _es_entero_positivo(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= 1


def _normalizar_uuid_estable(raw_id, ids_vistos, contexto):
    if raw_id is None or (isinstance(raw_id, str) and not raw_id.strip()):
        nuevo_id = str(uuid.uuid4())
        while nuevo_id in ids_vistos:
            nuevo_id = str(uuid.uuid4())
        ids_vistos.add(nuevo_id)
        return nuevo_id

    if not isinstance(raw_id, str):
        raise CursoSchemaError(
            f"El campo 'id' en {contexto} debe ser una cadena UUID válida.",
            codigo='uuid_invalido',
        )

    try:
        normalizado = str(uuid.UUID(raw_id.strip())).lower()
    except (ValueError, AttributeError):
        raise CursoSchemaError(
            f"El identificador '{raw_id}' en {contexto} no es un UUID válido.",
            codigo='uuid_invalido',
        )

    if normalizado in ids_vistos:
        raise CursoSchemaError(
            f"El identificador UUID '{normalizado}' está duplicado dentro del curso ({contexto}).",
            codigo='uuid_duplicado',
        )
    ids_vistos.add(normalizado)
    return normalizado


def _normalizar_orden(raw_orden, default_orden, contexto):
    if raw_orden is None:
        return default_orden
    if not _es_entero_positivo(raw_orden):
        raise CursoSchemaError(
            f"El campo 'orden' en {contexto} debe ser un número entero positivo (>= 1).",
            codigo='orden_invalido',
        )
    return raw_orden


def _validar_sin_html(texto, contexto):
    if REGEX_HTML_TAG.search(texto):
        raise CursoSchemaError(
            f"No se permiten etiquetas HTML en {contexto}.",
            codigo='html_no_permitido',
        )


def _validar_texto_plano(valor, contexto, obligatorio=True, max_len=300):
    if valor is None:
        valor = ''
    if not isinstance(valor, str):
        raise CursoSchemaError(
            f"El texto en {contexto} debe ser una cadena.",
            codigo='texto_invalido',
        )
    limpio = valor.strip()
    if obligatorio and not limpio:
        raise CursoSchemaError(
            f"El texto en {contexto} no puede estar vacío.",
            codigo='texto_vacio',
        )
    if len(limpio) > max_len:
        raise CursoSchemaError(
            f"El texto en {contexto} excede el límite de {max_len} caracteres.",
            codigo='texto_demasiado_largo',
        )
    if limpio:
        _validar_sin_html(limpio, contexto)
    return limpio


def _validar_markdown_basico_en_linea(valor, contexto):
    """
    DEC-046: Permite solo texto con **negritas**, *cursivas* y `código`.
    Rechaza cualquier etiqueta HTML y enlaces/imágenes Markdown incrustados.
    """
    if not isinstance(valor, str):
        raise CursoSchemaError(
            f"El contenido de texto en {contexto} debe ser una cadena.",
            codigo='texto_invalido',
        )
    limpio = valor.strip()
    if not limpio:
        raise CursoSchemaError(
            f"El texto en {contexto} no puede estar vacío.",
            codigo='texto_vacio',
        )
    _validar_sin_html(limpio, contexto)
    if REGEX_MARKDOWN_LINK_O_IMG.search(limpio):
        raise CursoSchemaError(
            f"No se permiten enlaces ni imágenes en sintaxis Markdown dentro de {contexto}; "
            "usa los bloques dedicados 'enlace_externo' o 'imagen'.",
            codigo='markdown_enlace_no_permitido',
        )
    return limpio


def _validar_url_http_https(valor, contexto, codigo_error='url_invalida'):
    if not isinstance(valor, str) or not valor.strip():
        raise CursoSchemaError(
            f"La URL en {contexto} es obligatoria.",
            codigo=codigo_error,
        )
    limpio = valor.strip()
    if len(limpio) > 1000:
        raise CursoSchemaError(
            f"La URL en {contexto} excede los 1000 caracteres permitidos.",
            codigo=codigo_error,
        )
    parsed = urlparse(limpio)
    if parsed.scheme.lower() not in ('http', 'https') or not parsed.netloc:
        raise CursoSchemaError(
            f"La URL en {contexto} debe usar un esquema válido 'http://' o 'https://'.",
            codigo=codigo_error,
        )
    return limpio, parsed


def _normalizar_url_youtube(raw_url, contexto):
    limpia, parsed = _validar_url_http_https(raw_url, contexto, codigo_error='video_solo_youtube')
    host = (parsed.hostname or '').lower()
    if host not in HOSTS_YOUTUBE_VALIDOS:
        raise CursoSchemaError(
            "Los bloques de tipo 'video' solo aceptan enlaces oficiales de YouTube.",
            codigo='video_solo_youtube',
        )

    video_id = None
    path_limpio = (parsed.path or '').strip('/')
    segmentos = [s for s in path_limpio.split('/') if s]

    if host == 'youtu.be':
        if segmentos:
            video_id = segmentos[0]
    else:
        if path_limpio == 'watch':
            qs = parse_qs(parsed.query)
            video_id = (qs.get('v') or [None])[0]
        elif len(segmentos) >= 2 and segmentos[0] in ('embed', 'shorts', 'live'):
            video_id = segmentos[1]

    if not video_id or not REGEX_YOUTUBE_ID.match(video_id):
        raise CursoSchemaError(
            "No se pudo extraer un identificador de video válido de YouTube (11 caracteres).",
            codigo='video_solo_youtube',
        )

    return {
        "url": limpia,
        "video_id": video_id,
        "embed_url": f"https://www.youtube.com/embed/{video_id}",
    }


def _normalizar_url_google_drive_preview(raw_url, contexto, exigir_drive=True):
    codigo_err = 'documento_solo_google_drive' if exigir_drive else 'url_invalida'
    limpia, parsed = _validar_url_http_https(raw_url, contexto, codigo_error=codigo_err)
    host = (parsed.hostname or '').lower()

    if host not in HOSTS_GOOGLE_DRIVE_VALIDOS:
        if exigir_drive:
            raise CursoSchemaError(
                "Los bloques de tipo 'documento' solo aceptan enlaces de Google Drive o Google Docs.",
                codigo='documento_solo_google_drive',
            )
        return limpia

    if host == 'drive.google.com':
        m_file = REGEX_DRIVE_FILE_PATH.match(parsed.path or '')
        if m_file:
            file_id = m_file.group(1)
            return f"https://drive.google.com/file/d/{file_id}/preview"

        if (parsed.path or '').rstrip('/') in ('/open', '/uc'):
            qs = parse_qs(parsed.query)
            file_id = (qs.get('id') or [None])[0]
            if file_id and re.match(r'^[A-Za-z0-9_-]{10,}$', file_id):
                return f"https://drive.google.com/file/d/{file_id}/preview"

        if exigir_drive:
            raise CursoSchemaError(
                "El enlace de Google Drive en 'documento' debe apuntar a un archivo válido (/file/d/<id>/...).",
                codigo='documento_solo_google_drive',
            )
        return limpia

    # host == 'docs.google.com'
    m_doc = REGEX_DOCS_PATH.match(parsed.path or '')
    if m_doc:
        tipo_doc, doc_id = m_doc.group(1), m_doc.group(2)
        return f"https://docs.google.com/{tipo_doc}/d/{doc_id}/preview"

    if exigir_drive:
        raise CursoSchemaError(
            "El enlace de Google Docs en 'documento' debe apuntar a un documento válido.",
            codigo='documento_solo_google_drive',
        )
    return limpia


def _validar_y_normalizar_bloque(bloque_raw, idx, ids_vistos, contexto_padre):
    contexto = f"{contexto_padre} > bloque #{idx}"
    if not isinstance(bloque_raw, dict):
        raise CursoSchemaError(f"Cada bloque en {contexto_padre} debe ser un objeto JSON.")

    bloque_id = _normalizar_uuid_estable(bloque_raw.get('id'), ids_vistos, contexto)
    orden = _normalizar_orden(bloque_raw.get('orden'), idx, contexto)

    tipo = bloque_raw.get('tipo')
    if not isinstance(tipo, str) or tipo.strip().lower() not in TIPOS_BLOQUE_VALIDOS:
        raise CursoSchemaError(
            f"Tipo de bloque inválido en {contexto}. Tipos permitidos: {', '.join(TIPOS_BLOQUE_VALIDOS)}.",
            codigo='tipo_bloque_invalido',
        )
    tipo = tipo.strip().lower()

    default_obligatorio = tipo != 'titulo'
    raw_obligatorio = bloque_raw.get('obligatorio', default_obligatorio)
    if not isinstance(raw_obligatorio, bool):
        raise CursoSchemaError(
            f"El campo 'obligatorio' en {contexto} debe ser booleano.",
            codigo='obligatorio_invalido',
        )

    contenido = bloque_raw.get('contenido')
    if not isinstance(contenido, dict):
        raise CursoSchemaError(
            f"El campo 'contenido' en {contexto} debe ser un objeto JSON.",
            codigo='contenido_bloque_invalido',
        )

    if tipo == 'titulo':
        texto = _validar_texto_plano(contenido.get('texto'), f"{contexto}.contenido.texto", obligatorio=True, max_len=240)
        nivel = contenido.get('nivel', 2)
        if not isinstance(nivel, int) or isinstance(nivel, bool) or nivel not in (2, 3):
            raise CursoSchemaError(
                f"El campo 'nivel' en {contexto} debe ser 2 o 3.",
                codigo='nivel_titulo_invalido',
            )
        contenido_norm = {"texto": texto, "nivel": nivel}

    elif tipo == 'parrafo':
        texto = _validar_markdown_basico_en_linea(contenido.get('texto'), f"{contexto}.contenido.texto")
        contenido_norm = {"texto": texto}

    elif tipo == 'lista':
        estilo = contenido.get('estilo', 'vinetas')
        if not isinstance(estilo, str) or estilo.strip().lower() not in ('vinetas', 'numerada'):
            raise CursoSchemaError(
                f"El estilo de lista en {contexto} debe ser 'vinetas' o 'numerada'.",
                codigo='estilo_lista_invalido',
            )
        estilo = estilo.strip().lower()
        items_raw = contenido.get('items')
        if not isinstance(items_raw, list) or len(items_raw) == 0:
            raise CursoSchemaError(
                f"El bloque 'lista' en {contexto} debe incluir al menos 1 elemento en 'items'.",
                codigo='lista_vacia',
            )
        items_norm = [
            _validar_markdown_basico_en_linea(item, f"{contexto}.contenido.items[{i}]")
            for i, item in enumerate(items_raw, start=1)
        ]
        contenido_norm = {"estilo": estilo, "items": items_norm}

    elif tipo == 'imagen':
        url_img = _normalizar_url_google_drive_preview(
            contenido.get('url'), f"{contexto}.contenido.url", exigir_drive=False
        )
        pie = _validar_texto_plano(contenido.get('pie', ''), f"{contexto}.contenido.pie", obligatorio=False, max_len=300)
        contenido_norm = {"url": url_img, "pie": pie}

    elif tipo == 'video':
        contenido_norm = _normalizar_url_youtube(contenido.get('url'), f"{contexto}.contenido.url")

    elif tipo == 'documento':
        url_doc = _normalizar_url_google_drive_preview(
            contenido.get('url'), f"{contexto}.contenido.url", exigir_drive=True
        )
        titulo_doc = _validar_texto_plano(
            contenido.get('titulo', ''), f"{contexto}.contenido.titulo", obligatorio=False, max_len=240
        )
        contenido_norm = {"url": url_doc, "titulo": titulo_doc}

    else:  # enlace_externo
        url_ext, _ = _validar_url_http_https(contenido.get('url'), f"{contexto}.contenido.url")
        etiqueta = _validar_texto_plano(
            contenido.get('etiqueta'), f"{contexto}.contenido.etiqueta", obligatorio=True, max_len=200
        )
        contenido_norm = {"url": url_ext, "etiqueta": etiqueta}

    return {
        "id": bloque_id,
        "tipo": tipo,
        "orden": orden,
        "obligatorio": raw_obligatorio,
        "contenido": contenido_norm,
    }


def validar_y_normalizar_contenido_bloques(contenido_raw, exigir_publicable=False):
    """
    DEC-041 / DEC-046:
    Valida y normaliza la estructura jerárquica:
      módulos -> temas -> subtemas (opcional) -> bloques.
    Si exigir_publicable=True, exige >= 1 módulo, >= 1 tema y >= 1 bloque obligatorio.
    """
    if contenido_raw is None:
        contenido_raw = []

    if not isinstance(contenido_raw, list):
        raise CursoSchemaError(
            "El campo 'contenido_bloques' debe ser una lista de módulos.",
            codigo='contenido_bloques_invalido',
        )

    ids_vistos = set()
    modulos_norm = []
    total_temas = 0
    total_bloques_obligatorios = 0

    for idx_m, mod_raw in enumerate(contenido_raw, start=1):
        ctx_mod = f"módulo #{idx_m}"
        if not isinstance(mod_raw, dict):
            raise CursoSchemaError(f"El {ctx_mod} debe ser un objeto JSON.")

        mod_id = _normalizar_uuid_estable(mod_raw.get('id'), ids_vistos, ctx_mod)
        mod_titulo = _validar_texto_plano(mod_raw.get('titulo'), f"{ctx_mod}.titulo", obligatorio=True, max_len=200)
        mod_orden = _normalizar_orden(mod_raw.get('orden'), idx_m, ctx_mod)

        temas_raw = mod_raw.get('temas', [])
        if not isinstance(temas_raw, list):
            raise CursoSchemaError(f"El campo 'temas' en {ctx_mod} debe ser una lista.")

        temas_norm = []
        for idx_t, tema_raw in enumerate(temas_raw, start=1):
            ctx_tema = f"{ctx_mod} > tema #{idx_t}"
            if not isinstance(tema_raw, dict):
                raise CursoSchemaError(f"El {ctx_tema} debe ser un objeto JSON.")

            tema_id = _normalizar_uuid_estable(tema_raw.get('id'), ids_vistos, ctx_tema)
            tema_titulo = _validar_texto_plano(tema_raw.get('titulo'), f"{ctx_tema}.titulo", obligatorio=True, max_len=200)
            tema_orden = _normalizar_orden(tema_raw.get('orden'), idx_t, ctx_tema)
            total_temas += 1

            bloques_tema_raw = tema_raw.get('bloques', [])
            if not isinstance(bloques_tema_raw, list):
                raise CursoSchemaError(f"El campo 'bloques' en {ctx_tema} debe ser una lista.")

            bloques_tema_norm = []
            for idx_b, b_raw in enumerate(bloques_tema_raw, start=1):
                b_norm = _validar_y_normalizar_bloque(b_raw, idx_b, ids_vistos, ctx_tema)
                if b_norm['obligatorio']:
                    total_bloques_obligatorios += 1
                bloques_tema_norm.append(b_norm)

            subtemas_raw = tema_raw.get('subtemas', [])
            if subtemas_raw is None:
                subtemas_raw = []
            if not isinstance(subtemas_raw, list):
                raise CursoSchemaError(f"El campo 'subtemas' en {ctx_tema} debe ser una lista.")

            subtemas_norm = []
            for idx_s, sub_raw in enumerate(subtemas_raw, start=1):
                ctx_sub = f"{ctx_tema} > subtema #{idx_s}"
                if not isinstance(sub_raw, dict):
                    raise CursoSchemaError(f"El {ctx_sub} debe ser un objeto JSON.")

                sub_id = _normalizar_uuid_estable(sub_raw.get('id'), ids_vistos, ctx_sub)
                sub_titulo = _validar_texto_plano(sub_raw.get('titulo'), f"{ctx_sub}.titulo", obligatorio=True, max_len=200)
                sub_orden = _normalizar_orden(sub_raw.get('orden'), idx_s, ctx_sub)

                bloques_sub_raw = sub_raw.get('bloques', [])
                if not isinstance(bloques_sub_raw, list):
                    raise CursoSchemaError(f"El campo 'bloques' en {ctx_sub} debe ser una lista.")

                bloques_sub_norm = []
                for idx_bs, bs_raw in enumerate(bloques_sub_raw, start=1):
                    bs_norm = _validar_y_normalizar_bloque(bs_raw, idx_bs, ids_vistos, ctx_sub)
                    if bs_norm['obligatorio']:
                        total_bloques_obligatorios += 1
                    bloques_sub_norm.append(bs_norm)

                subtemas_norm.append({
                    "id": sub_id,
                    "titulo": sub_titulo,
                    "orden": sub_orden,
                    "bloques": bloques_sub_norm,
                })

            temas_norm.append({
                "id": tema_id,
                "titulo": tema_titulo,
                "orden": tema_orden,
                "bloques": bloques_tema_norm,
                "subtemas": subtemas_norm,
            })

        modulos_norm.append({
            "id": mod_id,
            "titulo": mod_titulo,
            "orden": mod_orden,
            "temas": temas_norm,
        })

    if exigir_publicable:
        if len(modulos_norm) < 1 or total_temas < 1 or total_bloques_obligatorios < 1:
            raise CursoSchemaError(
                "Para publicar un curso debe contener al menos 1 módulo, 1 tema y 1 bloque obligatorio.",
                codigo='curso_sin_contenido_publicable',
            )

    return modulos_norm


def extraer_mapa_bloques_curso(contenido_bloques):
    """
    Helper reutilizable (BE-10B): devuelve un diccionario plano indexado por bloque_id:
    {bloque_id: {"modulo_id", "tema_id", "subtema_id", "tipo", "obligatorio"}}.
    """
    mapa = {}
    if not isinstance(contenido_bloques, list):
        return mapa

    for mod in contenido_bloques:
        if not isinstance(mod, dict):
            continue
        mod_id = mod.get('id')
        for tema in mod.get('temas') or []:
            if not isinstance(tema, dict):
                continue
            tema_id = tema.get('id')
            for blq in tema.get('bloques') or []:
                if isinstance(blq, dict) and blq.get('id'):
                    mapa[blq['id']] = {
                        "modulo_id": mod_id,
                        "tema_id": tema_id,
                        "subtema_id": None,
                        "tipo": blq.get('tipo'),
                        "obligatorio": bool(blq.get('obligatorio', False)),
                    }
            for sub in tema.get('subtemas') or []:
                if not isinstance(sub, dict):
                    continue
                sub_id = sub.get('id')
                for blq in sub.get('bloques') or []:
                    if isinstance(blq, dict) and blq.get('id'):
                        mapa[blq['id']] = {
                            "modulo_id": mod_id,
                            "tema_id": tema_id,
                            "subtema_id": sub_id,
                            "tipo": blq.get('tipo'),
                            "obligatorio": bool(blq.get('obligatorio', False)),
                        }
    return mapa