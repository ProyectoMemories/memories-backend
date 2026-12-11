# Spec: albums — Diseño

Fase: Arquitectura. Clean Architecture por módulo (D69) y las reglas de
CLAUDE.md §7. Este diseño cubre **A1**; A2 a A5 se diseñan al llegar a cada
una.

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
