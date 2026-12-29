# Spec: albums — Diseño

Fase: Arquitectura. Clean Architecture por módulo (D69) y las reglas de
CLAUDE.md §7. Este diseño cubre **A1** (§1 a §6) y **A2** (§7); A3 a A5 se
diseñan al llegar a cada una.

## 1. Decisiones

| # | Decisión | Por qué |
|---|---|---|
| D93 (aprobada por Victor el 2026-12-10, registrada en el 01) | Dentro de un álbum, quien **no tiene acceso** recibe 404 `not_found` (D60). Quien **es miembro** pero su rol no permite la acción (RN-05: un editor que intenta borrar el álbum, un lector que intenta subir una foto) recibe 403 `album_permission_denied`. | D60 oculta que el álbum existe a quien no debe verlo. Un miembro ya sabe que existe, así que el 403 no revela nada y le dice a la app que muestre "no tienes permiso" en vez de "no existe". Se usa desde A3, cuando haya miembros; en A1 todo el que no es dueño recibe 404. |

No hace falta decidir el almacenamiento: MinIO en local y S3 después ya están
decididos (D46, D63, 04-arquitectura §1) y llegan con A4.

## 2. Contrato de la API (A1)

Todo con `HTTPBearer` (token de acceso). Errores con el formato de siempre:
`{code, message}`, y en 422 también `errors` (`validation_error`).

`POST /api/v1/albums` → 201 `AlbumResponse`

```json
{
  "name": "Viaje a Cusco",
  "base_category": "travel",
  "custom_category": null,
  "description": "Con la promo del cole",
  "date_start": "2026-07-20",
  "date_end": "2026-07-27"
}
```

- `base_category`: `family`, `friends`, `partner`, `travel`, `celebrations`,
  `studies`, `work` o `personal` (enum `base_category` del modelo). La app
  muestra el texto en español.
- Exactamente una de `base_category` y `custom_category` (RN-63).
- `name`: de 1 a 100 caracteres sin los espacios de los lados (RN-36).
  `custom_category`: de 1 a 50. `description`: hasta 500, se guarda tal cual;
  si queda vacía, se guarda `null`.
- `date_end` exige `date_start` y no puede ser anterior. Si es igual a
  `date_start`, se guarda `null` (fecha única).

| Respuesta | Cuándo | Código |
|---|---|---|
| 201 | Creado | — |
| 401 | Sin sesión válida | `not_authenticated` o `access_token_expired` |
| 409 | Ya tengo un álbum con ese nombre (RN-21) | `album_name_taken` |
| 422 | Datos inválidos | `validation_error` |

`AlbumResponse`:

```json
{
  "id": "0193…",
  "name": "Viaje a Cusco",
  "base_category": "travel",
  "custom_category": null,
  "description": "Con la promo del cole",
  "date_start": "2026-07-20",
  "date_end": "2026-07-27",
  "role": "owner",
  "created_at": "2026-12-10T15:04:05Z",
  "updated_at": "2026-12-10T15:04:05Z"
}
```

- `role`: `owner`, `editor` o `viewer`. En A1 siempre `owner`.
- La portada (`cover`) se agrega en A4. Los datos del dueño, para los álbumes
  compartidos, en A3.
- No devuelve `owner_id` ni `last_reminder_sent_on`: la app no los necesita.

`GET /api/v1/albums?limit=20&cursor=…` → 200 `{items: AlbumResponse[], next_cursor}`

- Álbumes donde soy dueño o, desde A3, miembro. Por `id` descendente (UUIDv7:
  del más nuevo al más antiguo; aprobado por Victor el 2026-12-10). No se
  reordena al editar un álbum.
- `limit` de 1 a 100, 20 por defecto; `cursor` es el último id de la página
  anterior (`id < cursor`). Sin `OFFSET`, igual que la lista del superusuario.

`GET /api/v1/albums/{album_id}` → 200 `AlbumResponse` · 404 `not_found` si no
existe o no tengo acceso (D60).

`PATCH /api/v1/albums/{album_id}` → 200 `AlbumResponse`

- Solo los campos que se mandan. `description`, `date_start` y `date_end`
  aceptan `null` para borrarlos (borrar `date_start` exige borrar `date_end`).
- La categoría que llega reemplaza a la anterior, sea base o propia: basta
  mandar `base_category` o `custom_category` (la otra puede llegar en `null`).
  Las dos con valor, o solo `null`, dan 422 `validation_error`.
- La fecha se revisa completa, con lo que ya está guardado, y siempre en la
  entidad: mover el inicio después del fin guardado, borrar el inicio dejando
  el fin, o mandar las dos mal, da 422 `invalid_album_dates`. Un solo código
  para la regla de las fechas en el PATCH (al crear, como no hay nada
  guardado, es `validation_error`).
- 404 si no tengo acceso; 403 `album_permission_denied` si soy miembro pero no
  dueño (desde A3, D93); 409 `album_name_taken`; 422.

`DELETE /api/v1/albums/{album_id}` → 204 · 404 / 403 igual que PATCH.

- Borra la fila de `album`; la base borra en cascada miembros, invitaciones,
  etiquetas, fotos, descripciones y recuerdos (RN-26, `ON DELETE CASCADE` del
  modelo). Desde A4 también hay que borrar los archivos del almacenamiento
  (ver §6).

## 3. Capas (estructura de CLAUDE.md §5)

```
app/modules/albums/
├── entities/
│   ├── album.py          Album, AlbumDates, Category (base o personalizada), AlbumRole
│   └── errors.py         AlbumNameTakenError, AlbumNotFoundError, AlbumPermissionDeniedError
├── use_cases/
│   ├── ports.py          AlbumGateway (Protocol), AlbumPage, UnitOfWork, Clock
│   ├── create_album.py   CreateAlbum
│   ├── list_my_albums.py ListMyAlbums
│   ├── get_album.py      GetAlbum
│   ├── update_album.py   UpdateAlbum
│   └── delete_album.py   DeleteAlbum
├── adapters/
│   ├── controllers/      dependencies.py (AlbumsUseCases) y album_controller.py
│   ├── presenters/       responses.py y album_presenter.py
│   └── gateways/         orm_models.py (AlbumRecord, AlbumMemberRecord) y album_gateway.py
└── frameworks/composition.py   AlbumsModule.use_cases(session)
```

- **Entidad `Album`:** guarda las reglas de RN-20 a RN-22, RN-25, RN-36 y
  RN-63 (largos, una sola categoría, fechas). `Album.create(...)` normaliza el
  nombre y la fecha única; `album.edit(...)` aplica los mismos chequeos. Es
  Python puro.
- **Acceso:** `AlbumGateway.find_for_user(album_id, user_id)` devuelve el
  álbum con el rol de esa cuenta (`owner` si es el dueño, el de
  `album_member` si es miembro) o `None`. Los casos de uso deciden: `None` →
  `AlbumNotFoundError` (404); rol sin permiso → `AlbumPermissionDeniedError`
  (403, D93). Así ninguna consulta trae un álbum sin filtrar por la cuenta
  (04-arquitectura §2, RNF-02).
- **Nombre repetido:** se revisa antes de guardar para dar un error claro, y
  además el índice `uq_album_owner_name_ci` lo garantiza ante dos
  peticiones a la vez: el gateway traduce esa violación a
  `AlbumNameTakenError`. La entidad guarda el nombre sin espacios a los
  lados, así que `lower(name)` compara bien.
- **Lista:** una consulta sobre `album` con `LEFT JOIN album_member` filtrada
  por `owner_id = :user OR album_member.user_id = :user`, ordenada por
  `album.id DESC` con `LIMIT limit + 1`. Con el `OR`, PostgreSQL recorre
  `album` por su clave primaria: alcanza para el MVP. En A3 se parte en dos
  consultas con `UNION ALL` (dueño por `owner_id`, miembro por
  `ix_album_member_user`), ver §6.
- **Escrituras:** `save` y `delete` filtran también por `owner_id`, aunque el
  caso de uso ya revisó el acceso: así ninguna escritura depende solo de ese
  chequeo.
- **Entre módulos:** `albums` solo importa de `auth` la dependencia
  `CurrentUser`, como `users`. Contratos nuevos de import-linter: capas de
  `albums`, "albums solo usa CurrentUser de auth", y que `auth` y `users` no
  dependan de `albums`.
- **Composición:** `main.open_request_scope` agrega `request.state.albums`,
  con la misma sesión de base de la petición.

## 4. Cuentas en otros estados

- Solo una cuenta activa llega a estos endpoints: `CurrentUser` ya lo revisa
  (RN-17, RN-67).
- Una cuenta eliminada al vencer los 30 días (RN-14) se lleva sus álbumes
  por la cascada de `fk_album_owner`, que ya existe. Desde A4 la purga también
  debe borrar los archivos (ver §6).
- Qué ven los miembros de los álbumes de un dueño desactivado (RN-68: siguen
  viéndolos) o pendiente de eliminación (RN-14: "nadie ve sus recuerdos") se
  decide en A3, cuando existan miembros. [PENDIENTE]

## 5. Pruebas (A1)

- **Entidad:** nombre y categoría sin espacios, largos límite (100, 50, 500),
  una sola categoría, fecha única, rango, fin antes del inicio, fin sin
  inicio, inicio igual a fin, editar cada campo y borrar la fecha.
- **Casos de uso** con dobles: crear, nombre repetido (con otras mayúsculas),
  listar por páginas, ver, editar, borrar, 404 para un álbum ajeno.
- **Gateway contra PostgreSQL:** guardar y leer, `find_for_user` (dueño, otra
  cuenta), lista por páginas sin repetir, el índice único traducido a
  `AlbumNameTakenError`, y que borrar el álbum lo quita.
- **API contra PostgreSQL**, incluidas las pruebas de acceso entre cuentas
  (RNF-02, obligatorias):
  - dos cuentas: ninguna ve, edita ni borra los álbumes de la otra (404);
  - la otra cuenta puede usar el mismo nombre;
  - 401 sin sesión en los cinco endpoints;
  - los 422 de cada campo y el 409.
- El 403 de D93 se prueba en A3, cuando se puedan crear miembros.

## 6. Riesgos

- **Archivos huérfanos (desde A4):** la cascada borra las filas de `photo` pero
  no los archivos en S3. Antes de A4 hay que decidir cómo se borran (al borrar
  el álbum, en la purga de cuentas y al borrar una foto). [PENDIENTE para A4]
- **Para A3** (señalado en la revisión de A1):
  - la lista con `OR` sobre el outer join no usa índices: partirla en dos
    consultas con `UNION ALL`;
  - `find_for_user(..., for_update=True)` bloquea solo la fila de `album`; si
    a la vez se saca a un miembro o se le cambia el rol, hay que bloquear o
    volver a leer su fila de `album_member`;
  - probar el 403 de D93 contra PostgreSQL, con miembros reales.
- **Fecha y aviso anual:** si el dueño cambia la fecha de inicio,
  `last_reminder_sent_on` sigue con el último envío. Se revisa en la spec del
  aviso anual (RF-14); A1 no lo toca. [PENDIENTE para RF-14]

## 7. A2 · Etiquetas

### 7.1 Decisión

| # | Decisión | Por qué |
|---|---|---|
| **D94** (aprobada por Victor el 2026-12-10, registrada en el 01) | Modelo físico v1.7, editando la 0001 (D64): (1) `ck_tag_name_lowercase CHECK (name = lower(name))` en `tag` (RN-73); (2) un trigger `AFTER DELETE ON album_tag FOR EACH ROW` que borra la fila de `tag` si ya ningún `album_tag` la usa (RN-74). Cada integrante recrea su base local. | El trigger cubre los tres caminos por los que una etiqueta queda sin uso: quitarla (albums), borrar el álbum (cascada) y purgar la cuenta (cascada desde auth, que no puede depender de albums, D69). En código habría que repetirlo en tres lugares y uno quedaría en el módulo equivocado. El CHECK garantiza RN-73 aunque alguien escriba en la base sin pasar por la API. |

### 7.2 Contrato de la API

`AlbumResponse` (el de un álbum, `GET /albums/{id}`, POST y PATCH) suma:

```json
"tags": [
  {"name": "cusco", "removable": true},
  {"name": "viaje_2026", "removable": true}
]
```

- En orden alfabético. `removable` dice si quien pregunta puede quitarla
  (RN-72): el dueño, siempre; un editor, si la puso él; un lector, nunca. En
  A2 solo hay dueños, así que siempre es `true`; se manda desde ya para que
  el contrato no cambie en A3.
- La lista `GET /albums` no las trae (las tarjetas de Inicio no las
  muestran; la búsqueda, RF-19, decidirá si hacen falta). Por eso la lista
  pasa a usar su propio modelo, `AlbumSummaryResponse` (los mismos campos de
  A1, sin `tags`), y el cliente de la app se regenera.

`POST /api/v1/albums/{album_id}/tags` → 200 `{"tags": [...]}` (la misma forma
de arriba)

```json
{"name": "#Cusco"}
```

- Se quitan los espacios de los lados y un `#` al inicio, se normaliza a NFC
  (para que una "é" escrita como "e" + tilde cuente igual) y se pasa a
  minúsculas. Después: de 1 a 50 caracteres, solo letras, números y `_`
  (letras con `str.isalpha()`, dígitos con `str.isdecimal()` y `_`; más
  estricto que `isalnum()`, que acepta cosas como "½", y dentro de lo que
  permite `[[:alnum:]_]` del CHECK). Si no, 422 `validation_error` en `name`.
- Si el álbum ya la tiene, no hace nada y responde igual (200): agregar es
  idempotente y no cambia quién la puso.
- 404 `not_found` sin acceso (D60); 403 `album_permission_denied` si soy
  lector (desde A3, D93).

`DELETE /api/v1/albums/{album_id}/tags/{name}` → 204

- `name` se normaliza igual (sin `#`, minúsculas). Si el álbum no la tiene,
  204 igual. Un nombre mal formado da 422 `invalid_tag` (nunca podría estar
  en el álbum).
- Permisos de RN-72: dueño, cualquiera; editor, solo si `added_by` es él;
  lector o editor sobre una ajena, 403 `album_permission_denied`; sin acceso,
  404.

Por qué dos endpoints y no `tags` en el PATCH del álbum: el PATCH es solo del
dueño (RN-05) y las etiquetas también las ponen los editores; además, agregar
y quitar de a una evita que dos personas se pisen la lista completa.

### 7.3 Capas

```
entities/tag.py           TagName (normaliza y valida RN-41 y RN-73), AlbumTag (nombre, added_by)
                          y can_remove(role, user_id) con RN-72
use_cases/ports.py        TagGateway (Protocol): tags_of, add, remove
use_cases/album_tags.py   AddAlbumTag y RemoveAlbumTag (comparten visible_tags)
use_cases/get_album.py    también trae las etiquetas
adapters/gateways/        TagRecord, AlbumTagRecord y SqlTagGateway
adapters/controllers/     POST y DELETE en album_controller.py; AddTagRequest
adapters/presenters/      TagResponse, AlbumTagsResponse; la lista usa
                          AlbumSummaryResponse (sin etiquetas)
```

- **Acceso:** los dos casos de uso empiezan con `find_for_user` (mismo
  patrón que A1): `None` → 404; rol sin permiso → 403.
- **Agregar** (`SqlTagGateway.add`), en la transacción de la petición:
  1. `INSERT INTO tag (id, name) VALUES (...) ON CONFLICT ((lower(name))) DO
     UPDATE SET name = EXCLUDED.name RETURNING id`: una sola sentencia que
     crea o reusa la fila y la bloquea hasta el commit;
  2. `INSERT INTO album_tag (album_id, tag_id, added_by) ... ON CONFLICT DO
     NOTHING`.
  Dos peticiones a la vez con la misma etiqueta no fallan.
- **Quitar:** `DELETE FROM album_tag` filtrando por álbum y etiqueta (el id
  se busca por `lower(name)`, que usa `uq_tag_name_ci`; y por
  `added_by` cuando quien quita es editor, para que la escritura no dependa
  solo del chequeo del caso de uso). El trigger borra la fila de `tag` si
  quedó sin uso.
- **Leer:** una consulta `album_tag JOIN tag` por `album_id`, ordenada por
  `tag.name`.

### 7.4 Pruebas (A2)

- **Entidad `TagName`:** `#Cusco` → `cusco`, espacios a los lados, `Perú`,
  `ñandú`, NFC (e + tilde combinada), 50 y 51 caracteres, vacío, solo `#`,
  espacio en medio, guion, punto, emoji. `can_remove` para dueño, editor
  (propia, ajena, de alguien borrado) y lector.
- **Casos de uso** con dobles: agregar, repetir, quitar, quitar una que no
  está, 404 ajeno, 403 de lector y de editor sobre una ajena.
- **Gateway y trigger contra PostgreSQL:** agregar crea `tag` una sola vez
  para dos álbumes; quitarla de uno la deja, quitarla del último la borra;
  borrar el álbum borra las que quedaron sin uso y deja las compartidas;
  borrar (purgar) la cuenta también; el CHECK rechaza mayúsculas.
- **API contra PostgreSQL** (RNF-02): dos cuentas con la misma etiqueta, una la
  quita y la otra la conserva; ninguna pone ni quita etiquetas en álbumes de
  la otra (404); 401 sin sesión; 422 de formato; `tags` en el detalle del
  álbum.
- El 403 (lector, editor sobre una ajena) contra PostgreSQL se prueba en A3,
  con miembros reales.

### 7.5 Riesgos

- **Carrera entre quitar la última y agregar la misma:** si una petición
  borra la última `album_tag` de `cusco` (y el trigger borra `tag`) mientras
  otra la está agregando, la segunda podría quedarse sin la fila. El paso 1
  bloquea la fila: el trigger de la otra petición espera y, al ver la nueva
  `album_tag`, no la borra (atrapa `foreign_key_violation`). Si aun así la
  clave foránea fallara, el gateway reintenta una vez desde el paso 1. Costo:
  una versión vieja de la fila de `tag` cada vez que se agrega una existente,
  que limpia el autovacuum.
- **`lower` de Python y de PostgreSQL** pueden diferir en letras raras (la
  `ẞ` alemana, la `İ` turca). El CHECK lo atrapa como error de la base en vez
  de guardar algo inconsistente; se traduce a 422 `invalid_tag` (no
  `validation_error`, porque ya pasó la validación del pedido).
- **El trigger es por fila y su bloque `EXCEPTION` abre una subtransacción
  por cada `album_tag` borrada.** Purgar una cuenta con cientos de etiquetas
  es más lento, pero ocurre poco. Si se vuelve un problema, se cambia a un
  trigger por sentencia con tabla de transición (nueva versión del modelo).
- **Sin máximo por álbum (RN-53):** alguien podría poner miles. Resuelto en
  A2b con el tope de 10 (RN-75, D95; §8).

## 8. A2b · Tope de etiquetas (RN-75, D95)

### 8.1 Contrato de la API

Solo cambia `POST /api/v1/albums/{album_id}/tags`: si el álbum ya tiene 10
etiquetas y la que llega no está entre ellas, responde 422:

```json
{"code": "too_many_tags", "message": "Un álbum puede tener hasta 10 etiquetas."}
```

El orden de las revisiones no cambia: el formato lo revisa Pydantic antes de
entrar al endpoint (422 `validation_error`; no depende del álbum, así que no
revela nada); después, en el caso de uso, el acceso (404), el rol (403) y al
final el tope. Una etiqueta que el álbum ya tiene responde 200 aunque haya 10.
No cambia el modelo físico ni la `0001`: el tope lo revisa la API.

### 8.2 Capas

- **entities/tag.py:** `ALBUM_TAG_LIMIT = 10` y
  `check_room_for(current: list[AlbumTag], name: TagName)`, que lanza
  `TooManyTagsError` si `name` no está en `current` y ya hay 10. Es una regla
  pura (RN-75), con su test.
- **entities/errors.py:** `TooManyTagsError(BusinessRuleError)` con `code =
  "too_many_tags"` → 422 por su categoría (`error_presenter`).
- **use_cases/album_tags.py:** `AddAlbumTag.execute` lee `tags_of(album)` y
  llama a `check_room_for` antes de `add`. La fila del álbum ya está
  bloqueada (`find_for_user(..., for_update=True)`), así que dos pedidos al
  mismo álbum van de a uno y el conteo no se queda viejo.
- **adapters/controllers:** el 422 nuevo se documenta en `responses` del POST
  para que el cliente generado lo conozca.

### 8.3 Pruebas

- Entidad: con 9 deja pasar; con 10 y una nueva lanza; con 10 y una que ya
  está no lanza.
- Caso de uso con dobles: con 10 no llama a `add` ni a `commit`; un lector con
  10 recibe 403 y otra cuenta 404, no el error del tope.
- Gateway contra PostgreSQL: `find_for_user(..., for_update=True)` bloquea la
  fila del álbum hasta confirmar (una segunda conexión espera y, con
  `lock_timeout`, falla). Es lo que hace que dos pedidos a la vez no pasen de
  10 (HU-09).
- API contra PostgreSQL: poner 10, la 11 da 422 `too_many_tags`; repetir una
  de las 10 da 200; quitar una y poner otra funciona.

### 8.4 Riesgos

- **Álbumes con más de 10 de antes:** solo en bases locales de prueba (no hay
  datos reales, D64). La API no las borra: el álbum las sigue mostrando y no
  deja agregar hasta quedar por debajo de 10.

## 9. A3 · Invitaciones

Sin cambios en el modelo: `album_invitation` y `album_member` ya están en la
v1.7. No cambia `.env.example` (usa `WEB_APP_ORIGIN`, D65). Decisiones P1 a
P8 (D96) en requirements.

### 9.1 Contrato de la API

`POST /api/v1/albums/{album_id}/invitations` → 201 (solo el dueño)

```json
{"email": "ana@ejemplo.pe", "role": "editor"}
```

```json
{"id": "…", "email": "ana@ejemplo.pe", "role": "editor",
 "created_at": "…", "expires_at": "…"}
```

- `email`: `EmailStr` de hasta 254, guardado en minúsculas. `role`:
  `editor` o `viewer`.
- Errores: 422 `validation_error`, 422 `cannot_invite_yourself`, 409
  `already_member`, 422 `album_full` (P7), 403 `album_permission_denied`, 404 `not_found`, 429
  `too_many_requests` (clave `album_invite:<user_id>`, 10 por minuto, P5).
- El correo se manda con `BackgroundTasks` (D74). Si falla, se registra sin
  el token y la invitación queda: el dueño puede invitar otra vez (P2).

`GET /api/v1/albums/{album_id}/invitations` → 200 `{"items": [...]}` (la
forma de arriba). Solo pendientes, de la más nueva a la más antigua. Sin
páginas: son pocas y vencen en 24 h.

`DELETE /api/v1/albums/{album_id}/invitations/{invitation_id}` → 204 (anula
con `revoked_at`; si ya no estaba pendiente, 204 igual).

`POST /api/v1/albums/invitations/preview` → 200 (con sesión)

```json
{"token": "…"}
```

```json
{"album_id": "…", "album_name": "Viaje a Cusco", "role": "editor",
 "invited_by": {"first_name": "Victor", "paternal_surname": "Vergara",
                "username": "victor"},
 "expires_at": "…"}
```

`POST /api/v1/albums/invitations/accept` → 200 `{"album_id": "…", "role":
"editor"}` (con sesión; mismo cuerpo `{"token"}`).

- El token va en el cuerpo y no en la ruta: así no queda en los logs de
  acceso. `invited_by` es `null` si esa cuenta ya no existe (la invitación
  queda con `ON DELETE SET NULL`).
- Errores de los dos: 404 `invitation_not_found` (no existe, usada o
  anulada), 400 `invitation_expired` (como `expired_token` de auth), 403 `invitation_for_another_account`.
  En ese orden: un token que no existe nunca revela nada.

### 9.2 Token y enlace

- Secreto de 32 bytes con `secrets.token_urlsafe`; en la base solo su
  SHA-256 (`token_hash`, como las sesiones de RN-67). Se busca por el hash
  con `uq_album_invitation_token`.
- Enlace: `{WEB_APP_ORIGIN}/invitations?token=…`, que abre la app web (D65,
  D80: se abre con o sin sesión; la app pide entrar o registrarse y vuelve).
- Vence a las 24 h de crearse (`expires_at`, RN-28).

### 9.3 Capas

```
entities/invitation.py        Invitation (pendiente, check_can_accept, accept) y sus errores;
                              anular es un UPDATE del gateway (revoke, revoke_pending_to)
use_cases/member_ports.py     InvitationGateway, MemberGateway (count, has_email, add),
                              PeopleDirectory (Person), InvitationTokens (crear y hashear);
                              aparte de ports.py para no pasar de ~150 líneas
use_cases/invitation_mailer.py InvitationMailer: correo de invitación y "aceptó" al dueño
use_cases/owner_access.py     owner_access(..., for_update=False) para solo leer
use_cases/invite_member.py    InviteMember (dueño; anula la pendiente del mismo correo)
use_cases/album_invitations.py ListInvitations y RevokeInvitation
use_cases/accept_invitation.py PreviewInvitation y AcceptInvitation
adapters/gateways/            AlbumInvitationRecord, SqlInvitationGateway, SqlMemberGateway;
                              PersonRecord: modelo propio de solo lectura sobre app_user
                              (nombre, apellido paterno, usuario, correo), como hace users
adapters/services/            SecretInvitationTokens (secrets + sha256)
adapters/controllers/         invitation_controller.py (los cinco endpoints)
adapters/presenters/          InvitationResponse, InvitationPreviewResponse, JoinedAlbumResponse
frameworks/composition.py     arma todo; el mailer recibe EmailSender y WEB_APP_ORIGIN
```

- **Entre módulos:** `albums` no importa `auth` ni `users`. El correo de
  quien invita y de quien acepta llega por `CurrentUser` (`email`), que se
  importa solo en `controllers/dependencies.py` (el único `ignore_imports`
  del contrato de import-linter); el nombre
  de quien invita se lee con `PersonRecord`, un modelo propio sobre
  `app_user`, igual que `users` lee el perfil (CLAUDE.md §7).
- **Ya es miembro** (409): `album_member JOIN app_user` por
  `lower(email)`. Solo lo ve el dueño, que ya ve a sus miembros.
- **Invitar otra vez** (P2): en la misma transacción, `UPDATE
  album_invitation SET revoked_at = now()` de las pendientes de ese correo y
  álbum, y después el `INSERT`. El álbum se lee con `for_update` (como A2b)
  para que dos invitaciones a la vez al mismo correo no dejen dos
  pendientes.
- **Tope de 10 (P7):** `ALBUM_PEOPLE_LIMIT = 10` en `entities/invitation.py`
  (un solo número, para cambiarlo por plan más adelante). Se cuenta con el
  álbum bloqueado: 1 (dueño) + filas de `album_member` + invitaciones
  pendientes sin vencer de **otros** correos. Al aceptar no se vuelve a
  contar: la pendiente ya ocupaba su lugar.
- **Aceptar:** `SELECT … FOR UPDATE` de la invitación por hash; revisa
  pendiente, vencimiento y correo; `INSERT INTO album_member … ON CONFLICT
  DO NOTHING` (si ya era miembro, su rol no cambia); `used_at` y `used_by`.
  Todo en una transacción: dos aceptaciones a la vez no la usan dos veces.
  Después de confirmar, el correo al dueño ("Ana aceptó tu invitación…",
  P8) sale en segundo plano; si el dueño ya no tiene cuenta, no se manda.
- **Dueño que acepta su propia invitación:** no puede pasar (422 al
  invitarse), pero si el dueño cambiara de correo en el futuro, aceptar no lo
  agrega como miembro: responde su rol de dueño.

### 9.4 Pruebas (A3)

- **Entidad:** pendiente, vencida (justo a las 24 h), usada, anulada;
  `accept` con otro correo (mayúsculas distintas cuentan igual).
- **Casos de uso con dobles:** invitar (crea, anula la anterior, 409, 422
  propio, 403 editor y lector, 404 ajeno); listar solo pendientes; anular
  idempotente y de otro álbum 404; preview y aceptar (los tres errores, ya
  miembro, dueño).
- **Gateways contra PostgreSQL:** el hash único, la anulación de la anterior,
  `ON CONFLICT` al aceptar, el bloqueo de la invitación (segunda conexión con
  `lock_timeout` falla) y `PersonRecord` sin cuenta (`None`).
- **API contra PostgreSQL con tres cuentas (RNF-02):** el dueño invita, la
  invitada ve y acepta, el álbum aparece en su lista con el rol; una tercera
  cuenta con el enlace recibe 403; el editor recién entrado no puede invitar
  (403); otra cuenta no ve las invitaciones (404). El correo sale con el
  enlace (doble de `EmailSender`) y la respuesta es igual con o sin cuenta.
- **Límite:** la invitación 11 en un minuto da 429.
- **Tope (P7):** con dueño + 6 miembros + 3 pendientes, una nueva da 422
  `album_full`; reinvitar a una pendiente da 201; una pendiente vencida no
  cuenta. Dos invitaciones a la vez con 9 personas: solo entra una (álbum
  bloqueado).
- **Correo al dueño al aceptar:** sale con el nombre de quien aceptó y el
  del álbum.

### 9.5 Riesgos

- **El enlace se reenvía:** no sirve, porque solo lo acepta la cuenta de ese
  correo (P1).
- **Spam de invitaciones:** el límite por cuenta (P5) lo frena; un tope de
  pendientes por álbum queda para después si hace falta.
- **Correo que no llega:** el dueño ve la invitación pendiente y puede
  invitar otra vez; no hay reintentos solos (D74).
- **Reinvitar mientras se acepta:** `revoke_pending_to` pone las condiciones
  de pendiente en el `WHERE` del `UPDATE`, así una fila que otra transacción
  acaba de marcar como usada no se anula (test con dos sesiones).
- **Riesgo aceptado:** en esa misma carrera puede quedar una invitación nueva
  pendiente para alguien que ya es miembro. Ocupa un lugar hasta que vence
  (24 h) o el dueño la anula, y aceptarla no cambia su rol
  (`find_for_user` lo encuentra primero).
- **Nombres con saltos de línea:** el asunto del correo se arma en una sola
  línea. [PROPUESTA] que el tipo `Name` rechace saltos de línea al registrarse
  (cambio de auth y users, fuera de A3).
- **Token en la URL web:** el frontend debe quitarlo de la barra apenas lo
  lee (nota para la spec del frontend de A3).
- **Límite de invitaciones:** cuenta todos los intentos, también los que
  fallan (409, 422), igual que los otros límites (D77).

## 10. A3b · Miembros

Requisitos: HU-13 a HU-16 (aprobados con D96). No cambia la `0001` ni
`.env.example`: `album_member` ya tiene `role` y la cascada de RN-79.

### 10.1 Endpoints

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/albums/{album_id}/members` | Cualquier miembro (RN-78) | 200 `{"items": [MemberResponse]}` |
| `PATCH /api/v1/albums/{album_id}/members/{user_id}` `{"role"}` | Dueño (RN-69) | 200 `MemberResponse` |
| `DELETE /api/v1/albums/{album_id}/members/{user_id}` | Dueño (RN-27) | 204 |
| `DELETE /api/v1/albums/{album_id}/members/me` | Editor o lector (RN-70) | 204 |

- `MemberResponse`: `user_id`, `first_name`, `paternal_surname`, `username`
  y `role` (`owner`, `editor` o `viewer`). Nunca el correo (RN-78).
- Orden: el dueño primero; después los miembros por nombre, apellido
  paterno y @usuario, sin mayúsculas. Sin paginar: son 10 como máximo (RN-80).
- `role` del PATCH: solo `editor` o `viewer`; otro valor, 422
  `validation_error`.
- `/members/me` se declara antes que `/members/{user_id}` (el id es un UUID,
  así que `me` no chocaría, pero el orden lo deja claro en el OpenAPI).

### 10.2 Errores

| Caso | Respuesta |
|---|---|
| Álbum ajeno o del que ya salí | 404 `not_found` (D60) |
| Editor o lector que cambia un rol o saca a alguien | 403 `album_permission_denied` (D93) |
| Cambiar el rol del dueño | 422 `owner_role_fixed` "El dueño siempre es dueño del álbum." |
| Cambiar el rol de alguien que no es miembro | 404 `member_not_found` "Esa persona no es miembro del álbum." |
| Sacar al dueño o que el dueño salga | 422 `owner_cannot_leave` "El dueño no puede salir de su álbum; puede borrarlo." |
| Sacar a alguien que ya no es miembro | 204 (idempotente, como anular una invitación) |

### 10.3 Lista de álbumes con el dueño (HU-13)

- `GET /api/v1/albums` suma a cada álbum `owner`: `first_name`,
  `paternal_surname` y `username`, para "COMPARTIDOS CONMIGO". En los
  propios viene el de uno mismo; la app no lo muestra.
- Solo la lista: `AlbumResponse` (el álbum abierto) no cambia. Por eso la
  lista usa `AlbumListItemResponse(AlbumSummaryResponse)` con `owner`.
- `list_for_user` se parte en dos consultas con `UNION ALL` (dueño por
  `owner_id`, miembro por `album_member`), como pedía la revisión de A1
  (§6): el `OR` sobre el outer join no usa índices. Se une a `PersonRecord`
  por `owner_id` para el nombre.

### 10.4 Capas

```
entities/errors.py            OwnerRoleFixedError, OwnerCannotLeaveError, MemberNotFoundError
use_cases/member_ports.py     AlbumMember; MemberGateway suma list_of, get, set_role, remove
use_cases/album_members.py    ListMembers, ChangeMemberRole, RemoveMember, LeaveAlbum
use_cases/invitation_mailer.py left(owner, member, album_name): "Ana salió del álbum…" (P8)
use_cases/ports.py            AlbumListItem (AlbumAccess + AlbumOwner) para la lista
adapters/gateways/            SqlMemberGateway (las cuatro); album_list.py: la consulta de
                              SqlAlbumGateway.list_for_user (aparte, por largo)
adapters/controllers/         member_controller.py (los cuatro endpoints)
adapters/presenters/          MemberResponse, MemberListResponse, AlbumListItemResponse
```

- **Bloqueo:** cambiar el rol, sacar y salir leen el álbum con
  `find_for_user(..., for_update=True)`. Las acciones de un editor que
  escriben (poner etiquetas, más adelante subir fotos) también bloquean esa
  fila, así que no se cruzan con un cambio de rol: o pasan antes con el rol
  viejo o después con el nuevo. Cierra el riesgo de §6.
- **Dueño en la lista:** `ListMembers` lee al dueño con `PeopleDirectory` y
  a los miembros con `MemberGateway.list_of` (un `JOIN` con `PersonRecord`).
- **Salir (RN-70):** borra la fila de `album_member`; después de confirmar,
  el correo al dueño sale en segundo plano (D74). Lo que subió se queda: hoy
  solo etiquetas (`added_by` sigue apuntando a su cuenta, RN-72).
- **Sacar (RN-27):** igual, sin correo (P8 solo avisa al salir). Su próxima
  petición recibe 404: `find_for_user` ya no lo encuentra.
- Un miembro con la cuenta desactivada o pendiente de eliminación sale en
  la lista y se le puede cambiar el rol o sacar (RN-79).

### 10.5 Pruebas (A3b)

- **Casos de uso con dobles:** lista (dueño primero, orden por nombre),
  cambiar rol (200, mismo rol, dueño 422, no miembro 404, editor 403, ajeno
  404), sacar (204, idempotente, dueño 422, editor 403), salir (204 y correo
  al dueño; dueño 422; ajeno 404).
- **Gateways contra PostgreSQL:** `list_of` con el orden, `set_role`,
  `remove`, y `list_for_user` con `UNION ALL` (propios y compartidos, sin
  repetir, por páginas, con el dueño).
- **API contra PostgreSQL con tres cuentas (RNF-02):** el dueño invita a
  dos; los tres ven la lista sin correos; el editor no cambia roles ni saca
  (403); el dueño pasa al editor a lector y ese lector ya no puede poner
  etiquetas (403); el dueño saca al lector y este recibe 404 en el álbum y
  ya no lo ve en su lista; el otro sale y al dueño le llega el correo; una
  cuenta ajena recibe 404 en los cuatro endpoints; 401 sin sesión.
- **Correo:** "salió" con el nombre de quien sale y el del álbum, en una
  sola línea el asunto.

### 10.6 Riesgos

- **El dueño se va a un rol menor:** imposible, `owner_role_fixed`.
- **Salir y volver a invitar:** quien salió puede ser invitado otra vez;
  vuelve con el rol nuevo. Sus etiquetas viejas siguen siendo suyas.
- **Correo que no llega:** el dueño igual ve la lista actualizada (D74).
- **Avisar a quien sacan o le cambian el rol:** fuera de A3b (Victor eligió
  solo los dos avisos de P8).
- **Dueño pendiente de eliminación:** sus álbumes siguen visibles para los
  miembros hasta la purga (RN-79 lo cubre para miembros; para el dueño se
  decide con los recuerdos, módulo `memories`, por RN-14). [PENDIENTE]

## 11. A4a · Fotos y portada

Requisitos: HU-17 a HU-21 (aprobados, D97 y D98). **Cambia la `0001`**:
modelo v1.8, `photo.taken_on_day_known` y `ck_photo_unknown_day_first`
(RN-81, D64). `.env.example` suma `STORAGE_CLEANUP_INTERVAL_MINUTES` (P5) y
`TEST_S3_ENDPOINT_URL` (pruebas contra MinIO); la API ahora lee las variables
`S3_*` del adaptador S3 (D63), que Docker Compose arma desde las de MinIO.

### 11.1 Endpoints

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `POST /api/v1/albums/{album_id}/photos` (multipart: `file`, `year`, `month`, `day?`) | Dueño o editor | 201 `PhotoResponse` |
| `GET /api/v1/albums/{album_id}/photos?cursor=` | Cualquier miembro | 200 `{"items": [PhotoResponse], "next_cursor"}` |
| `GET /api/v1/albums/{album_id}/photos/{photo_id}/file` | Cualquier miembro | 200 bytes (P1) |
| `GET /api/v1/albums/{album_id}/photos/{photo_id}/thumbnail` | Cualquier miembro | 200 bytes JPEG (P2) |
| `DELETE /api/v1/albums/{album_id}/photos/{photo_id}` | Quien la subió o el dueño (RN-54) | 204 |
| `PUT /api/v1/albums/{album_id}/cover` `{"photo_id"}` | Dueño | 200 `AlbumResponse` |
| `PUT /api/v1/albums/{album_id}/cover/upload` (multipart: `file`) | Dueño | 200 `AlbumResponse` (P3) |
| `DELETE /api/v1/albums/{album_id}/cover` | Dueño | 204 |
| `GET /api/v1/albums/{album_id}/cover` | Cualquier miembro | 200 bytes (foto o imagen subida) |

- `PhotoResponse`: `id`, `taken_on` (fecha), `day_known` (bool, RN-62),
  `width_px`, `height_px`, `uploaded_by` (`first_name`, `paternal_surname`,
  `username`, o `null` si la cuenta ya no existe), `created_at`. Nunca la
  clave del archivo.
- `AlbumResponse` y la lista de álbumes suman `cover`: `null`, `"photo"` o
  `"upload"`, y `cover_photo_id` cuando es una foto. La app pide los bytes a
  `GET …/cover`.
- Los archivos se entregan con su `Content-Type`, `Cache-Control: private,
  max-age=3600`, `X-Content-Type-Options: nosniff` y un `ETag` sacado del
  contenido; con `If-None-Match` igual responde 304 sin cuerpo.
- `next_cursor` es un texto opaco que la app devuelve tal cual en `cursor`.
  Lleva la fecha, el momento de subida y el id de la última foto, así que
  sigue sirviendo aunque esa foto se borre. Uno inventado: 400
  `invalid_cursor`.
- Si S3 no responde al subir o al entregar un archivo: 503
  `storage_unavailable` (se registra con su causa). La lista sale de la base
  y no depende de S3.
- `day_known` sale de `photo.taken_on_day_known` (RN-81).

### 11.2 Subir (D97)

1. El controller toma del archivo recibido como mucho 5 MB + 1 byte: si
   pasa de 5 MB, 413 (RN-38). FastAPI ya guardó la subida completa en un
   archivo temporal; el tope del cuerpo de la petición lo pondrá el proxy
   del despliegue [PENDIENTE].
2. `PhotoInspector` (Pillow) abre la imagen y da el tipo real, el ancho y el
   alto; si no es JPEG, PNG o WebP, 422. Un JPEG con varias imágenes dentro
   (MPO: modo retrato o Ultra HDR de algunos Android) cuenta como JPEG.
   Genera la miniatura.
3. Se revisa el permiso sin bloquear el álbum: la clave foránea de `photo`
   ya choca con el bloqueo de `DeleteAlbum`, así que no quedan fotos de un
   álbum borrado.
4. Se suben archivo y miniatura a S3 con claves nuevas
   (`albums/{album_id}/photos/{uuid}` y `…/{uuid}-thumb.jpg`) y **después**
   se inserta la fila y se confirma. Si falla la miniatura, se borra el
   original; si falla la base, se borran los dos; si eso también falla, los
   borra la limpieza (§11.4).
5. Portada subida: igual, pero solo se deshace lo que no se confirmó. Una
   vez confirmada, la imagen está en uso y nunca se borra aunque falle lo
   que viene después (armar la respuesta).

### 11.3 Borrar (D97)

- Foto: primero el rol (un lector recibe 403 sin buscar la foto, D93), luego
  la foto en ese álbum (404 si no está). Se borra la fila filtrando también
  por el álbum (la portada se suelta sola por
  `fk_album_cover_photo … SET NULL`), se confirma y **después** se borran
  los archivos. Un error de S3 se registra y no cambia la respuesta (204):
  lo recoge la limpieza.
- Álbum (A1): `DeleteAlbum` junta las claves de sus fotos y de la portada
  antes de borrar, confirma y luego las borra.
- Purga de cuentas (auth): no cambia; la cascada borra las filas y la
  limpieza borra los archivos (auth no conoce albums, D69).

### 11.4 Limpieza periódica (HU-21, P5)

- `CleanUpStorage` lista las claves bajo `albums/` con más de 1 hora y
  borra las que no están en `photo.file_key`, `photo.thumbnail_key` ni
  `album.cover_upload_key`. Va por páginas de 1000 (S3 lista así).
- Corre en la API cada `STORAGE_CLEANUP_INTERVAL_MINUTES` (0 la apaga),
  como la purga de cuentas, y a mano con
  `python -m app.modules.albums.frameworks.clean_up_storage`.

### 11.5 Capas

```
entities/photo.py               Photo, PhotoDate (mes y año obligatorios, día opcional, no futura)
entities/errors.py              UnsupportedPhotoTypeError, PhotoTooLargeError, PhotoNotFoundError
use_cases/photo_ports.py        PhotoGateway, PhotoStorage (put, get, delete, keys_older_than), PhotoInspector
use_cases/album_photos.py       UploadPhoto, ListPhotos, GetPhotoFile, DeletePhoto
use_cases/photo_access.py       find_photo y delete_files_quietly (fotos y portada)
use_cases/album_cover.py        SetCoverPhoto, UploadCover, RemoveCover, GetCover
use_cases/clean_up_storage.py   CleanUpStorage
adapters/gateways/photo_gateway.py   SqlPhotoGateway (PhotoRecord)
adapters/services/s3_photo_storage.py S3PhotoStorage (boto3), configurado solo por variables (D63)
adapters/services/pillow_photo_inspector.py PillowPhotoInspector
adapters/controllers/photo_controller.py, cover_controller.py, file_responses.py
adapters/presenters/photo_cursor.py  el cursor como texto opaco
frameworks/storage_cleanup.py   el almacenamiento desde la configuración y la tarea periódica
frameworks/clean_up_storage.py  el comando
```

- **Dependencias nuevas:** `boto3` (cliente S3 estándar y mantenido; D63 pide
  un adaptador S3 sin funciones propias de MinIO) y `Pillow` (P2). Las dos
  con versión fijada en `requirements.txt`.
- `boto3` es síncrono: los endpoints de fotos y portada son `def` (no
  `async def`), así FastAPI los corre en su grupo de hilos y no bloquean el
  bucle de eventos.

### 11.6 Pruebas

- Entidad: `PhotoDate` (sin día → día 1; mes 13, fecha futura → error).
- Casos de uso con dobles de `PhotoStorage` y `PhotoInspector`: permisos
  por rol (RN-05, RN-54), orden subir-archivo-y-después-fila, borrar
  archivos después de confirmar, error de S3 al borrar → 204 igual.
- `PillowPhotoInspector` con archivos reales pequeños: JPEG, PNG, WebP, un
  GIF y un texto renombrado a `.jpg` (422).
- `S3PhotoStorage` contra el MinIO del Docker (como Redis: `TEST_S3_BUCKET`
  propio, nunca el bucket de desarrollo).
- API: tres cuentas (dueño, editor, lector) y una ajena (RNF-02): subir,
  listar, ver archivo, borrar ajenas y portada; 413 y 422.
- `CleanUpStorage`: borra solo lo viejo y sin fila.

### 11.7 Riesgos

- **Espacio:** sin tope de fotos por álbum (P4). 10 personas por álbum y
  fotos de ~1 MB lo hacen manejable en el MVP; se revisa con el despliegue.
- **Memoria:** leer 5 MB por subida en la API está bien con pocos usuarios;
  Pillow se protege de "bombas de descompresión" con
  `Image.MAX_IMAGE_PIXELS`.
- **CI:** las pruebas de S3 necesitan MinIO en el job de pytest (hoy solo
  está en el de docker-compose).

## 12. A4b · Lugar de las fotos y editar la fecha

Requisitos: HU-22 a HU-25 y P1 a P5 (aprobados el 2026-12-17). **No cambia la `0001`**:
las columnas de lugar y `updated_at` ya están en `photo` (v1.8).
`.env.example` suma `GEOCODER_BASE_URL` y `GEOCODER_CONTACT`.

### 12.1 Endpoints

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `POST /api/v1/albums/{album_id}/photos` (multipart, suma `location_name?`, `latitude?`, `longitude?`) | Dueño o editor | 201 `PhotoResponse` |
| `PATCH /api/v1/albums/{album_id}/photos/{photo_id}` `{"year", "month", "day", "location"}` (todo opcional) | Quien la subió o el dueño (RN-83) | 200 `PhotoResponse` |
| `GET /api/v1/places?q=` | Con sesión | 200 `{"items": [PlaceResponse]}` (hasta 5) |
| `GET /api/v1/places/reverse?lat=&lon=` | Con sesión | 200 `PlaceResponse` o 404 `place_not_found` |

- `PhotoResponse` suma `location`: `null` o `{"name", "latitude",
  "longitude"}`. La lista de fotos lo trae sin otra consulta.
- `PlaceResponse`: `name` ("Machu Picchu"), `detail` ("Aguas Calientes,
  Cusco, Perú"), `latitude`, `longitude`. `name` sale de `name` de
  Nominatim o, si viene vacío, del primer tramo de `display_name`; `detail`,
  de `address` (localidad, región, país), sin calle ni código postal (P5).
- En el `PATCH`, `year`, `month` y `day` van juntos: si llega uno sin los
  otros, 422 `invalid_photo_date`. `"day": null` es "sin día" (RN-81).
  `"location": null` quita el lugar; no mandar `location` lo deja igual. El
  cuerpo vacío responde la foto sin cambios.
- En el multipart, los tres campos de lugar van juntos o ninguno (RN-84).
- Errores nuevos: 422 `invalid_location`, 404 `place_not_found`, 429
  `too_many_place_searches` (con `Retry-After`), 503
  `place_search_unavailable`.

### 12.2 Buscar (P1)

1. El controller valida `q` (2 a 100 caracteres después de `strip`) o
   `lat`/`lon` (rangos) y aplica el límite por cuenta con
   `check_rate_limit` (10 por minuto, clave `place_search:{user_id}`, como
   las invitaciones, D96).
2. `SearchPlaces` normaliza la búsqueda (minúsculas y espacios simples) y
   la busca en la caché (`PlaceCache`: Redis con 24 h, en memoria si Redis
   no está, D77). Si está, la devuelve sin llamar a Nominatim.
3. Si no, pide turno al tope global (`RedisRateLimiter` con 1 por segundo,
   clave `geocoder`). Si toca esperar menos de 2 s, espera; si es más, 503
   `place_search_unavailable`.
4. `NominatimGeocoder` llama a `{GEOCODER_BASE_URL}/search?q=…&format=jsonv2
   &addressdetails=1&limit=5&accept-language=es` (o `/reverse?lat=&lon=
   &format=jsonv2&zoom=18`) con `User-Agent: Memories/{versión}
   ({GEOCODER_CONTACT})` y 5 s de espera máxima. Con `urllib.request` de la
   librería estándar: es un `GET` simple y no hace falta una dependencia
   nueva. Los endpoints son `def` (síncronos), como los de fotos.
5. Se guarda en la caché y se responde. Un error de red, un 4xx o 5xx de
   Nominatim o una respuesta que no se entiende: 503, registrado con su
   causa (sin la búsqueda de la persona en el registro).

Sin `GEOCODER_CONTACT`, la API arranca igual, pero buscar responde 503 y se
registra el motivo una vez: sin contacto, Nominatim puede bloquear.

### 12.3 Editar (P4)

`UpdatePhoto` busca la foto con `find_photo` (A4a), revisa el permiso con
la misma regla que `DeletePhoto` (RN-83), arma la fecha con `PhotoDate` y
el lugar con `PhotoLocation`, y guarda con `SqlPhotoGateway.update`. El
trigger de D64 pone `updated_at`.

### 12.4 Capas

```
entities/photo.py               PhotoLocation (nombre 1 a 150, latitud, longitud, 6 decimales); Photo.location
entities/place.py               Place (name, detail, latitude, longitude)
entities/errors.py              InvalidLocationError, PlaceNotFoundError, PlaceSearchUnavailableError
use_cases/photo_ports.py        PhotoGateway.update
use_cases/place_ports.py        Geocoder (search, reverse), PlaceCache
use_cases/album_photos.py       UploadPhoto con lugar; UpdatePhoto
use_cases/search_places.py      SearchPlaces, ReversePlace (caché y tope global)
adapters/services/nominatim_geocoder.py NominatimGeocoder (urllib)
adapters/services/place_cache.py        RedisPlaceCache y InMemoryPlaceCache
adapters/controllers/place_controller.py /places y /places/reverse
adapters/controllers/photo_controller.py el PATCH y el lugar al subir
adapters/controllers/photo_requests.py  PhotoForm (multipart) y UpdatePhotoRequest
adapters/presenters/photo_responses.py  LocationResponse; place_responses.py
frameworks/places.py            PlaceServices: buscador, caché y tope, una vez al arrancar
```

`photo_access.py` gana `photo_to_change` (quien la subió o el dueño, RN-54 y
RN-83), que usan `DeletePhoto` y `UpdatePhoto`, para que la regla viva en un
solo lugar. En la entidad, `can_be_deleted_by` pasa a `can_be_changed_by`.

Ajustes al implementar (2026-12-17):

- El multipart de subir pasa a un modelo de formulario (`PhotoForm`) con el
  archivo, la fecha y el lugar: con un parámetro por campo eran 10 y el
  límite de Clean Code es 8. Los campos se llaman igual.
- El tope global (1 por segundo) es un turno en Redis (`RedisTurns`: `SET NX
  PX 1000` y, si está tomado, se espera lo que da `PTTL`). Una ventana fija
  dejaría salir dos consultas seguidas en el borde entre dos segundos. Sin
  Redis, la ventana deslizante en memoria de shared. `check_rate_limit`
  acepta el error a lanzar, para el código `too_many_place_searches`.
- La caché guarda la clave como HMAC con `SECRET_KEY` (lo que alguien buscó
  no queda legible en Redis ni se averigua probando textos) y también guarda
  "sin resultados". El punto del mapa se guarda redondeado a 4 decimales
  (unos 10 m).
- `/places` suelta la conexión de base (la tomó la autenticación) antes de
  esperar el turno y a Nominatim: si no, 15 búsquedas lentas dejarían a la
  API sin conexiones. `q` se mide sin los espacios de los bordes; mal
  formado da 422 antes de contar para el límite.
- `NominatimGeocoder` no sigue redirecciones ni usa los proxies del entorno,
  y descarta lugares con coordenadas fuera del mapa. La API crea un solo
  cliente de Redis para los contadores, el turno y la caché.
- `SqlPhotoGateway.update` cambia la fila por el ORM y no con `UPDATE`
  directo: así la sesión no se queda con la foto vieja y la respuesta trae
  el cambio.
- La base deja guardar un nombre sin coordenadas (solo `ck_photo_coordinates_pair`);
  los tres juntos los asegura `PhotoLocation` (RN-84). No se toca la `0001`.

### 12.5 Pruebas

- Entidad: `PhotoLocation` (a medias, fuera de rango, nombre vacío o largo,
  redondeo a 6 decimales).
- Casos de uso con dobles: `UpdatePhoto` por rol (dueño, editor con lo suyo
  y lo ajeno, lector, foto de cuenta eliminada); `SearchPlaces` con caché
  (la segunda búsqueda no llama al doble), tope global y error del doble →
  503.
- `NominatimGeocoder` con un servidor HTTP falso local (respuesta real
  guardada de Nominatim, error 500, JSON roto, tiempo agotado). **Las
  pruebas nunca llaman a Nominatim de verdad** (su política y el CI).
- API: subir con lugar, `PATCH` por rol (tres cuentas y una ajena, RNF-02),
  `places` sin sesión (401), 422, 429 por cuenta.

### 12.6 Riesgos

- **Política de Nominatim:** 1 consulta por segundo para todos los
  usuarios. Con la caché y el tope por cuenta alcanza en el MVP; con más
  uso hará falta otro servidor (`GEOCODER_BASE_URL` lo permite sin tocar
  el código). Va a "Pendientes para el lanzamiento".
- **Contacto:** `GEOCODER_CONTACT` no va al repo (cada uno el suyo en
  `.env`). El correo oficial es un pendiente.
- **Privacidad:** la búsqueda sale de la API, no del teléfono: Nominatim no
  ve a cada persona. Las teselas del mapa sí (P3, en la app).


## 13. A4d · Fecha flexible de las fotos

Requisitos: HU-26 a HU-29 y P1 a P5 (aprobados el 2026-12-17 con D102: el
año siempre va). **Cambia la `0001`** (modelo v1.9, D64): cada integrante
recrea su base local. No cambia `.env.example`.

### 13.1 Modelo (P1)

```sql
taken_on            date NOT NULL,  -- RN-85: 1 de enero (año) o día 1 (mes)
taken_on_precision  text NOT NULL,  -- 'year' | 'month' | 'day'
CONSTRAINT ck_photo_taken_on_precision
  CHECK (taken_on_precision IN ('year', 'month', 'day')),
CONSTRAINT ck_photo_taken_on_first_day
  CHECK (CASE taken_on_precision
           WHEN 'month' THEN extract(day FROM taken_on) = 1
           WHEN 'year'  THEN extract(month FROM taken_on) = 1
                             AND extract(day FROM taken_on) = 1
           ELSE true   -- un valor inválido lo rechaza ck_photo_taken_on_precision
         END)
```

Salen `taken_on_day_known` y `ck_photo_unknown_day_first`; los comentarios
de columna y el documento del modelo en Drive pasan a v1.9.

### 13.2 Entidad

`PhotoDate` pasa a `value: date` + `precision: DatePrecision` (`YEAR`,
`MONTH`, `DAY`). `PhotoDate.of(year, month, day, today)`: año entre 1900 y
el actual; mes solo con año; día solo con mes; nada en el futuro (el año o
el mes en curso valen). Errores: `InvalidPhotoDateError` (422).

### 13.3 API (P2, P4)

| Cambio | Antes | Ahora |
|---|---|---|
| `PhotoResponse` | `taken_on`, `day_known: bool` | `taken_on`, `date_precision: "year" \| "month" \| "day"` |
| `POST …/photos` (multipart) | `year` y `month` obligatorios | `year` obligatorio; `month` y `day` opcionales |
| `PATCH …/photos/{id}` | los tres juntos; `day` null = sin día | si llega alguno, la fecha son los tres (los que faltan, null); sin `year`, 422 `invalid_photo_date` |

El 422 `invalid_photo_date` no cambia de código ni de texto. En el
multipart, sin `year` el formulario no es válido: 422 `validation_error`. El orden y el
cursor de la lista no cambian (P3).

### 13.4 Quitar los datos de la cámara (P5)

`PillowPhotoInspector` ya abre cada imagen para el tipo, el tamaño y la
miniatura. Suma `clean(data) -> bytes`: aplica la orientación
(`ImageOps.exif_transpose`) y vuelve a guardar sin `exif` ni `xmp` (el
perfil de color `icc` se conserva para no cambiar los colores; JPEG con
`quality=95`; PNG y WebP sin pérdida se guardan sin pérdida, y un WebP con pérdida
como un JPEG). La paleta y la transparencia de un PNG se conservan. Si un
JPEG o WebP con pérdida limpio pasa de 5 MB baja a 90 y a 85; si aun así no
cabe, 413. Un PNG o WebP sin pérdida se guarda una vez: si Pillow lo
comprime peor que la herramienta original y pasa de 5 MB, también 413
(riesgo bajo: la app comprime antes de subir).
`UploadPhoto` y la portada subida guardan ese resultado y `size_bytes` es su
peso; el ancho y el alto no cambian (la orientación ya se contaba). El tipo y
el límite de 5 MB se revisan antes, sobre lo que mandó la persona.

### 13.5 Capas

| Capa | Cambia |
|---|---|
| Entidades | `PhotoDate`, `DatePrecision` |
| Casos de uso | `UploadPhoto` (fecha y archivo limpio), `UpdatePhoto` (P4), la portada subida (archivo limpio) |
| Gateways | `PhotoRecord` (columna nueva) y el mapeo de `SqlPhotoGateway` |
| Servicios | `PillowPhotoInspector.clean` |
| Controllers y presenters | `photo_requests.py` (multipart y `PATCH`) y `PhotoResponse` |
| Base | `0001` (v1.9) y `tests/db/test_constraints.py` |

### 13.6 Pruebas

- Entidad: los tres niveles, sin año, mes sin año, día sin mes, año
  futuro, año 1899, mes en curso.
- Base: los `CHECK` (valores y primer día por nivel).
- Gateway contra PostgreSQL: guarda y lee los tres niveles; el orden con
  "2024", "marzo de 2024" y "12 de marzo de 2024".
- API: subir con solo año y con mes y año; `PATCH` a cada nivel; 422 sin
  año y por mes sin año; permisos como A4b (RNF-02).
- Archivo limpio: un JPEG con EXIF de GPS y orientación sale sin EXIF,
  derecho y con el ancho y alto correctos; igual un PNG y un WebP; el
  perfil de color sigue.

### 13.7 Riesgos

- **Cambiar el contrato** (`day_known` sale): la app de `main` deja de
  leer la fecha hasta que se fusione el PR del frontend. Los dos PR se
  prueban juntos y se fusionan seguidos.
- **Recrear la base local** (`docker compose down -v`) borra las fotos y
  álbumes de prueba de cada uno; se avisa en el PR.
- **Volver a guardar el JPEG** cambia un poco el archivo y usa CPU al
  subir (fotos de hasta 5 MB, de a una). Si pesa, se mide y se revisa.

## 14. A4e · Orden de las fotos

Requisitos: HU-30 a HU-32 y P1 a P5 (D103, revisada por D104 el
2026-12-20). **Cambia la `0001`** (modelo v1.11, D64): cada integrante
recrea su base local. No cambia `.env.example`.

La primera versión (PR #49, D103) tenía cuatro modos que elegía el dueño.
D104 deja uno solo, el que se arma arrastrando; esta sección describe la
versión vigente.

### 14.1 Modelo (P1)

```sql
-- album
order_version  integer  NOT NULL DEFAULT 0,          -- D104: sube con cada orden guardado
CONSTRAINT ck_album_order_version CHECK (order_version >= 0),

-- photo
position     integer  NOT NULL,                     -- RN-88: 1 = la primera del álbum
CONSTRAINT ck_photo_position CHECK (position >= 1),
CONSTRAINT uq_photo_album_position UNIQUE (album_id, position)
  DEFERRABLE INITIALLY IMMEDIATE,  -- se revisa al final de cada sentencia: reescribir todas no choca
```

Se quitan `album.photo_order` y `ck_album_photo_order` (v1.10).
`uq_photo_album_position` también sirve para listar en orden. Los huecos que
deja borrar una foto no importan: solo cuenta el orden. El modelo v1.11 está
en Drive.

### 14.2 Entidades

- `Album.order_version` y `album.photos_arranged()`, que devuelve la copia
  con el contador + 1.
- `entities/photo_arrangement.py`: `check_arrangement(current, wanted)` revisa
  que no haya repetidas (`InvalidPhotoOrderError`, 422) y que sean exactamente
  las del álbum (`PhotoOrderOutdatedError`, 409).
  `can_arrange_photos(role)`: dueño y editor, igual (D104).

### 14.3 API

| Método y ruta | Quién | Cuerpo | Respuesta |
|---|---|---|---|
| `PUT /api/v1/albums/{id}/photos/order` | Dueño y editores | `{"photo_ids": [uuid, …]}` (1 a 5000) | 204 |
| `GET /api/v1/albums/{id}/photos` | Miembros | — | por `position`; 409 `photo_order_changed` si el cursor es de un orden anterior |

`PATCH /api/v1/albums/{id}` y `AlbumResponse` ya no tienen `photo_order`
(D104): el cliente se regenera. Errores: `invalid_photo_order` (422),
`photo_order_outdated` (409), `photo_order_changed` (409). Los de siempre:
403 `album_permission_denied` (D93), 404 a quien no es miembro (D60).

### 14.4 Casos de uso y gateway

- `ArrangePhotos` (`use_cases/arrange_photos.py`): bloquea el álbum
  (`for_update`), revisa `can_arrange_photos`, lee los ids, valida con
  `check_arrangement`, reescribe `position` 1..N con un solo
  `UPDATE … FROM unnest(ids) WITH ORDINALITY` (un parámetro, no miles) y
  guarda el álbum con `photos_arranged()`. Todo en la misma transacción.
  Guardar el álbum también cambia su `updated_at` (trigger); hoy nadie lo
  usa para ordenar ni lo muestra.
- `UploadPhoto`: después de guardar en S3 bloquea el álbum, revisa otra vez
  el permiso y `SqlPhotoGateway.add` pone `position = max + 1` (P5). El
  bloqueo no dura lo que tarda la subida.
- `SqlAlbumGateway.find_for_user` con `for_update` bloquea el álbum en una
  sentencia y lee el rol en otra: si esperó a que el dueño sacara a alguien,
  ya ve el cambio.
- `DeletePhoto`: también bloquea primero el álbum. Borrar la foto de portada
  cambia el álbum; en el orden contrario se bloquearía con `ArrangePhotos`.
- `ListPhotos`: si el cursor trae otro `order_version`, 409
  `photo_order_changed`; si no, pide al gateway la página siguiente.
- `SqlPhotoGateway.list_of(album_id, limit, after)`: `ORDER BY position`,
  `WHERE position > cursor.position`. `PhotoCursor(order_version,
  position)` y `photo_cursor.py` los codifica (P3). `PhotoView` trae
  `position`.

### 14.5 Capas

| Capa | Cambia |
|---|---|
| Entidades | `Album` (`order_version`, sin `PhotoOrder`), `photo_arrangement.py` y sus errores |
| Casos de uso | `ArrangePhotos`, `UploadPhoto`, `DeletePhoto`, `UpdateAlbum` (sin `photo_order`), `ListPhotos` |
| Gateways | `AlbumRecord`, `PhotoRecord`, `SqlPhotoGateway` (orden, posiciones, bloqueo) |
| Controllers y presenters | `photo_controller.py`, `requests.py`, `AlbumResponse`, `photo_cursor.py` |
| Base | `0001` (v1.11) y `tests/db/test_constraints.py` |

### 14.6 Pruebas

- Entidad: `can_arrange_photos` por rol; repetidas, faltantes y de más;
  `photos_arranged` suma 1.
- Base: `CHECK` de `order_version` y de la posición, posición repetida,
  reescribir todas en una sentencia sin error.
- Gateway contra PostgreSQL: el orden de llegada con cursor; una subida va
  al final; dos subidas a la vez no repiten posición.
- API por rol (RNF-02): dueño y editor ordenan igual; lector 403; otra
  cuenta 404; 409 si cambiaron las fotos; 409 `photo_order_changed` con un
  cursor de antes de guardar; 422 con repetidas; el `PATCH` ignora
  `photo_order`.

### 14.7 Riesgos

- **Cambiar la `0001`**: recrear la base borra los datos locales; se avisa
  en el PR.
- **Álbumes muy grandes**: guardar manda la lista entera (5000 ids son unos
  190 KB). Sin tope de fotos (D98), un álbum enorme no se podría ordenar;
  se revisa si pasa.
- **Dos personas ordenando a la vez**: gana la última que guarda; la otra
  solo recibe 409 si cambiaron las fotos, no si cambió el orden. Aceptable
  para el MVP: el orden es fácil de rehacer y no se pierden fotos.
- **Borrado definitivo de una cuenta a la vez que alguien ordena**: las dos
  tocan las mismas fotos y PostgreSQL puede cancelar una. No se pierde nada: el
  borrado se reintenta en la vuelta siguiente; quien ordena ve un error y vuelve
  a guardar.
- `photo.updated_at` también cambia al mover una foto. Hoy nadie lo usa.

## 15. A5 · Descripciones (RF-10)

Requisitos: HU-35 a HU-39 (requirements A5). El modelo no cambia (tabla
`description` de la `0001`).

### 15.1 Contrato de la API

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/albums/{id}/descriptions?cursor=` | Miembros | 200 `{items: [Description], next_cursor}`, solo sueltas, de la más reciente a la más antigua, de a 30 |
| `POST /api/v1/albums/{id}/descriptions` `{text}` | Dueño y editores | 201 `Description` suelta |
| `PUT /api/v1/albums/{id}/photos/{photo_id}/description` `{text}` | Quien subió la foto o el dueño (P2) | 200 `Description`, crea o reemplaza |
| `PATCH /api/v1/albums/{id}/descriptions/{description_id}` `{text}` | Su autor (P1) | 200 `Description` |
| `DELETE /api/v1/albums/{id}/descriptions/{description_id}` | Su autor o el dueño | 204 |

- `Description`: `{id, photo_id, text, written_by: DescriptionAuthor | null,
  created_at, updated_at, can_change, can_delete}`.
  - `can_change` y `can_delete` los calcula la API, como `removable` en las
    etiquetas. La app solo los usa para mostrar u ocultar botones; quien
    decide es la API.
  - En un texto suelto, `can_change` dice si eres su autor (RN-90). En el de
    una foto, si puedes ponerle otro con `PUT` (RN-91): la app escribe el
    texto de una foto siempre con `PUT`.
- `Photo` suma `description: Description | null` (P5). `Album` suma
  `standalone_description_count` (P4).
- **Errores:**
  - 404 `not_found` si no es miembro, si la descripción o la foto no son de
    ese álbum, o si ya no existen (D60).
  - 403 `album_permission_denied` si es miembro pero no tiene permiso (D93).
  - 422 si el texto, sin los espacios de los bordes, está vacío o pasa de
    2000 caracteres (RN-36).
- Una descripción de una foto se borra con el mismo `DELETE` por id.

### 15.2 Capas

- `entities/description.py`:
  - la entidad `Description`, con `write()` (suelta, o de una foto con
    `photo_id`) y `corrected()`;
  - las reglas `can_be_changed_by` (su autor, si sigue siendo dueño o
    editor, RN-90), `can_be_deleted_by` (autor o dueño; sin autor, solo el
    dueño) y `can_write_photo_text` (RN-91);
  - `description_text()`: sin los espacios de los bordes y de 1 a 2000
    caracteres (`invalid_description`).
- `use_cases/`: un interactor por archivo, con el puerto
  `DescriptionGateway` en `description_ports.py` y lo común (permisos para
  mostrar, 404) en `description_access.py`:
  - `write_description.py`
  - corregir, borrar y el `PUT` de la foto bloquean el álbum, así el autor
    que se revisa es el que queda guardado (RN-90, RN-91);
  - `list_descriptions.py`
  - `set_photo_description.py`
  - `change_description.py`
  - `delete_description.py`
- `adapters/gateways/description_gateway.py` (SQLAlchemy) y
  `description_rows.py` (la consulta con el autor, que usa también el de
  fotos):
  - el `PUT` hace un upsert por `uq_description_photo`
    (`ON CONFLICT (photo_id) DO UPDATE`), así dos pedidos a la vez no dan
    500;
  - el JOIN que trae la descripción con las fotos va en el gateway de fotos,
    con otro alias de `app_user` para el autor del texto;
  - la lista sigue `ix_description_album` (album_id, created_at) y desempata
    por id; el cursor lleva la fecha y el id del último.
- `adapters/controllers/description_controller.py` (como los demás
  controllers) y sus esquemas en `presenters/description_*.py`.
- `GetAlbum`, `UpdateAlbum` y `CoverChanger` arman el álbum con
  `album_detail()`, que suma el conteo (P4).

### 15.3 Pruebas

- **Entidades:** el largo, los espacios de los bordes y los permisos por rol,
  autor y cuenta eliminada.
- **Por HTTP, cada rol** (ana dueña, luis editor, maria lectora, pedro de
  afuera, RNF-02):
  - escribir, ver, cambiar y borrar;
  - la foto ajena (P2);
  - el 404 a pedro en cada ruta;
  - una descripción de otro álbum con el id correcto da 404.
- Borrar la foto borra su descripción (RN-64). Borrar el álbum las borra
  todas.
- La lista de fotos trae `description` y no hace una consulta por foto (se
  cuentan las consultas, como en A4a).

### 15.4 Riesgos

- **Un texto largo en cada foto engorda la lista de fotos:** hasta 30 × 2000
  caracteres, unos 60 KB por página. Se acepta; si molesta, la lista podría
  mandar solo si la foto tiene texto.
- **RN-58 no se cumple hasta que existan los recuerdos:** cuando llegue
  RF-08, `memory_item` ya tiene `ON DELETE SET NULL` hacia `description`. No
  hay que hacer nada ahora.

## 16. A5b · Orden de los textos sueltos (RN-94, D109)

Igual que el orden de las fotos (§14), con su propia versión: ordenar los
textos no invalida los cursores de las fotos ni al revés.

**Modelo v1.12 (`0001`).** `description.position integer` con
`ck_description_position` (≥ 1), `ck_description_standalone_position`
(`(photo_id IS NULL) = (position IS NOT NULL)`) y
`uq_description_album_position UNIQUE (album_id, position) DEFERRABLE
INITIALLY IMMEDIATE`, que también sirve a la FK `album_id`; se quita
`ix_description_album`. `album.text_order_version integer NOT NULL DEFAULT 0`
con `ck_album_text_order_version` (≥ 0).

**Capas.**
- Entidades: `Album.text_order_version` y `texts_arranged()`;
  `check_text_arrangement` en `photo_arrangement.py` (misma revisión que las
  fotos, con `InvalidTextOrderError` 422 y `TextOrderOutdatedError` 409);
  `TextOrderChangedError` 409 para el cursor viejo.
- Puertos: `DescriptionView.position`; `DescriptionCursor(order_version,
  position)`; `DescriptionGateway.standalone_ids` y `arrange`.
- Casos de uso: `ArrangeTexts` (álbum `FOR UPDATE`, dueño y editores, lista
  completa, sube la versión); `WriteDescription` bloquea el álbum para tomar
  el último lugar; `ListDescriptions` rechaza un cursor de otra versión.
- Gateway: `add` pone `max(position) + 1` a los sueltos; `list_standalone`
  por `position`; `arrange` con un solo `UPDATE … FROM unnest(…) WITH
  ORDINALITY`, como las fotos.
- API: `PUT /api/v1/albums/{id}/descriptions/order` con `{"description_ids":
  [...]}` (1 a 5000), 204. El cursor de la lista pasa a ser
  `versión|posición` en base64; uno de antes da 400 `invalid_cursor`.

**Pruebas.** Restricciones contra PostgreSQL (lugar solo en los sueltos,
intercambio en una sentencia, versión ≥ 0); gateway (orden de escritura,
`arrange`, otro álbum); casos de uso con dobles (rol, 409/422, nuevo al
final con el álbum bloqueado, cursor viejo); API por rol (RNF-02).
