# Spec: memories — Diseño

Estado: M1 **aprobada** el 2026-12-28 (D108, RN-92; P1 a P8 de
requirements.md). No cambia el modelo
físico (v1.11) ni la migración `0001`.

## 1. Decisiones

- Se apoya en D19, D33, D34 y D37 (recuerdo inmutable, contenido del álbum,
  collage o libro, una sola tabla de elementos), en D60 (404 en lo ajeno),
  en D74 (tareas después de responder, con `BackgroundTasks`) y en D97 y D98
  (archivos en S3 servidos por la API, con limpieza periódica).
- Lo nuevo (P1 a P8) está en **D108** (01) y el texto que sigue en otra
  página es **RN-92** (05).

## 2. Contrato de la API (M1)

Todas las rutas piden sesión (`CurrentUser`) y van bajo el álbum, como las
fotos y los textos. Compartir fuera del álbum (M2) tendrá sus propias rutas.

| Método y ruta | Qué hace | Respuesta |
|---|---|---|
| `POST /api/v1/albums/{album_id}/memories` | Genera un recuerdo (HU-01) | 202 `MemoryResponse`, con `status: "generating"` |
| `GET /api/v1/albums/{album_id}/memories?cursor=` | Lista, del más reciente al más antiguo, de a 30 (HU-04) | 200 `MemoryPageResponse` |
| `GET /api/v1/albums/{album_id}/memories/{memory_id}` | Un recuerdo; la app lo pide hasta que deje de generarse (HU-03) | 200 `MemoryResponse` |
| `GET /api/v1/albums/{album_id}/memories/{memory_id}/pages/{position}/file` | La imagen de una página, en JPEG (HU-05) | 200 `image/jpeg`, `Cache-Control: private, max-age=3600` |
| `GET …/pages/{position}/thumbnail` | La misma página a 480 px, para la lista | 200 `image/jpeg` |
| `DELETE /api/v1/albums/{album_id}/memories/{memory_id}` | Lo borra con sus páginas (HU-06) | 204 |

Cuerpo del `POST`:

```json
{
  "title": "Amanecer en Machu Picchu",
  "items": [
    {"photo_id": "…", "with_description": true},
    {"description_id": "…"},
    {"photo_id": "…", "with_description": false}
  ]
}
```

- Cada elemento trae **o** `photo_id` (con `with_description`, false por
  defecto) **o** `description_id`, nunca los dos. Su posición es el orden de
  la lista (1, 2, 3…).
- `with_description: true` guarda la fila como `photo_with_description` con
  el `description_id` que la foto tiene en ese momento (RN-56). Si la foto no
  tiene texto, 422.
- `description_id` debe ser un texto **suelto** del álbum (`photo_id` nulo).

`MemoryResponse`:

```json
{
  "id": "…",
  "title": "Amanecer en Machu Picchu",
  "output_type": "book",
  "status": "ready",
  "generated_at": "2026-12-28T15:04:05Z",
  "created_by": {"first_name": "Ana", "paternal_surname": "Ríos", "username": "ana.rios"},
  "page_count": 4,
  "photo_count": 3,
  "text_count": 3,
  "can_delete": true
}
```

- `created_by` es `null` si la cuenta ya no existe (RN-15), como
  `written_by` en los textos.
- `status`: `generating`, `ready` o `failed`. Un `generating` con más de 10
  minutos sale como `failed` (P1). Lo decide la API al leerlo, sin escribir.
- `page_count` es 0 mientras se genera o si falló.
- `photo_count` y `text_count` describen lo elegido, para la tarjeta de la
  lista ("3 fotos · 3 textos").
- `AlbumResponse` suma `memory_count` (P6): cuenta los recuerdos que no se
  ven fallidos (listos, o generándose dentro del plazo). A propósito no
  coincide con la lista, que también muestra los fallidos para que se
  puedan borrar.

Errores:

| Caso | HTTP | `code` |
|---|---|---|
| No es miembro del álbum, o el recuerdo o la página no existen o no están listos | 404 | `not_found` |
| Lector que genera; editor que borra un recuerdo ajeno | 403 | `album_permission_denied` |
| Título vacío o de más de 100; sin elementos; más de 10 fotos; un elemento repetido, de otro álbum, o un texto de foto mandado como suelto; "con su texto" en una foto sin texto | 422 | `invalid_memory` |
| Llegó al tope de recuerdos (RN-59) | 422 | `too_many_memories` |
| Cuerpo mal formado (Pydantic) | 422 | `validation_error` |
| Un `cursor` que no dio la API | 400 | `invalid_cursor` |
| S3 no responde al bajar una página | 503 | `storage_unavailable` |

Un elemento de otro álbum responde 422 y no 404, porque no dice nada que la
persona no sepa: el álbum es suyo y el id lo mandó ella. Las pruebas
comprueban que el mensaje no dice si ese id existe.

## 3. Generación (P1 a P4)

1. **`POST`, en la petición:**
   - revisa el rol (dueño o editor) y el tope;
   - valida los elementos contra el álbum en una sola consulta;
   - calcula `output_type` (collage si no hay ningún texto, libro si hay
     alguno);
   - guarda `memory` (`generating`) y sus `memory_item`, confirma y
     responde 202.
2. **Después de responder** (`BackgroundTasks`, como D74), con su propia
   sesión de base:
   - lee los elementos y baja de S3 el original de cada foto;
   - arma las páginas con Pillow;
   - sube cada página y su miniatura a S3;
   - guarda las filas de `memory_page` y pasa a `ready`, en una sola
     transacción.
3. **Si algo falla** (falta un archivo, S3 o la base no responden): borra lo
   que alcanzó a subir y deja el recuerdo en `failed`. Se registra en el log
   sin datos personales.
   - "Falta" incluye una foto o un texto borrados entre el `POST` y el armado,
     y una foto cuyo texto ya no es el que se eligió (se borró y se escribió
     otro).
   - Si el armado termina después del plazo (P1), el recuerdo ya se muestra
     fallido: queda `failed` y se borra lo subido, para que nunca pase de
     fallido a listo.
   - Si falla la base, no se puede marcar: el plazo lo muestra fallido y
     `CleanUpPages` recoge lo subido.

Imágenes (P2):

- JPEG de 1440 × 1800 px, calidad 85, sin EXIF. Miniatura de 480 px de
  ancho, como las fotos.
- Fondo `#F4ECDF`, marco `#FFFBF4` y texto `#3E3128`: los mismos colores de
  la app (design de auth §3).
- **Collage:** una plantilla por cantidad (de 1 a 10 fotos). Cada foto se
  recorta para llenar su celda (centrada), con 24 px entre celdas y 72 px de
  borde.
- **Libro:**
  - Foto con texto: la foto llena el marco tipo polaroid y el texto va
    abajo, en Fraunces itálica 500, de 44 px a 30 px como mínimo (P3).
  - Foto sola: la foto en el marco.
  - Texto suelto: el texto centrado en la página, entre comillas.
  - Si el texto no cabe con la letra mínima, sigue en otra página con solo
    texto (P3).
- **Fuentes:** las páginas solo usan Fraunces itálica 500: ese archivo va en
  `app/modules/memories/adapters/services/fonts/` con su `OFL.txt`, la misma
  versión que la app (D79). Nunito Sans no se copia mientras ninguna página
  la use.
- Un texto suelto de 2000 caracteres (RN-36) cabe en una página con 30 px;
  solo el que va bajo una foto puede seguir en otra.

## 4. Capas (estructura de CLAUDE.md §5)

Módulo nuevo `app/modules/memories/`, con sus cuatro círculos y su contrato
en import-linter.

- **entities/**
  - `memory.py`:
    - `Memory`, `MemoryItem` (foto, texto o foto con texto), `ItemChoice` (lo
      elegido) y `MemberRole` (el rol que dice albums);
    - `shown_status(now, timeout)`, que da `failed` pasado el plazo;
    - las reglas de HU-01, como funciones puras: `memory_title`,
      `check_choices` y `output_type_for`.
  - `errors.py`: `InvalidMemoryError`, `TooManyMemoriesError`,
    `MemoryNotFoundError` y `MemoryPermissionDeniedError`.
- **use_cases/**
  - `generate_memory.py` (`GenerateMemory`), `render_memory.py`
    (`RenderMemory`, el paso en segundo plano), `list_memories.py`,
    `get_memory.py`, `get_memory_page.py`, `delete_memory.py`,
    `clean_up_pages.py`.
  - `ports.py`:
    - `MemoryGateway`;
    - `PageStorage` (S3);
    - `PageRenderer` (arma las imágenes; no sabe de S3);
    - `AlbumContent`: el **único** acceso a albums (ver abajo).
- **adapters/**
  - `controllers/memory_controller.py` y `memory_requests.py`;
  - `presenters/memory_responses.py`;
  - `gateways/memory_gateway.py`;
  - `services/pillow_page_renderer.py` (Pillow y las fuentes) y
    `s3_page_storage.py`. El código de boto3 (guardar, leer, borrar y listar)
    pasa a `app/shared/adapters/s3_bucket.py` (`S3Bucket`), que usan las
    fotos y las páginas: cada módulo lo envuelve en su puerto y lanza su
    propio error.
- **frameworks/**: `composition.py`, más `page_cleanup.py` para la limpieza
  periódica.

**Entre módulos (CLAUDE.md §7).** memories no importa entidades, gateways
ni modelos ORM de albums:

- albums ofrece un caso de uso, `MemorySources`, en
  `albums/use_cases/memory_sources.py`. Devuelve el rol de la persona en el
  álbum (o lanza `AlbumNotFoundError`) y, para los ids pedidos, la foto (su
  clave en S3) y su texto, o el texto suelto. Todos van filtrados por el
  álbum.
- La composición de memories lo recibe ya armado, detrás del puerto
  `AlbumContent`, y baja los originales con `MemorySources.photo_file` (que
  usa el `PhotoStorage` de albums).
- Un contrato nuevo de import-linter, "memories solo usa CurrentUser de auth
  y MemorySources de albums", lo vigila en el CI.

**Almacenamiento.**

- Las páginas van en `memories/{memory_id}/{page_id}` (y
  `…-thumb` para la miniatura), **fuera de `albums/`**. La limpieza de fotos borra todo lo
  de `albums/` que no es una foto o una portada; ahí también borraría las
  páginas.
- `CleanUpPages` hace lo mismo bajo `memories/`: borra los archivos de más
  de una hora sin fila en `memory_page`. Corre con la de fotos, cada
  `STORAGE_CLEANUP_INTERVAL_MINUTES`.
- Al borrar un recuerdo, sus claves se leen antes y se borran de S3 después
  de confirmar (D97).
- Al borrar el álbum (RN-26) o al purgar una cuenta, las filas se van en
  cascada y la limpieza recoge las páginas. albums no conoce memories, así
  que no las borra él (riesgo en §7).
- `memory_count`: albums define el puerto `MemoryCounter` y `main.py` le
  pasa el de memories (`MemoriesModule.memory_counter`, con la sesión de la
  petición). Al revés, `main.py` le pasa a memories
  `AlbumsModule.memory_sources`. Ninguno de los dos módulos importa al otro.
- El bucle de las tareas periódicas (purga de cuentas, limpieza de fotos y
  de páginas) pasa a `app/shared/frameworks/periodic.py`
  (`run_periodically`), para no tenerlo tres veces.

**Configuración** (todo tiene valor por defecto, así que el `.env` de cada
uno sigue sirviendo):

- `MAX_MEMORIES_PER_USER`: 200 (P5);
- `MAX_PHOTOS_PER_MEMORY`: 10 (RN-31);
- `MEMORY_GENERATION_TIMEOUT_MINUTES`: 10 (P1).

Las tres se agregan comentadas a `.env.example`, así que el PR dirá que lo
cambia (sin tocar la migración `0001`).

## 5. Permisos (RN-05, RN-33, RN-60)

| Acción | Dueño | Editor | Lector | De afuera |
|---|---|---|---|---|
| Generar | sí | sí | 403 | 404 |
| Ver la lista, un recuerdo y sus páginas | sí | sí | sí | 404 |
| Borrar | todos | solo los suyos | 403 | 404 |

`can_delete` sale de la misma regla (`Memory.can_be_deleted_by(user, role)`).

## 6. Pruebas

- **Entidades:**
  - `output_type_for`;
  - `check_choices`: vacío, 11 fotos, repetidos, `photo_id` y
    `description_id` a la vez;
  - `memory_title` (espacios, 100 y 101);
  - `shown_status` a los 9 y a los 11 minutos;
  - `can_be_deleted_by` por rol y con creador nulo.
- **Casos de uso** (dobles en memoria):
  - `GenerateMemory`: guarda en orden, calcula el formato, aplica el tope y
    devuelve 422 por un elemento de otro álbum o un texto de foto;
  - `RenderMemory`: bien, deja `ready` con sus páginas; si falta una foto,
    deja `failed` y borra lo subido;
  - `DeleteMemory`: borra las claves después de confirmar.
- **`PillowPageRenderer`:**
  - el collage sale de 1440 × 1800 para 1, 5 y 10 fotos;
  - el libro da una página por elemento;
  - un texto de 2000 caracteres sigue en otra página;
  - ninguna página lleva EXIF.
- **Gateway** (PostgreSQL real):
  - las restricciones de `memory_item` (mismo álbum, posición única);
  - la cascada al borrar el álbum;
  - borrar una foto deja `photo_id` en nulo y el recuerdo sigue con sus
    páginas (RN-58).
- **Controllers** (HTTP):
  - cada endpoint con dueño, editor, lector y alguien de afuera (RNF-02);
  - un recuerdo y una página de otro álbum con ids válidos: 404;
  - el recorrido completo: generar, ver `generating`, después `ready`,
    bajar la página 1 y borrar.
- **Limpieza:** borra páginas sin fila y respeta las de menos de una hora.
- **import-linter:** el contrato nuevo.

## 7. Riesgos

- **Memoria y tiempo del servidor:** 10 originales de hasta 3840 px se abren
  de a uno y se achican antes de pegarlos. La prueba mide que un collage de
  10 fotos de 4 MP tarde menos de 10 s en la máquina local. Mientras se
  arma no se retiene la base: la lectura se cierra antes de bajar las fotos
  y la escritura final abre otra transacción.
- **Armado que falla de forma inesperada** (un perfil de color que Pillow no
  convierte, un bug): queda `failed` al momento y se registra con su
  traceback, sin esperar el plazo.
- **Plazo:** `mark_ready` solo pasa a listo si el recuerdo sigue dentro del
  plazo, en el mismo `UPDATE`: uno que la app ya mostró fallido nunca pasa
  a listo. Por eso los topes de configuración: hasta 10 fotos (las
  plantillas) y hasta 60 minutos de plazo (la limpieza espera una hora).
- **`BackgroundTasks` se pierde si la API se reinicia:** queda `generating`
  y a los 10 minutos se ve como `failed`; la persona lo borra y lo genera de
  nuevo. Una cola de tareas (Redis) no hace falta todavía (boring-by-default).
- **Páginas de un álbum borrado:** quedan en S3 hasta la siguiente limpieza
  (como mucho una hora más el intervalo). Nadie las puede pedir, porque la
  fila ya no existe. Es el mismo riesgo aceptado para las fotos de una
  cuenta purgada (D97).
- **El tope por usuario** se cuenta en la petición: dos `POST` al mismo
  tiempo podrían pasarse por uno. Se toma un bloqueo de PostgreSQL por
  persona (`pg_advisory_xact_lock` con un hash de su id), que se suelta al
  confirmar: memories no toca la fila de `app_user`.
- **Texto que no cabe:** las líneas se cortan con la medida real de la
  fuente (`ImageFont.getlength`). Un emoji que la letra (Nunito Sans desde M1b) no trae sale como un
  cuadro; queda anotado como riesgo aceptado.

## 8. M1b · Libro con los textos junto a sus fotos (D109, D110, RN-95)

**Reparto (Pb1), en el caso de uso.** `RenderMemory` sigue leyendo los
elementos como hoy (`PageContent` por elemento) y, para un libro, los agrupa
con una función pura `book_entries(contents) -> list[BookEntry]`
(`use_cases/book_entries.py`):

- `BookEntry(photo: PagePhoto | None, texts: tuple[str, ...])`.
- Una entrada por foto, en el orden de las fotos, con su texto propio
  primero (si se eligió). Los textos sueltos, en su orden, se reparten
  después: con F fotos y T textos, la foto *i* (desde 0) recibe
  `T // F + (1 if i < T % F else 0)` textos, tomados en orden (D110). La
  posición de los textos entre las fotos ya no importa. Sin ninguna foto,
  una entrada por texto.
- `PageRenderer.book` recibe `Sequence[BookEntry]` en lugar de
  `Sequence[PageContent]`. El collage no cambia.

**Medidas (Pb2), en `page_layout.py`.** Dentro del marco (`FRAME_BOX`, de
120 a 1680 de alto), con 48 px entre la foto y el texto y 48 px al pie:

| Foto | Recuadro de la foto | Recuadro del texto |
|---|---|---|
| 920 | 168, 168, 1104 × 920 | 168, 1136, 1104 × 496 (el de hoy) |
| 760 | 168, 168, 1104 × 760 | 168, 976, 1104 × 656 |
| 600 | 168, 168, 1104 × 600 | 168, 816, 1104 × 816 |

- La foto sola sigue en `PHOTO_ALONE_BOX` y la página de solo texto en
  `TEXT_ALONE_BOX`.
- Los textos de una entrada se unen con una línea en blanco (`"\n\n"`;
  `wrap` ya respeta los saltos) y se miden con `fit` (44 a 30 px) en cada
  altura, de la más grande a la más chica. Gana la primera en que cabe todo.
- Si no cabe en ninguna: foto en 920, el texto a 30 px y lo que sobra en
  páginas de solo texto (`text_pages` de `pillow_book_text.py`, como hoy).

**Letra (Pb4).** `fonts/NunitoSans-Regular.ttf` (copiada de la app, misma
versión) y su `OFL.txt`. Se borran `Fraunces-MediumItalic.ttf` y su
licencia si nada más la usa. Nunito Sans trae menos glifos raros que
Fraunces; un emoji sigue saliendo como un cuadro (riesgo ya anotado en §7).

**Pruebas.**
- `book_entries`: foto sola; 2 fotos y 2 textos (uno cada una, aunque los
  textos vengan juntos al final); 2 y 3 (2 y 1); 3 y 2 (la tercera sola);
  foto con su texto propio más sueltos; solo textos.
- Renderer: una foto con tres textos cortos da una página; con textos que
  no caben en 920 usa 760 o 600 (se comprueba con un `measure` falso);
  con 2000 caracteres bajo una foto sigue en otra página; sin fotos, una
  página por texto.
- `RenderMemory`: un libro de 2 fotos y 3 textos sube 2 páginas.
