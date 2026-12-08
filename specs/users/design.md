# Spec: users — Diseño

Fase: Arquitectura e Implementación. Clean Architecture por módulo (D69) y las
reglas de CLAUDE.md §7.

## 1. Decisiones que este diseño necesita (por registrar en el 01)

| # | Decisión | Por qué |
|---|---|---|
| D81 | El módulo `users` es dueño de los datos del perfil en `app_user` (nombres y fecha de nacimiento; luego, editarlos). `auth` sigue siendo dueño de las credenciales, el estado de la cuenta y las sesiones. Cada módulo lee la tabla con su propio gateway y nunca importa las entidades, gateways ni modelos ORM del otro (CLAUDE.md §7). | Frontera clara para editar el perfil (con la fecha fija) sin que `auth` crezca con cosas de perfil. Aprobado por Victor el 2026-11-27 (opción A). |
| D82 | `GET /users/me` y el nombre en la app se hacen antes de F7 del frontend de auth. Excepción a D78, que ponía `users` después de F7. | Con varias cuentas de prueba no se sabe con cuál se entró; es corto y se ve en cada pantalla. Aprobado por Victor el 2026-11-27. |

| D83 | U2 "editar mi perfil": el nombre y los apellidos se cambian con `PATCH /users/me` (`users`); el nombre de usuario, con `PATCH /auth/username` (`auth`, porque es credencial: D81). El correo y la fecha de nacimiento (RN-71) no se cambian en U2. | Respeta la frontera de D81 y RN-09 (el usuario se puede cambiar) sin meter la verificación de un correo nuevo. Aprobado por Victor el 2026-11-29. |

Regla del 05: RN-71, "Después del registro, la fecha de nacimiento no se puede
cambiar desde la app" (registrada el 2026-11-29, D81).

## 2. Contrato de la API

`GET /api/v1/users/me` · seguridad `HTTPBearer` (token de acceso)

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 200 | Sesión válida | `ProfileResponse` |
| 401 | Sin token, token vencido, inválido o de una sesión cerrada | `{code, message}`: `not_authenticated` o `access_token_expired` |

```json
{
  "id": "0192f0c4-…",
  "username": "victor.vergara",
  "email": "victor@ejemplo.pe",
  "first_name": "Victor",
  "paternal_surname": "Vergara",
  "maternal_surname": null,
  "is_superuser": false
}
```

- Solo lee el perfil de quien hace la petición: el id sale del token
  (`CurrentUser` de `auth`), nunca de la URL ni del cuerpo. Así no hay forma de
  pedir el de otra cuenta (RNF-02).
- No devuelve `birth_date`, `password_hash` ni `status`. Desde U5b devuelve
  `is_superuser` (§9.3).
- Si la cuenta desapareció entre la autenticación y la lectura (carrera con una
  eliminación), responde 401 `not_authenticated`, como si la sesión ya no
  valiera.

## 3. Capas (estructura de CLAUDE.md §5)

```
app/modules/users/
├── entities/profile.py            Profile: datos que muestra el perfil (Python puro)
├── use_cases/
│   ├── ports.py                   ProfileGateway (Protocol): get(user_id) -> Profile | None
│   └── get_my_profile.py          GetMyProfile.execute(user_id) -> Profile
├── adapters/
│   ├── controllers/
│   │   ├── dependencies.py        UsersUseCases (Protocol) y UseCases, como en auth
│   │   └── router.py              GET /api/v1/users/me con CurrentUser de auth
│   ├── presenters/
│   │   ├── responses.py           ProfileResponse (Pydantic)
│   │   └── profile_presenter.py   Profile → ProfileResponse
│   └── gateways/
│       ├── orm_models.py          ProfileRecord: solo las columnas del perfil
│       └── profile_gateway.py     SqlProfileGateway
└── frameworks/composition.py      UsersModule.use_cases(session)
```

- **Cómo lee `app_user` sin tocar `auth`:** `ProfileRecord` mapea solo `id`,
  `username`, `email`, `first_name`, `paternal_surname` y `maternal_surname`,
  en su propio `DeclarativeBase` (otra `MetaData`). Si usara el `Base` de
  `shared`, SQLAlchemy se quejaría de dos clases para la misma tabla. Las
  migraciones no cambian: se escriben a mano (CLAUDE.md §8) y la tabla ya
  existe.
- **Entre módulos:** `users` solo importa de `auth` la dependencia
  `CurrentUser` (`auth.adapters.controllers.dependencies`), como permite
  CLAUDE.md §7. `CurrentUser` ya comprueba la firma, el vencimiento, la sesión
  y que la cuenta siga activa.
- **Composición:** `main.open_request_scope` deja `request.state.users =
  users_module.use_cases(session)`, con la misma sesión de base de la
  petición; `create_app` monta el router de `users`.
- **import-linter** (`pyproject.toml`): contratos nuevos para `users`, iguales
  a los de `auth` (capas, entidades puras, casos de uso sin HTTP ni SQL,
  adaptadores sin `frameworks/`), y tres de frontera:
  - "users solo usa CurrentUser de auth": prohíbe todo `app.modules.auth`,
    salvo un único import permitido, `users.adapters.controllers.router →
    auth.adapters.controllers.dependencies`. Qué se importa de ahí (solo
    `CurrentUser`) se revisa en el PR, porque import-linter no ve los nombres.
  - "Las reglas de users no conocen auth": `users.entities` y
    `users.use_cases` no importan nada de `auth`, ni siquiera indirectamente.
  - "auth no depende de users".

## 4. Pruebas (con `backend-design:testing-with-discernment`)

- Interactor con un doble del gateway: devuelve el perfil; si no existe,
  `ProfileNotFoundError` (de `users/use_cases/errors.py`, código
  `not_authenticated`). No se reutiliza el error de `auth` porque las reglas
  de `users` no importan `auth` (contrato "Las reglas de users no conocen auth").
- Gateway contra PostgreSQL real
  (`tests/modules/users/adapters/gateways/`): lee las columnas del perfil y
  `maternal_surname` vacío como `None`.
- API (`TestClient`):
  - sin token → 401 `not_authenticated`;
  - token inválido → 401 `not_authenticated`; token vencido → 401
    `access_token_expired`;
  - token de una sesión cerrada → 401;
  - con sesión → 200 con los datos propios y sin `birth_date` ni `status`;
  - **dos cuentas: cada una recibe solo lo suyo** (RNF-02, obligatoria).
- `lint-imports` en verde con los contratos nuevos (prueba de que la frontera
  se respeta).

## 5. Riesgos

- **Dos mapeos de `app_user`** (`auth` y `users`): si cambia una columna del
  perfil, hay que tocar los dos. Es el costo de la frontera; las columnas del
  perfil cambian poco y la `0001` es la fuente de verdad.
- **Escrituras con los dos mapeos** (llega con "editar perfil"): `Authenticate`
  deja `UserRecord` cargado en la sesión de la petición y la sesión no expira
  al confirmar. Reglas para esa entrega:
  - en `ProfileRecord`, `username` y `email` son de solo lectura: son
    credenciales y solo las escribe `auth`;
  - un caso de uso no escribe la misma fila con las dos clases a la vez.
  Hoy no hay riesgo: `users` solo lee, y las dos clases tienen claves distintas
  en el identity map, así que el flush no escribe nada de `users`.
- **Un módulo nuevo sin contratos de import-linter** permitiría saltarse la
  frontera sin que el CI avise: los contratos van en la primera tarea.
- **Guía del backend en Drive:** se actualiza en el mismo PR (endpoint nuevo y
  cómo probarlo).

## 6. U2 · Editar mi perfil (D83)

### 6.1 Contrato

`PATCH /api/v1/users/me` · `HTTPBearer` · módulo `users`

```json
{"first_name": "Víctor", "paternal_surname": "Vergara", "maternal_surname": null}
```

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 200 | Guardado (o cuerpo vacío: nada que cambiar) | `ProfileResponse` actualizado |
| 401 | Sin token, vencido o de una sesión cerrada | `not_authenticated` o `access_token_expired` |
| 422 | Nombre o apellido paterno `null`, vacío o de más de 100; cualquier campo que no sea uno de los tres (`birth_date`, `username`, `email`…) | Error de validación con el campo |

- Los tres campos son opcionales: el que no llega no cambia. Para eso el caso
  de uso recibe un valor "sin cambio" distinto de `null`, porque `null` en
  `maternal_surname` significa "quitarlo".
- `extra="forbid"`: así `birth_date` se rechaza (RN-71) y no se guarda nada.
- El tipo `Name` (recorta espacios, de 1 a 100) pasa de
  `auth/adapters/controllers/requests.py` a `shared/adapters/request_fields.py`
  para que `auth` y `users` validen igual sin que `users` importe `auth`.

`PATCH /api/v1/auth/username` · `HTTPBearer` · módulo `auth`

```json
{"username": "victor.vh"}
```

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 204 | Guardado (también si es el mismo, o el mismo con otras mayúsculas) | — |
| 401 | Sin sesión | `not_authenticated` o `access_token_expired` |
| 409 | Lo usa otra cuenta (sin importar mayúsculas) | `username_taken` |
| 422 | No cumple RN-10 | El mismo error de campo que en el registro |
| 429 | Más de los intentos permitidos por minuto (`limit_by_ip("username_change")`) | `too_many_requests` con `Retry-After` |

- Responde 204 sin cuerpo: `auth` no conoce `Profile`. La app vuelve a pedir
  `GET /users/me`.
- La sesión sigue abierta: el token lleva el id, no el usuario.

### 6.2 Capas

`users`:

- `entities/profile.py`: `Profile.rename(first_name, paternal_surname,
  maternal_surname) -> Profile` devuelve una copia (la entidad es inmutable).
- `use_cases/update_my_profile.py`: `UpdateMyProfile(profiles, unit_of_work)`.
  `execute(user_id, ProfileChanges) -> Profile`: lee con bloqueo, aplica solo
  lo que llegó, guarda y confirma. Si la cuenta no existe,
  `ProfileNotFoundError` (401), como en U1.
- `use_cases/ports.py`: `ProfileGateway` suma `get_for_update(user_id)` y
  `save(profile)`.
- `adapters/gateways/profile_gateway.py`: `save` escribe solo `first_name`,
  `paternal_surname` y `maternal_surname`. `username` y `email` siguen de solo
  lectura en `ProfileRecord` (§5).
- `adapters/controllers/requests.py` (nuevo): `UpdateProfileRequest`.
  `router.py`: `PATCH /me`.
- `frameworks/composition.py`: la fábrica arma `UpdateMyProfile` con
  `SqlUnitOfWork` de `shared`.

`auth`:

- `entities/user.py`: `User.change_username(username)`.
- `use_cases/change_username.py`: `ChangeUsername(users, unit_of_work)`. Lee
  con bloqueo, cambia, guarda y confirma.
- `adapters/gateways/mappers.py`: `copy_user_changes` copia también
  `username`.
- `adapters/gateways/user_gateway.py`: `save` hace `flush()` y convierte la
  restricción `uq_app_user_username_ci` en `UsernameTakenError`, igual que
  `add`. Hoy `save` no lo necesita porque no cambia columnas únicas.
- `adapters/controllers/requests.py`: `ChangeUsernameRequest` con el mismo
  `Username` del registro. Endpoint en un controller nuevo
  `account_controller.py` montado en `router.py`.

### 6.3 Pruebas

- Entidad: `rename` cambia solo lo dado y no muta el original;
  `change_username`.
- Interactores con dobles: solo cambia lo que llegó; `null` quita el apellido
  materno; cuenta inexistente → 401; un solo `commit`. `ChangeUsername`:
  conflicto → `UsernameTakenError` y sin `commit`.
- Gateways contra PostgreSQL: `ProfileGateway.save` no toca `username`,
  `email` ni `birth_date`; `SqlUserGateway.save` con un usuario tomado (otras
  mayúsculas) → `UsernameTakenError`; cambiar solo las mayúsculas del propio
  no choca.
- API:
  - `PATCH /users/me` 200 y `GET /users/me` muestra lo nuevo; solo un campo;
    `maternal_surname: null`; `first_name` vacío o `null` → 422;
    **`birth_date` → 422 y la fecha sigue igual en la base (RN-71)**;
    `username` o `email` en el cuerpo → 422; sin token → 401.
  - **Dos cuentas: A edita lo suyo y B sigue igual** (RNF-02, obligatoria),
    en los dos endpoints.
  - `PATCH /auth/username`: 204 y el login funciona con el nuevo y no con el
    viejo; tomado por otra cuenta → 409; RN-10 → 422; mismo usuario con otras
    mayúsculas → 204; la sesión sigue sirviendo; límite → 429.
- `lint-imports` sigue en verde (users no importa auth, salvo `CurrentUser`).

### 6.4 Riesgos

- **Dos mapeos de `app_user` escribiendo** (§5): `users` escribe solo los
  nombres con `ProfileRecord` y `auth` escribe el usuario con `UserRecord`;
  ningún caso de uso escribe la misma fila con las dos clases. `Authenticate`
  deja `UserRecord` cargado al editar el perfil, pero sin cambios, así que el
  flush no lo escribe.
- **Listar usuarios existentes con el 409**: el registro ya lo permite; aquí
  además hace falta sesión y hay límite de intentos.
- **Usuario cambiado y enlaces viejos**: los enlaces de verificación y de
  contraseña usan el id, no el usuario; siguen valiendo.
- **Guía del backend en Drive y README**: se actualizan en el mismo PR.

## 7. U3 · Desactivar mi cuenta (RF-25, RN-68)

### 7.1 Contrato

`POST /api/v1/auth/account/deactivate` · `HTTPBearer` · módulo `auth`

```json
{"current_password": "…"}
```

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 204 | Desactivada; todas las sesiones cerradas | — (en web borra la cookie de renovación) |
| 401 | Sin token, vencido o de una sesión cerrada | `not_authenticated` o `access_token_expired` |
| 422 | Contraseña actual incorrecta; vacía, error de formato del campo | `current_password_incorrect` o `validation_error` |
| 429 | Más de los intentos permitidos por minuto (`limit_by_ip("account_deactivate")`) | `too_many_requests` con `Retry-After` |

- **Por qué en `auth` y no en `users`:** el estado de la cuenta decide si se puede entrar (RN-12, RN-17) y desactivar cierra las sesiones (RN-67), que son de `auth`. Es la misma razón por la que el usuario es de `auth` (D81). `users` sigue siendo dueño del perfil.
- **Se pide la contraseña actual:** decidido por Victor el 2026-12-07 (D87). Así alguien con el teléfono desbloqueado no puede desactivar la cuenta de otro. Igual es reversible: iniciar sesión la reactiva.
- **422 y no 401 con la contraseña mal:** como en "Cambiar contraseña", la app trata un 401 como sesión perdida.
- **Sin cambios en la base:** el estado `deactivated` ya está en `account_status` (RN-12) y la migración `0001` no cambia. No hace falta guardar la fecha: RN-68 no pide plazo.

### 7.2 Capas (`auth`)

- `entities/user.py`: `User.deactivate()`. Solo una cuenta activa se desactiva; si no, `AccountNotActiveError` (guarda de la entidad). La reactivación ya existe en `admit_login` (RN-68).
- Doble toque: dos peticiones pueden pasar `Authenticate` antes de que la primera confirme. La segunda espera el bloqueo de `get_for_update`, encuentra la cuenta desactivada y responde **401**, como una sesión cerrada, que es lo que la app ya maneja.
- `use_cases/password_check.py` (nuevo): `ensure_current_password(hasher, user, password)` lanza `CurrentPasswordIncorrectError`. Lo usan "Cambiar contraseña" y "Desactivar": es el bloque repetido que señaló la revisión de Clean Code (DRY, CLAUDE.md §7). "Cambiar contraseña" no cambia de comportamiento.
- `use_cases/deactivate_account.py`: `DeactivateAccount(users, sessions, unit_of_work, hasher, clock)`. Lee con bloqueo, revisa la contraseña, desactiva, guarda, cierra todas las sesiones (`revoke_all`) y confirma.
- `adapters/controllers/account_controller.py`: `POST /account/deactivate`, con `DeactivateAccountRequest` (`current_password`, `extra="forbid"`) y `delete_refresh_cookie` en la respuesta, como el logout.
- `frameworks/use_case_factory.py` y `dependencies.py`: `deactivate_account()`.

### 7.3 Pruebas

- **Entidad:** `deactivate()` deja la cuenta desactivada; `admit_login` la reactiva (ya probado).
- **Interactor, con dobles:**
  - contraseña correcta: desactiva, cierra todas las sesiones y confirma;
  - contraseña incorrecta: no cambia nada ni confirma;
  - cuenta inexistente: 401.
- **API, contra PostgreSQL:**
  - 204, y después el token de acceso y el de renovación dan 401;
  - el login la reactiva y se puede usar la app;
  - contraseña incorrecta → 422 y la cuenta sigue activa;
  - sin token → 401; límite → 429;
  - **dos cuentas:** desactivar A no toca las sesiones de B (RNF-02);
  - registrarse con el usuario o el correo de una cuenta desactivada → 409.
- "Cambiar contraseña" sigue en verde con `ensure_current_password`.

### 7.4 Riesgos

- **Sesiones abiertas en otros dispositivos:** `revoke_all` las cierra y `Authenticate` ya exige una cuenta activa, así que un token de acceso de antes deja de servir en la siguiente petición.
- **Web:** la cookie de renovación se borra en la respuesta. Si quedara en otro navegador, `/refresh` da 401 porque la sesión está revocada.
- **Contenido en álbumes ajenos (RN-68):** hoy no hay álbumes. Cuando llegue `albums`, sus consultas no deben filtrar por el estado del autor.
- **Guía del backend en Drive y README:** se actualizan en el mismo PR.

## 8. U4 · Eliminar mi cuenta (RF-26, RN-14, RN-15, D88)

### 8.1 Contrato

`POST /api/v1/auth/account/delete` · `HTTPBearer` · módulo `auth`

```json
{"current_password": "…"}
```

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 204 | Pendiente de eliminación; todas las sesiones cerradas | — (en web borra la cookie de renovación) |
| 401 | Sin token, vencido o de una sesión cerrada (también el doble toque) | `not_authenticated` o `access_token_expired` |
| 422 | Contraseña actual incorrecta; vacía, error de formato | `current_password_incorrect` o `validation_error` |
| 429 | Más de los intentos permitidos por minuto (`limit_by_ip("account_delete")`) | `too_many_requests` con `Retry-After` |

- **Igual que desactivar (D87), por las mismas razones:** se pide la contraseña actual, va en `auth` y cierra todas las sesiones. Queda como D88 en el 01.
- **Sin cambios en la base:** `pending_deletion`, `deletion_requested_at` y `ck_app_user_deletion` ya están en la `0001`. También el índice `ix_app_user_pending_deletion`, pensado para la purga.
- **Arrepentirse:** iniciar sesión dentro de los 30 días cancela la eliminación (`User.admit_login`, ya existe). Pasados los 30 días, el login responde como a una cuenta inexistente (`DeletionPeriodOverError`, ya existe).

### 8.2 La purga

- **Caso de uso:** `use_cases/purge_deleted_accounts.py`: `PurgeDeletedAccounts(users, unit_of_work, clock).execute() -> int` borra las cuentas pendientes con `deletion_requested_at` de hace 30 días o más (`DELETION_GRACE_PERIOD`, RN-14) y devuelve cuántas.
- **Gateway:** `UserGateway.delete_pending_deletion_before(cutoff) -> int` hace un solo `DELETE` filtrado por estado y fecha, que usa el índice parcial.
- **Lo demás lo hace la base,** con las claves foráneas de la `0001`:
  - se borran las sesiones, los consentimientos y las membresías;
  - se borran los álbumes de los que era dueño, con todo su contenido (RN-14, RN-26);
  - en álbumes ajenos, sus fotos, textos y recuerdos se quedan con el autor en `NULL`, que la app mostrará como "usuario eliminado" (RN-15).
- **Purga automática [DECIDIDO, D89]:** la API, mientras corre, revisa cada `ACCOUNT_PURGE_INTERVAL_MINUTES` (60 por defecto; 0 la apaga, como en las pruebas) y corre `PurgeDeletedAccounts`. Es una tarea en segundo plano del propio proceso (`asyncio`), sin dependencias nuevas.
  - Se eligió esto y no una tarea programada por cuenta a 30 días, que necesitaría una cola y un worker, cancelar la tarea si la persona se arrepiente, y se perdería si el servidor está apagado ese día.
  - Una revisión periódica se pone al día sola al volver a arrancar.
  - Si hay varios procesos de la API, el `DELETE` es idempotente: dos a la vez no hacen daño.
- **Cómo se corre a mano:** con un comando, `docker compose exec api python -m app.modules.auth.frameworks.purge_accounts` (`frameworks/purge_accounts.py`). Arma el caso de uso con `Settings` y la base, lo corre una vez y escribe en el log cuántas cuentas borró, sin datos de nadie.
- Con la purga automática no hace falta programar nada fuera de la API, así que no se crea nada de despliegue (CLAUDE.md §14).

### 8.3 Capas (`auth`)

- `entities/user.py`: `User.request_deletion(now)` pasa la cuenta a pendiente y guarda la fecha. Solo funciona sobre una cuenta activa; si no, `AccountNotActiveError`.
- `use_cases/delete_account.py`: `DeleteAccount(users, sessions, unit_of_work, hasher, clock)`. Igual que `DeactivateAccount`: lee con bloqueo; si la cuenta ya no está activa responde 401 (doble toque); revisa la contraseña (`ensure_current_password`), pide la eliminación, guarda, cierra todas las sesiones y confirma.
- `adapters/controllers/account_controller.py`: `POST /account/delete` con `CurrentPasswordRequest` (el mismo cuerpo que desactivar), el límite de intentos y `delete_refresh_cookie`.
- `adapters/gateways/user_gateway.py`: `delete_pending_deletion_before`.
- `frameworks/use_case_factory.py` y `dependencies.py`: `delete_account()`.
- `frameworks/account_purge.py`: `purge_once` (una corrida con su propia sesión; solo registra el número) y `purge_periodically` (al arrancar y cada intervalo; un fallo se registra y se reintenta). `frameworks/purge_accounts.py`: el comando. `app/main.py`: el *lifespan* que arranca y cancela la tarea, y el log INFO de `app.*`, para que `docker compose logs api` muestre cada corrida.

### 8.4 Pruebas

- **Entidad:** `request_deletion` guarda el estado y la fecha; sobre una cuenta que no está activa, el error.
- **Interactores, con dobles:**
  - `DeleteAccount`: con la contraseña correcta, pendiente y sesiones cerradas; con la incorrecta no cambia nada; el doble toque da 401; iniciar sesión antes de 30 días la cancela y después de 30 días no deja entrar.
  - `PurgeDeletedAccounts`: borra las de 30 días o más, no toca las de menos ni las activas.
- **API, contra PostgreSQL:**
  - 204, y después los tokens dan 401;
  - el login cancela la eliminación;
  - contraseña incorrecta o vacía → 422; sin sesión → 401; límite → 429;
  - **dos cuentas** (RNF-02);
  - 409 al registrarse con su usuario.
- **Gateway, contra PostgreSQL:** la purga borra la cuenta, sus sesiones y sus consentimientos, y deja las demás.

### 8.5 Riesgos

- **Fotos en el almacenamiento S3:** hoy no hay álbumes. Cuando llegue `albums`, la purga también tendrá que borrar los archivos de las fotos de sus álbumes, porque la base no los toca. Queda escrito para ese módulo.
- **"Nadie ve sus recuerdos" mientras está pendiente (RN-14):** también se cumple cuando llegue `albums`: sus consultas tendrán que ocultar lo de una cuenta pendiente. Desactivar (RN-68) no lo oculta.
- **Purga:** entre que vence y la siguiente revisión (como mucho una hora), la cuenta sigue en la base, pero no puede entrar.
- **Guía del backend en Drive y README:** se actualizan en el mismo PR.

## 9. U5 · Superusuario (RF-15, D28)

### 9.1 Decisiones nuevas (registradas en el 01 el 2026-12-07)

| # | Decisión | Por qué |
|---|---|---|
| D90 | Los superusuarios se definen en `superusers.json`, un archivo local junto al `.env` que no se sube (está en el `.gitignore`; el repo trae `superusers.example.json`). La API crea o actualiza esas cuentas al arrancar y con el comando `seed_superusers`. El archivo manda: quien no está pierde el rol. Completa D28. | Victor quiere limpiar la base y tener su cuenta de nuevo sin SQL, y que no haya contraseñas ni correos personales en el repo (D28: "sin credenciales en el repositorio"). Cada integrante agrega su entrada en su propio archivo. |
| D91 | Las funciones del superusuario (U5b) van en `auth`, bajo `/api/v1/admin/accounts`. A quien no es superusuario le responden 404, como si no existieran. | El estado de la cuenta y las sesiones son de `auth` (D81, D87). El 404 sigue a D60: no se revela que hay rutas de administración. |

### 9.2 U5a · El archivo de superusuarios

**Formato** (`superusers.example.json`, mismos campos y reglas que el registro):

```json
[
  {
    "email": "ana@ejemplo.pe",
    "username": "ana.admin",
    "password": "escribe-aqui-tu-contrasena",
    "first_name": "Ana",
    "paternal_surname": "Ríos",
    "maternal_surname": null,
    "birth_date": "2000-01-31"
  }
]
```

- **Configuración:** `SUPERUSERS_FILE` (ruta; vacío lo apaga).
  - En `docker-compose.yml` vale `/srv/superusers.json`, y el archivo se monta de solo lectura con `create_host_path: false`.
  - Si el archivo falta, `docker compose up` falla diciendo qué ruta no existe. El README dice que se cree copiando el ejemplo.
  - En las pruebas vale vacío.
- **Caso de uso** `use_cases/seed_superusers.py`: `SeedSuperusers(users, unit_of_work, hasher, password_policy, privacy_policy_version, clock).execute(entries, demote_missing=True) -> SeedResult` (creadas, promovidas, degradadas y saltadas, por usuario).
  - Entrada nueva: `User.create_superuser(...)` (activa, verificada ahora, `is_superuser`) más el consentimiento de la política vigente.
  - Correo existente y verificado: `promote_to_superuser()` sin tocar la contraseña. Sin verificar: se salta (la pudo registrar otra persona con ese correo).
  - Usuario de otra cuenta: se salta antes de escribir, porque un choque en la base desharía la transacción entera.
  - Superusuarios que no están en el archivo: `demote_superuser()`, salvo con `demote_missing=False`, que se usa cuando el archivo trae entradas ilegibles.
  - Todo en una sola transacción.
- **Validar cada entrada:** las mismas reglas que el registro.
  - El formato (usuario D40, correo, nombres, campos de más) lo revisa `adapters/controllers/superusers_file.py` con los tipos de `requests.py`.
  - La edad (RN-08) y la contraseña (de 8 a 64, no común) las revisa el caso de uso.
  - Una entrada inválida va al log como "entrada N (usuario)" con el motivo. El usuario solo aparece si tiene forma válida, y nunca se copian los valores escritos, así que la contraseña no llega al log.
- **Gateway:** `UserGateway` suma `list_superusers()` (usa el `get_by_email` que ya existe) y el campo `is_superuser` en la entidad y en el mapeo.
- **Frameworks:**
  - `frameworks/superuser_seed.py` lee el archivo (acepta BOM), lo aplica y escribe el log. Un archivo roto, o un choque al guardar, va al log sin traceback y no cambia nada. El motor de la base usa `hide_parameters`, así que un error de SQL tampoco copia valores al log.
  - `frameworks/seed_superusers.py` es el comando (`docker compose exec api python -m app.modules.auth.frameworks.seed_superusers`), como `purge_accounts`.
  - En el arranque de la API, antes de la purga: si las tablas todavía no existen (`42P01`) (base recién creada, sin migrar), el log lo dice y la API sigue. Por eso el README pide migrar y después correr el comando.
- **Limpiar la base local (README):**

  ```powershell
  docker compose down -v                    # borra la base, MinIO, Mailpit y Redis locales
  docker compose up -d --build
  docker compose exec api alembic upgrade head
  docker compose exec api python -m app.modules.auth.frameworks.seed_superusers
  ```

- **CI:** el job `docker-compose` copia `superusers.example.json` a `superusers.json`, como ya hace con el `.env`.

### 9.3 U5b · Lista y suspensión

`GET /api/v1/admin/accounts?q=&limit=20&cursor=` · `HTTPBearer` · superusuario

```json
{
  "items": [
    {
      "id": "0192f0c4-…",
      "username": "ana.rios",
      "email": "ana.rios@correo.com",
      "first_name": "Ana",
      "paternal_surname": "Ríos",
      "maternal_surname": null,
      "status": "active",
      "is_superuser": false,
      "created_at": "2026-12-07T15:04:05Z"
    }
  ],
  "next_cursor": "0192f0c3-…"
}
```

- **Orden y páginas:** por `id` descendente (UUIDv7: de la más nueva a la más antigua). `cursor` es el último id de la página anterior (`id < cursor`). `limit` va de 1 a 100 (por defecto 20). `next_cursor` es `null` en la última página. Sin `OFFSET`: no se repiten ni se saltan cuentas si se registran nuevas.
- **Búsqueda:** `q` (hasta 254 caracteres) busca con `lower(username) LIKE lower(q) || '%'` o lo mismo con el correo. Se escapan `%` y `_`.
- **Filtros (U5c, pedido por Victor el 2026-12-07):** `status` (`unverified`, `active`, `deactivated`, `suspended` o `pending_deletion`) y `superuser` (`true` solo superusuarios, `false` solo cuentas normales). Se combinan con `q` y con el cursor. Un valor que no existe da 422.

`POST /api/v1/admin/accounts/{id}/suspend` y `.../unsuspend` · sin cuerpo

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 204 | Hecho, o ya estaba así | — |
| 401 | Sin sesión válida | `not_authenticated` o `access_token_expired` |
| 404 | No soy superusuario o el id no existe | `not_found` |
| 409 | La cuenta es superusuario, o está pendiente de eliminación (solo al suspender) | `cannot_suspend_superuser` o `account_pending_deletion` |

- **Entidad:**
  - `User.suspend(now)`: pone `suspended` y `suspended_at` (`ck_app_user_suspended`). Falla con un superusuario o una cuenta pendiente de eliminación, y devuelve `False` si ya estaba suspendida.
  - `User.lift_suspension()`: vuelve a `active`, o a `unverified` si no hay `email_verified_at`, y limpia `suspended_at`.
- **Casos de uso:**
  - `ListAccounts(users).execute(ListAccountsInput(search, limit, cursor))` devuelve `AccountPage(items, next_cursor)`; lee con `UserGateway.list_accounts`, que devuelve `limit + 1` filas para saber si hay otra página.
  - `SuspendAccount(users, sessions, unit_of_work, clock, mailer)`: `get_for_update`, suspende, `revoke_all`, y después del commit encola el correo (D74, como el de reenvío) solo si `User.has_verified_email` (D92).
  - `LiftSuspension(users, unit_of_work)`.
- **Quién puede:** la dependencia `require_superuser` usa `CurrentUser` y lee `is_superuser` de la base en cada petición (RN-67), no del token. Si alguien pierde el rol, deja de entrar en la siguiente petición.
- **Correo de suspensión:** asunto "Tu cuenta de Memories fue suspendida"; dice que no podrá iniciar sesión mientras dure. No hay correo de contacto oficial todavía ("Pendientes para el lanzamiento"), así que no lo promete.
- **`GET /users/me` suma `is_superuser`.** La app lo necesita para mostrar la sección de cuentas solo a quien puede; quien decide sigue siendo la API. Cambia lo que decía §2 ("no devuelve `is_superuser`").
- **Cambio en la base (U5c, D92, modelo físico v1.6):** `ck_app_user_verified` exigía `email_verified_at` en todo estado menos `unverified`, así que suspender una cuenta sin verificar daba 500. Ahora acepta también `suspended`: el superusuario puede suspender una cuenta creada por error o con malas intenciones aunque nunca se haya verificado. Al levantar la suspensión vuelve a `unverified`. Se editó la `0001` (D64): cada integrante recrea su base local. Lo que cambia con el nuevo estado "suspendida sin verificar":
  - no recibe el correo de suspensión (su correo puede ser de un tercero);
  - `seed_superusers` no le da el rol: revisa `has_verified_email` y no solo `is_unverified`, porque al levantar la suspensión volvería a `unverified` con el rol;
  - el reenvío de verificación y la recuperación de contraseña no le mandan nada, y abrir un enlace de verificación viejo responde 204 sin cambiar nada (el login sigue dando 403 `account_suspended`).
- **Carreras con la suspensión:** `LogIn` revisa la contraseña sin bloqueo (el hash tarda) y después relee la fila con `get_for_update`; si el hash cambió en medio, responde `invalid_credentials`. `VerifyEmail` lee con `get_for_update`. Así un login de una cuenta desactivada o una verificación que llegue mientras la suspenden no deja la cuenta activa (RN-17).
- **Correo en segundo plano:** D74 nombra forgot y resend; el de suspensión usa el mismo enviador diferido para que un correo caído no deshaga la suspensión.

### 9.4 Pruebas

- **Entidad:** suspender (cada estado de origen, superusuario, pendiente de eliminación, ya suspendida) y levantar (verificada o no).
- **Seed** con dobles y contra PostgreSQL:
  - crea con la política y el correo verificado;
  - promueve sin cambiar la contraseña y degrada a quien no está;
  - salta entradas inválidas o con un usuario ajeno sin poner la contraseña en el log;
  - correrlo dos veces no cambia nada;
  - con el archivo roto, que falta o que no es una lista, no pasa nada (una lista vacía `[]` sí quita el rol a todos);
  - una cuenta sin verificar con ese correo no recibe el rol, tampoco si está suspendida (D92).
- **API:**
  - una cuenta normal recibe 404 en las tres rutas (RNF-02);
  - la lista: páginas sin repetir, la búsqueda escapa `%` y `_`, y no salen campos de más;
  - filtros por `status` y `superuser` (un valor inválido da 422);
  - suspender y levantar una cuenta sin verificar, sin correo (D92); la restricción `ck_app_user_verified` contra PostgreSQL;
  - suspender: tokens viejos dan 401, el login da 403 `account_suspended`, sale el correo en Mailpit, y suspender un superusuario da 409;
  - levantar: vuelve a entrar;
  - `GET /users/me` con `is_superuser`.
- **Comando y arranque:** con un archivo temporal; sin tablas, solo deja un aviso en el log.

### 9.5 Riesgos

- **Contraseña en texto plano en un archivo local.** Mitigación: el archivo no se sube (`.gitignore`, y la revisión del PR lo comprueba) y solo se monta en el contenedor de solo lectura. Para producción hará falta otra fuente (un secreto del proveedor), y queda en "Pendientes para el lanzamiento".
- **El archivo manda.** Si alguien borra su entrada, pierde el rol en el siguiente arranque. Está a propósito y va en el README.
- **Búsqueda por prefijo sin índice `text_pattern_ops`.** Alcanza para el MVP. Si la lista crece, se agrega el índice en una migración nueva. Lo mismo con el filtro por un estado poco común: `ORDER BY id DESC LIMIT` puede recorrer buena parte del índice hasta llenar la página.
