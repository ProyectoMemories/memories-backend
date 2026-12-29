# Memories — Backend

API de Memories: FastAPI + Python 3.12, PostgreSQL 18, almacenamiento
compatible con S3 (MinIO en local) y Redis para el límite de intentos.

Producto, decisiones, reglas de negocio, requisitos y arquitectura viven en
Google Drive, carpeta "Proyecto Recuerdos". Aquí solo va lo necesario para
levantar y probar el proyecto. Las reglas para trabajar con Claude Code están en
[CLAUDE.md](CLAUDE.md) y los specs en [specs/](specs/).

El código anterior, escrito con el PRD v3.0, se conserva en el tag
`legacy-prd-v3.0`.

## Requisitos

- Python 3.12
- Docker Desktop (en Windows, con el backend WSL 2)

## Puesta en marcha paso a paso (Windows)

Sigue estos pasos en orden la primera vez. Al terminar tendrás la API, la base
de datos con todas sus tablas, MinIO, Mailpit y Redis corriendo en tu PC, y las pruebas
en verde. Los comandos son para **PowerShell** (por ejemplo, la terminal de
VS Code) y se ejecutan **desde la carpeta del repositorio**.

### 1. Instala las herramientas

| Herramienta | Para qué | Cómo comprobarlo |
|---|---|---|
| [Python 3.12](https://www.python.org/downloads/) | Pruebas y lint | `py -3.12 --version` |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) (con WSL 2) | API, base de datos, MinIO, Mailpit y Redis | `docker --version` y Docker Desktop abierto |
| [GitHub Desktop](https://desktop.github.com/) o Git | Bajar el código | — |

Al instalar Python, marca **"Add python.exe to PATH"**.

### 2. Baja la última versión de `main`

- **Si aún no tienes el repo:** en GitHub Desktop, File → Clone repository →
  `ProyectoMemories/memories-backend`.
- **Si ya lo tenías:** en GitHub Desktop cámbiate a la rama `main` →
  **Fetch origin** → **Pull origin**.

Si tu `main` local tiene commits que no están en GitHub (por ejemplo, un merge
hecho en tu PC), GitHub no te dejará subirlos. Déjalo igual que GitHub (borra
todo lo que tengas en `main` local y no esté en GitHub):

```powershell
git checkout main
git fetch origin
git reset --hard origin/main
```

### 3. Limpia lo que quedó del código anterior (solo si ya tenías el repo)

El código viejo se borró en `main`, pero pueden quedar restos en tu PC.

**Contenedores viejos.** Ocupan los mismos puertos y hacen fallar Docker con
"ports are not available":

```powershell
docker ps -a --filter "name=memories_"
docker rm -f memories_db memories_redis memories_minio memories_minio_init memories_api memories_adminer
```

Si alguno no existe, Docker solo lo avisa. Los contenedores nuevos se llaman
`memories-db-1`, `memories-api-1`, etc. (con guion): no los borres.

**Archivos viejos que git no borró.** Muestra los archivos que están en tu
carpeta pero no en el repositorio:

```powershell
git clean -n -d
```

Si en la lista aparecen archivos tuyos que quieras conservar, cópialos fuera
del repositorio. Después bórralos con `git clean -f -d`. No toca `.env`,
`.venv` ni las cachés (están en `.gitignore`).

### 4. Crea el entorno de Python e instala las dependencias

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Si `Activate.ps1` da error de permisos, ejecuta una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentarlo.
Sabes que el entorno está activo porque la terminal empieza con `(.venv)`.

### 5. Crea tu `.env`

```powershell
Copy-Item .env.example .env -Force
```

Funciona tal cual en local. Si cambias `POSTGRES_PASSWORD`, cámbiala también
dentro de `DATABASE_URL` y `TEST_DATABASE_URL`. El `.env` nunca se sube a
GitHub.

**Si ya tenías un `.env` de antes del PR #14**, revisa que la base y el correo
usen `127.0.0.1` y no `localhost`. En Windows, con `localhost` cada conexión a
PostgreSQL puede tardar minutos y `pytest` parece colgado. Deben quedar así
(con tu clave):

```
DATABASE_URL=postgresql+psycopg://memories:cambiame@127.0.0.1:5433/memories
TEST_DATABASE_URL=postgresql+psycopg://memories:cambiame@127.0.0.1:5433/memories_test
SMTP_HOST=127.0.0.1
```

Para revisarlo: `Select-String "localhost" .env`. Esas tres líneas no deben
salir. En DBeaver, el Host también es `127.0.0.1`.

**Si tu `.env` es de antes del PR de Redis (D77)**, agrégale estas líneas
(están al final de `.env.example`). Sin `REDIS_PASSWORD`, `docker compose up`
avisa que falta:

```
REDIS_PASSWORD=cambiame123
REDIS_HOST_PORT=6380
REDIS_URL=redis://:cambiame123@127.0.0.1:6380/0
TEST_REDIS_URL=redis://:cambiame123@127.0.0.1:6380/0
```

**Si tu `.env` es de antes del PR de fotos (A4a)**, agrégale estas líneas
(están en `.env.example`). `TEST_S3_ENDPOINT_URL` es el MinIO de las pruebas;
las `S3_*` solo las usa la API cuando corre fuera de Docker (las credenciales
son las de `MINIO_ROOT_*`); la última dice cada cuántos minutos la API borra
los archivos que quedaron sin foto:

```
TEST_S3_ENDPOINT_URL=http://127.0.0.1:9010
S3_ENDPOINT_URL=http://127.0.0.1:9010
S3_REGION=us-east-1
S3_ACCESS_KEY_ID=memories
S3_SECRET_ACCESS_KEY=cambiame123
STORAGE_CLEANUP_INTERVAL_MINUTES=60
```

**Para buscar lugares de las fotos (A4b)**, agrega estas dos líneas (están en
`.env.example`) y pon **tu** correo en `GEOCODER_CONTACT`. La API busca en
Nominatim (OpenStreetMap), que pide un contacto real en cada consulta. Si lo
dejas vacío, todo anda menos buscar lugares, que responde **503**:

```
GEOCODER_BASE_URL=https://nominatim.openstreetmap.org
GEOCODER_CONTACT=tu-correo@ejemplo.com
```

Si la API corre en Docker, después de cambiarlas: `docker compose up -d api`.

`SECRET_KEY` firma los tokens de sesión y de los correos. El valor de ejemplo
sirve en tu PC; si quieres una propia:
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

**Crea también tu `superusers.json` (D90).** Es obligatorio: sin él,
`docker compose up` falla con "bind source path does not exist". Va junto al
`.env` y tampoco se sube a GitHub (está en el `.gitignore`).

```powershell
Copy-Item superusers.example.json superusers.json
notepad superusers.json
```

Pon tus datos: correo, usuario, contraseña, nombres y fecha de nacimiento
(`AAAA-MM-DD`). Esa cuenta será superusuario. Puede haber varias cuentas en
la lista, cada una entre `{ }` y separadas por comas. La contraseña cumple las
mismas reglas que en el registro: de 8 a 64 caracteres y que no sea una
contraseña común.

- La API crea esas cuentas al arrancar, activas y con el correo verificado.
  Si el correo ya existe, esa cuenta pasa a superusuario y su contraseña no
  cambia.
- Si ese correo está en una cuenta **sin verificar** (también si está
  suspendida sin haberlo verificado), se salta: pudo
  registrarla otra persona. Verifícala o bórrala y vuelve a correr el comando.
- El archivo manda: quien sale de la lista pierde el rol en el siguiente
  arranque. Si cambias el correo de una entrada, es otra cuenta: la anterior
  pierde el rol.
- En Linux, el archivo tiene que poder leerlo el usuario del contenedor: no le
  pongas `chmod 600`.
- Registrarse desde la app nunca da superusuario. Este archivo es la única
  forma.
- Si cambias el archivo, reinicia la API (`docker compose restart api`) o
  corre `docker compose exec api python -m app.modules.auth.frameworks.seed_superusers`.
  `docker compose logs api | Select-String "Superusuarios"` dice qué hizo, sin
  mostrar contraseñas.

### 6. Levanta Docker

Con Docker Desktop abierto:

```powershell
docker compose up -d --build
docker compose ps -a
```

La primera vez tarda unos minutos porque descarga las imágenes. Debes ver
`api`, `db`, `minio`, `mailpit` y `redis` en **healthy**, y `minio-init` en
**Exited (0)** (creó el bucket de fotos y terminó). Si algo falla, revisa
[Si falla con "ports are not available"](#si-falla-con-ports-are-not-available).

### 7. Crea las tablas de la base de datos

```powershell
docker compose exec api alembic upgrade head
docker compose exec api alembic current
docker compose exec db psql -U memories -d memories -c "\dt"
```

Debes ver `0001 (head)` y **17 tablas** (las 16 del modelo más
`alembic_version`).

La primera vez, la API arrancó antes de que existieran las tablas, así que
crea ahora los superusuarios de tu `superusers.json`:

```powershell
docker compose exec api python -m app.modules.auth.frameworks.seed_superusers
```

Debe decir `Superusuarios: 1 creados, ...` (uno por cada cuenta del archivo).

### 8. Corre el lint y las pruebas

```powershell
ruff check .
ruff format --check .
lint-imports
mypy
pytest
```

`lint-imports` revisa la regla de dependencias de Clean Architecture (ver
CLAUDE.md §7): debe decir `Contracts: 14 kept, 0 broken`. `mypy` revisa los
tipos (por ejemplo, que cada adaptador cumpla su puerto): debe decir
`Success: no issues found`.

Debes ver `All checks passed!`, los archivos ya formateados y todas las
pruebas en verde, **ninguna `skipped`**. Si salen `skipped`, la base, Redis o
MinIO no están levantados, o falta `TEST_DATABASE_URL`, `TEST_REDIS_URL` o
`TEST_S3_ENDPOINT_URL` en tu `.env`. Las pruebas de fotos usan su propio
bucket (`memories-photos-test`) y no tocan el de desarrollo.

### 9. Comprueba en el navegador

| Qué | Dónde | Qué debes ver |
|---|---|---|
| API | http://localhost:8001/health | `{"status":"ok"}` |
| Documentación de la API | http://localhost:8001/docs | La documentación interactiva |
| MinIO | http://localhost:9011 | Entra con `MINIO_ROOT_USER` y `MINIO_ROOT_PASSWORD` del `.env`; debe estar el bucket `memories-photos` |
| Mailpit | http://localhost:8025 | La bandeja de correos que envía la API |
| Redis | `docker compose exec redis redis-cli ping` | `PONG` |

Listo: estás al día. Para probar el registro, sigue
[Probar la API desde /docs](#probar-la-api-desde-docs). Para apagar todo,
`docker compose down` (conserva los datos).

## Probar la API desde /docs

Con Docker levantado y las tablas creadas (pasos 6 y 7), abre
http://localhost:8001/docs. En cada endpoint: **Try it out** → edita el
cuerpo → **Execute**.

**Registrarse** (`POST /api/v1/auth/register`):

```json
{
  "username": "ana.rios",
  "email": "ana@correo.com",
  "password": "caballo bateria grapa",
  "first_name": "Ana",
  "paternal_surname": "Ríos",
  "maternal_surname": null,
  "birth_date": "2000-05-17",
  "accepts_privacy_policy": true
}
```

Debe responder **201** con la cuenta en `"status": "unverified"`.

**Ver el correo en Mailpit:** abre http://localhost:8025. Llega
"Confirma tu correo en Memories" para `ana@correo.com`. El enlace apunta a la
app web (`http://localhost:3000/verify-email?token=...`), que todavía no
existe: no lo abras, **copia lo que va después de `token=`**.

**Verificar el correo** (`POST /api/v1/auth/verify-email`): pega el token en
`{"token": "..."}`. Debe responder **204** y, en DBeaver, la cuenta queda en
`active` con `email_verified_at` lleno. Repetirlo vuelve a dar 204 y no cambia
nada.

**Reenviar el enlace** (`POST /api/v1/auth/verify-email/resend`) con
`{"email": "ana@correo.com"}`: responde **202** siempre, exista o no la
cuenta. Solo llega un correo nuevo si la cuenta sigue sin verificar. La sexta
vez en un minuto responde **429**.

Los errores llegan como `{"code": "...", "message": "..."}`; por ejemplo,
`username_taken`, `underage` o `password_too_common`. El registro también
acepta 5 por minuto desde la misma IP.

### Iniciar sesión como Android

Con la cuenta ya verificada, en **`POST /api/v1/auth/login`**:

```json
{
  "identifier": "ana.rios",
  "password": "caballo bateria grapa",
  "platform": "android",
  "device_name": "Pixel de prueba"
}
```

`identifier` acepta el correo o el nombre de usuario, sin importar
mayúsculas. Debe responder **200** con `access_token` (15 minutos),
`expires_in: 900` y `refresh_token`. En DBeaver, la tabla `user_session` tiene
una fila nueva con `platform = android` y solo el **hash** del token.

- **Renovar** (`POST /api/v1/auth/refresh`) con
  `{"refresh_token": "<el que recibiste>"}`: **200** con tokens nuevos.
- **Reuso:** vuelve a mandar el token **anterior**: **401**
  `invalid_refresh_token`, y la sesión queda revocada (`revoked_at` lleno). Ni
  siquiera el token nuevo sirve ya: hay que volver a iniciar sesión.
- **Cerrar sesión** (`POST /api/v1/auth/logout`) con
  `{"refresh_token": "..."}`: **204**, y repetirlo también da 204.

Errores del login: contraseña incorrecta o cuenta inexistente → **401**
`invalid_credentials` (el mismo mensaje en los dos casos); cuenta sin verificar
con la contraseña correcta → **403** `email_not_verified`; la sexta vez en un
minuto → **429**.

### Iniciar sesión como web

Igual, pero con `"platform": "web"`. La respuesta **no** trae
`refresh_token`: va en la cookie `memories_refresh`, que el código de la página
no puede leer. Para verla: F12 → **Application** → **Cookies** →
`http://localhost:8001` (marcada como HttpOnly, Secure y SameSite Strict).

Si ahora pruebas **`refresh`** desde /docs **sin cuerpo**, responde **403**
`origin_not_allowed`: /docs vive en `localhost:8001` y la API solo acepta la
cookie desde la app web (`WEB_APP_ORIGIN`, `localhost:3000`). Esa es la
protección CSRF funcionando. La renovación web de punta a punta se prueba con
la app Flutter.

### Recuperar y cambiar la contraseña

**Recuperar** (sin sesión):

1. `POST /api/v1/auth/password/forgot` con `{"email": "ana@correo.com"}`:
   responde **202** siempre, exista o no la cuenta.
2. En Mailpit (http://localhost:8025) llega "Crea una contraseña nueva en
   Memories". Copia lo que va después de `token=` (el enlace vence en 30
   minutos).
3. `POST /api/v1/auth/password/reset` con
   `{"token": "...", "new_password": "otra frase larga y nueva"}`: **204**.
   Todas tus sesiones se cierran; entra de nuevo con la contraseña nueva.
4. Usa el mismo enlace otra vez: **400** `invalid_token` (sirve una sola vez).

**Cambiar** (con sesión):

1. En /docs, pulsa **Authorize** arriba a la derecha y pega tu
   `access_token`.
2. `POST /api/v1/auth/password/change` con
   `{"current_password": "...", "new_password": "..."}`: **204**, y se cierran
   todas tus sesiones, también la actual.
3. Con la contraseña actual incorrecta: **422** `current_password_incorrect`,
   y no se cierra nada.

### Ver mi perfil

1. Inicia sesión como Android, pulsa **Authorize** y pega tu `access_token`.
2. `GET /api/v1/users/me`: **200** con `id`, `username`, `email`,
   `first_name`, `paternal_surname`, `maternal_surname` (`null` si no lo
   escribiste) e `is_superuser`. No trae la fecha de nacimiento ni el estado
   de la cuenta.
3. Pulsa **Authorize** → **Logout** y repite: **401** `not_authenticated`.
   Lo mismo pasa si cierras la sesión con `POST /api/v1/auth/logout`.
4. **Dos cuentas:** crea otra, entra con ella y repite. Cada una ve solo sus
   propios datos: no hay forma de pedir el perfil de otra cuenta.

### Editar mi perfil

Con **Authorize** puesto (como en "Ver mi perfil"):

1. `PATCH /api/v1/users/me` con
   `{"first_name": "Anita", "maternal_surname": "Paz"}`: **200** con el perfil
   nuevo. Lo que no mandas no cambia; `"maternal_surname": null` lo quita.
2. Con `"birth_date": "1990-01-01"` en el cuerpo: **422** y no cambia nada,
   ni siquiera el nombre que iba junto (RN-71: la fecha de nacimiento no se
   cambia). Lo mismo con `username` o `email`.
3. `PATCH /api/v1/auth/username` con `{"username": "ana.nueva"}`: **204**. Tu
   sesión sigue abierta, `GET /api/v1/users/me` ya muestra el nuevo y desde
   ahora entras con `ana.nueva` (o con tu correo), ya no con `ana.rios`.
4. Con el usuario de otra cuenta, sin importar mayúsculas: **409**
   `username_taken`. Con `"ab"` o `".ana"`: **422** con el mismo mensaje del
   registro. La sexta vez en un minuto: **429**.
5. **Dos cuentas:** edita con una y mira la otra: no cambia.

### Desactivar mi cuenta

Con **Authorize** puesto:

1. `POST /api/v1/auth/account/deactivate` con
   `{"current_password": "otra cosa"}`: **422** `current_password_incorrect` y
   la cuenta sigue activa. La sexta vez en un minuto: **429**.
2. Con tu contraseña real: **204**. Se cierran todas tus sesiones (D87,
   RN-68): `GET /api/v1/users/me` con el mismo token da **401** y
   `POST /api/v1/auth/refresh` con tu token de renovación también.
3. `POST /api/v1/auth/login` con tu usuario o tu correo: **200**. La cuenta
   vuelve a estar activa y `GET /api/v1/users/me` responde otra vez.
4. **Dos cuentas:** desactiva una y la otra sigue con su sesión.

### Eliminar mi cuenta

Con **Authorize** puesto:

1. `POST /api/v1/auth/account/delete` con `{"current_password": "otra cosa"}`:
   **422** `current_password_incorrect` y no cambia nada. La sexta vez en un
   minuto: **429**.
2. Con tu contraseña real: **204**. La cuenta queda pendiente de eliminación y
   se cierran todas tus sesiones (RN-14, D88): `GET /api/v1/users/me` con el
   mismo token da **401**.
3. `POST /api/v1/auth/login` antes de 30 días: **200**. La eliminación se
   cancela y la cuenta vuelve a estar activa.
4. **La purga (D89):** la API borra sola, cada `ACCOUNT_PURGE_INTERVAL_MINUTES`
   (60 por defecto, y también al arrancar), las cuentas pendientes de 30 días o
   más. Para probarla sin esperar, pide la eliminación de una cuenta de prueba
   y luego:

   ```powershell
   # La pasa a hace 31 días (solo en tu base local)
   docker compose exec db psql -U memories -d memories -c "UPDATE app_user SET deletion_requested_at = now() - interval '31 days' WHERE username = 'tu.usuario'"
   # Corre la purga una vez, a mano
   docker compose exec api python -m app.modules.auth.frameworks.purge_accounts
   ```

   Debe decir `Purga de cuentas eliminadas: 1 borradas`. Después el login
   responde como a una cuenta que no existe y el usuario y el correo quedan
   libres para registrarse de nuevo.

### Administrar cuentas (superusuario)

Entra con una cuenta de tu `superusers.json` (D90) y pulsa **Authorize**.
Crea también una cuenta normal de prueba.

1. `GET /api/v1/users/me`: `is_superuser` es `true`.
2. `GET /api/v1/admin/accounts`: **200** con las cuentas, de la más nueva a la
   más antigua, y `next_cursor`. Solo datos de la cuenta, nada de álbumes ni
   fotos (RN-02). `q` busca por el comienzo del usuario o del correo;
   `status` filtra por estado (`suspended`, `unverified`…) y `superuser`
   (`true` o `false`) por rol;
   `limit` va de 1 a 100; para la página siguiente pasa `next_cursor` en
   `cursor`.
3. `POST /api/v1/admin/accounts/{id}/suspend` con el `id` de la cuenta de
   prueba: **204**. Su sesión se cierra (su token da **401**), su login
   responde **403** `account_suspended` (RN-17) y en Mailpit
   (http://localhost:8025) llega "Tu cuenta de Memories fue suspendida"
   (RN-16). Repetirlo responde **204** sin otro correo.
4. `POST /api/v1/admin/accounts/{id}/unsuspend`: **204**, sin correo. La
   cuenta vuelve a entrar.
   Una cuenta que nunca verificó su correo también se puede suspender (D92),
   pero no le llega el correo de suspensión: puede ser de otra persona. Al
   levantarla vuelve a "sin verificar".
5. Con tu propio `id`: **409** `cannot_suspend_superuser`. Una cuenta
   pendiente de eliminación: **409** `account_pending_deletion`.
6. **Con la cuenta normal:** las tres rutas responden **404** `not_found`
   (D91): para quien no es superusuario, no existen.

### Mis álbumes (A1)

Inicia sesión con una cuenta normal y pulsa **Authorize**. Ten a mano una
segunda cuenta para probar el acceso entre cuentas.

1. `POST /api/v1/albums` con
   `{"name": "Viaje a Cusco", "base_category": "travel", "date_start": "2026-07-20", "date_end": "2026-07-27"}`:
   **201** con el álbum y `"role": "owner"`. La categoría es una de las 8 base
   (`family`, `friends`, `partner`, `travel`, `celebrations`, `studies`,
   `work`, `personal`) **o** una propia en `custom_category` (hasta 50
   caracteres), nunca las dos. La descripción es opcional (hasta 500).
2. El mismo nombre otra vez, aunque cambien las mayúsculas: **409**
   `album_name_taken` (RN-21). Con la otra cuenta sí se puede.
3. `GET /api/v1/albums`: **200** con tus álbumes, del más nuevo al más
   antiguo, de a 20 (`limit` de 1 a 100; `next_cursor` para la siguiente).
4. `GET /api/v1/albums/{id}`: **200**.
5. `PATCH /api/v1/albums/{id}` con solo lo que cambia, por ejemplo
   `{"custom_category": "Promo", "description": null}`: **200**. La categoría
   que mandas reemplaza a la anterior; `null` borra la descripción o la
   fecha. Un inicio después del fin guardado da **422**
   `invalid_album_dates`.
6. **Con la otra cuenta:** el `GET`, el `PATCH` y el `DELETE` de ese álbum
   responden **404** `not_found` (D60), igual que un id que no existe, y su
   lista no lo muestra.
7. `DELETE /api/v1/albums/{id}`: **204**. Se borra con todo su contenido
   (RN-26) y el `GET` da **404**.

La portada se prueba con las fotos (A4a, más abajo). Un miembro sin permiso recibirá **403**
`album_permission_denied` (D93); se prueba con las invitaciones y los
miembros de abajo.

### Etiquetas (A2)

Con el álbum del paso anterior (créalo de nuevo si lo borraste):

1. `POST /api/v1/albums/{id}/tags` con `{"name": "#Cusco"}`: **200** con
   `{"tags": [{"name": "cusco", "removable": true}]}`. Se guarda en
   minúsculas y sin `#` (RN-73). Letras (con tildes y ñ), números y `_`,
   hasta 50 (RN-41).
2. La misma otra vez (`"CUSCO"`): **200** con la misma lista, sin repetirla.
   `{"name": "dos palabras"}`: **422** `validation_error`.
3. `GET /api/v1/albums/{id}`: el álbum trae `tags`. La lista
   `GET /api/v1/albums` no las trae.
4. **Con la otra cuenta:** pon `cusco` en uno de sus álbumes. Ni el `POST` ni
   el `DELETE` sobre el álbum de la primera cuenta funcionan: **404**
   `not_found` (D60).
5. `DELETE /api/v1/albums/{id}/tags/cusco` con la primera cuenta: **204**
   (también si el álbum no la tenía). El álbum de la otra cuenta la conserva.
   Cuando ningún álbum usa una etiqueta, la base la borra sola (RN-74, D94).
6. **Tope de 10 (RN-75, D95):** pon 10 etiquetas distintas (`t0` a `t9`). La
   11.ª da **422** `too_many_tags` ("Un álbum puede tener hasta 10
   etiquetas."). Repetir una de las 10 (`#T3`) da **200**. Quita una y la
   nueva entra.

Quitar: el dueño quita cualquiera; un editor, solo las que puso él (RN-72).
Con las invitaciones de abajo ya se puede probar con un editor.

### Invitaciones (A3)

Necesitas tres cuentas: la dueña del álbum, la invitada y una tercera. Los
correos se leen en Mailpit (http://localhost:8025).

1. Con la dueña, `POST /api/v1/albums/{id}/invitations` con
   `{"email": "<correo de la invitada>", "role": "editor"}`: **201** con la
   invitación (vence en 24 h). En Mailpit llega "… te invita a un álbum en
   Memories" con un enlace `http://localhost:3000/invitations?token=…`. Copia
   el `token`. La respuesta es igual para un correo sin cuenta (D96).
2. `GET /api/v1/albums/{id}/invitations`: la invitación pendiente, con su
   correo. Solo la ve la dueña (RN-78).
3. **Con la invitada:** `POST /api/v1/albums/invitations/preview` con
   `{"token": "…"}`: **200** con el nombre del álbum, quién invita
   (nombre y @usuario, sin correo) y el rol.
4. **Con la tercera cuenta,** el mismo `preview`: **403**
   `invitation_for_another_account` (RN-76: el enlace reenviado no sirve).
5. **Con la invitada:** `POST /api/v1/albums/invitations/accept` con el
   mismo token: **200** `{"album_id": …, "role": "editor"}`. A la dueña le
   llega "… aceptó tu invitación". El álbum aparece en su `GET
   /api/v1/albums` y puede poner etiquetas. Aceptar otra vez: **404**
   `invitation_not_found`.
6. La invitada (ahora editora) intenta invitar o ver las invitaciones:
   **403**. La tercera cuenta: **404**.
7. Invitar otra vez a un correo pendiente anula el enlace anterior y manda
   uno nuevo (RN-77). `DELETE /api/v1/albums/{id}/invitations/{invitation_id}`
   anula una pendiente: su enlace da **404**.
8. Errores: a quien ya es miembro, **409** `already_member`; a tu propio
   correo, **422** `cannot_invite_yourself`; con 10 personas entre dueña,
   miembros e invitaciones pendientes, **422** `album_full` (RN-80); más de
   10 invitaciones en un minuto, **429** (D96).

### Miembros (A3b)

Con el álbum de las invitaciones: la dueña, la invitada que aceptó como
editora y una lectora (invítala y acepta igual que arriba, con `"role":
"viewer"`).

1. `GET /api/v1/albums/{id}/members` con cualquiera de las tres: **200** con
   la dueña primero y luego los miembros por nombre, cada uno con nombre,
   apellido, @usuario y rol, **sin correo** (RN-78). Copia los `user_id`.
2. `GET /api/v1/albums` con la editora: cada álbum trae `owner` (nombre y
   @usuario de la dueña), para "COMPARTIDOS CONMIGO".
3. **Con la editora:** `PATCH /api/v1/albums/{id}/members/{user_id de la
   lectora}` con `{"role": "editor"}` o el `DELETE` de esa ruta: **403**
   `album_permission_denied` (RN-05, D93).
4. **Con la dueña:** el mismo `PATCH` sobre la editora con
   `{"role": "viewer"}`: **200**. Ahora esa cuenta no puede poner etiquetas
   (**403**). Sobre su propio `user_id`: **422** `owner_role_fixed`; sobre un
   id que no es miembro: **404** `member_not_found`.
5. **Con la dueña:** `DELETE /api/v1/albums/{id}/members/{user_id de la
   lectora}`: **204**. La lectora ya no ve el álbum: el `GET` da **404** y su
   lista no lo trae (RN-27). Repetirlo da **204**.
6. **Con la otra miembro:** `DELETE /api/v1/albums/{id}/members/me`: **204**
   y a la dueña le llega "… salió de tu álbum" en Mailpit (D96). Repetirlo
   da **404**.
7. **Con la dueña:** `DELETE /api/v1/albums/{id}/members/me` o sobre su
   propio `user_id`: **422** `owner_cannot_leave` (RN-70: puede borrar el
   álbum). Una cuenta que no es miembro recibe **404** en las cuatro rutas.

### Fotos y portada (A4a)

Con el álbum de los miembros: la dueña, una editora, una lectora y una cuenta
que no es miembro. En `/docs` los endpoints de fotos piden un archivo: usa
fotos JPEG, PNG o WebP de tu PC.

1. **Con la editora:** `POST /api/v1/albums/{id}/photos` con `file`,
   `year=2025` y `month=3` (sin `day`): **201** con `taken_on` `2025-03-01`
   y `date_precision` `month` (RN-62, RN-85), las medidas y `uploaded_by`. En la
   consola de MinIO (http://localhost:9011), el bucket `memories-photos`
   tiene `albums/{id}/photos/…` y su `…-thumb.jpg`.
2. Sube otra con la dueña y `day=29`. Un PDF renombrado a `.jpg`: **422**
   `unsupported_photo_type` (RN-37); una de más de 5 MB: **413**
   `photo_too_large` (RN-38); `year=2999`: **422** `invalid_photo_date`.
3. **Con la lectora:** el mismo `POST`: **403** `album_permission_denied`.
   `GET /api/v1/albums/{id}/photos`: **200**, de la fecha más reciente a la
   más antigua, de 30 en 30. `next_cursor` es un texto: mándalo tal cual en
   `cursor` para la página siguiente; uno inventado da **400**
   `invalid_cursor`.
4. `GET …/photos/{photo_id}/file` y `…/thumbnail`: **200** con la imagen
   (la miniatura en JPEG de hasta 480 px) y `Cache-Control: private,
   max-age=3600`.
5. **Con la cuenta que no es miembro:** todo lo anterior da **404**
   `not_found` (D60).
6. **Portada, con la dueña:** `PUT /api/v1/albums/{id}/cover` con
   `{"photo_id": "…"}`: **200** con `cover` `"photo"`. `GET
   /api/v1/albums/{id}/cover` (con cualquier miembro) da la imagen.
   `PUT …/cover/upload` con `file`: **200** con `cover` `"upload"` (la
   imagen no entra a las fotos). `DELETE …/cover`: **204** y `cover` vuelve a
   `null`. La editora o la lectora: **403**.
7. **Borrar:** la editora borra solo las suyas (`DELETE
   …/photos/{photo_id}`: **204**; la de la dueña: **403**, RN-54). La dueña
   borra cualquiera. Si era la portada, el álbum queda sin portada. Los
   archivos desaparecen de MinIO.

Si MinIO está apagado (`docker compose stop minio`), subir o ver un archivo
da **503** `storage_unavailable`; la lista sigue funcionando. Vuelve a
levantarlo con `docker compose start minio`.

Los archivos que quedan en MinIO sin foto (por ejemplo, si la base falló
justo después de subir) los borra la API cada
`STORAGE_CLEANUP_INTERVAL_MINUTES`, cuando tienen más de una hora. A mano:

```powershell
docker compose exec api python -m app.modules.albums.frameworks.clean_up_storage
```

### Lugar de las fotos y cambiar la fecha (A4b)

Con el mismo álbum y tu correo en `GEOCODER_CONTACT` (paso 5). Nominatim
acepta una consulta por segundo para todos: busca con calma.

1. **Buscar, con cualquier cuenta:** `GET /api/v1/places?q=Machu Picchu`:
   **200** con hasta 5 lugares (`name`, `detail`, `latitude`, `longitude`), en
   español. La misma búsqueda otra vez sale de la caché (24 h): igual de
   rápida y sin consultar a Nominatim. `q=a`: **422**.
2. **Tocar el mapa:** `GET /api/v1/places/reverse?lat=-13.1631&lon=-72.545`:
   **200** con el nombre del lugar y esas mismas coordenadas. Un punto en el
   mar (`lat=0&lon=-150`): **404** `place_not_found`.
3. **Límite:** la búsqueda 11 del mismo minuto con la misma cuenta: **429**
   `too_many_place_searches` con `Retry-After`. Otra cuenta sigue pudiendo.
   Sin `GEOCODER_CONTACT`, o si Nominatim no responde: **503**
   `place_search_unavailable`.
4. **Subir con lugar, con la editora:** el `POST …/photos` de A4a con
   `location_name=Machu Picchu, Cusco`, `latitude=-13.163141` y
   `longitude=-72.545872`: **201** con `location`. Solo el nombre, sin las
   coordenadas: **422** `invalid_location` (RN-84). Sin ninguno de los
   tres: se sube sin lugar (`location` `null`).
5. **Cambiar, con la editora y su foto:** `PATCH …/photos/{photo_id}` con
   `{"year": 2020, "month": 1, "day": null}`: **200** con `taken_on`
   `2020-01-01` y `date_precision` `month`. `{"location": null}` quita el
   lugar; lo que no mandas no cambia. La fecha va completa (A4d, P4): solo
   `{"year": 2020}` deja "2020" (`date_precision` `year`); `{"month": 5}`
   sin año: **422** `invalid_photo_date`.
6. **Permisos (RN-83):** la editora con una foto de la dueña, o la lectora:
   **403** `album_permission_denied`. La dueña cambia cualquiera. La cuenta
   que no es miembro: **404**.

### Fecha flexible y fotos sin datos de la cámara (A4d)

Esta parte cambia la migración `0001`: si ya tenías la base, bórrala y vuelve
a crearla ("Limpiar la base local y empezar de cero", más abajo).

1. **Solo el año, con la editora:** `POST …/photos` con `file` y solo
   `year=1998`: **201** con `taken_on` `1998-01-01` y `date_precision`
   `year` (RN-85). Con `year` y `month`: `month`; con los tres: `day`.
2. **El año siempre va (D102):** sin `year`: **422**. `year=1899` o un año
   futuro, o `day` sin `month`: **422** `invalid_photo_date`.
3. **Orden:** en `GET …/photos` la de "1998" va donde el 1 de enero de 1998;
   si coincide con otra de ese día, primero la que se subió después (D98).
4. **Sin GPS ni cámara (RN-86):** sube una foto tomada con el celular con la
   ubicación activada. Descarga `…/photos/{photo_id}/file` y mira sus
   propiedades en Windows (clic derecho → Propiedades → Detalles): no tiene
   GPS, marca ni modelo, y se ve derecha. `size_bytes` es el peso del archivo
   guardado, no el del que subiste. Con la portada subida pasa lo mismo.

### Orden de las fotos (A4e)

Esta parte cambia la migración `0001`: si ya tenías la base, bórrala y vuelve
a crearla ("Limpiar la base local y empezar de cero", más abajo). Sube antes
tres fotos con fechas distintas.

1. **Sin ordenar:** `GET …/photos` las trae en el orden en que se subieron,
   la primera primero, sin importar su fecha (D104). `GET /api/v1/albums/{id}`
   ya no trae `photo_order`.
2. **Ordenar, con la dueña o la editora:** `PUT …/photos/order` con
   `{"photo_ids": ["…", "…", "…"]}`, todas las fotos en el orden que quieras:
   **204** y la lista sale así para todos (RN-88). La lectora: **403**. La
   cuenta que no es miembro: **404**.
3. **Una foto nueva** va al final.
4. **Errores:** si falta una foto: **409** `photo_order_outdated`; si una se
   repite: **422** `invalid_photo_order`. `PATCH /api/v1/albums/{id}` con
   `photo_order`: **422** (ya no existe).
5. **Páginas:** con más de 30 fotos, guarda un orden y pide la página
   siguiente con el `next_cursor` de antes: **409** `photo_order_changed`.

### Textos del álbum (A5)

No cambia la `0001`: no hace falta recrear la base. Usa un álbum con una
dueña, una editora y una lectora, y sube una foto con cada una de las dos
primeras.

1. **Texto suelto:** `POST …/albums/{id}/descriptions` con
   `{"text": "Llegamos de noche."}`: **201**. La lectora: **403**. La cuenta
   que no es miembro: **404**. Vacío, solo espacios o de más de 2000
   caracteres: **422** `invalid_description` (RN-36).
2. **Verlos:** `GET …/descriptions` los trae en el orden del álbum (sin
   ordenar, el primero que se escribió va primero; RN-94), de a 30, también
   a la lectora (RN-60). Cada uno dice
   `can_change` y `can_delete` para quien pide. `GET /api/v1/albums/{id}`
   trae `standalone_description_count`.
3. **Texto de una foto:** `PUT …/photos/{photo_id}/description` con
   `{"text": "…"}`: **200**. Lo pone quien subió la foto o la dueña (RN-91);
   la editora en la foto de la dueña: **403**. Mandarlo otra vez lo
   reemplaza. `GET …/photos` trae cada foto con su `description` (o `null`).
4. **Corregir:** `PATCH …/descriptions/{description_id}`: solo quien lo
   escribió (RN-90); la dueña en el texto de la editora: **403**.
5. **Borrar:** `DELETE …/descriptions/{description_id}`: **204** para su
   autor o la dueña; la editora en el de la dueña: **403**. Borrar la foto
   borra su texto (RN-64).

### Ordenar los textos sueltos (A5b)

**Cambia la `0001`** (modelo v1.12: `description.position` y
`album.text_order_version`): recrea tu base local antes de probar ("Limpiar
la base local y empezar de cero", más abajo). Escribe antes tres textos
sueltos.

1. **Sin ordenar:** `GET …/descriptions` los trae del primero al último que
   se escribió.
2. **Ordenar, con la dueña o la editora:** `PUT …/descriptions/order` con
   `{"description_ids": ["…", "…", "…"]}`, todos los textos sueltos en el
   orden que quieras: **204** y la lista sale así para todos (RN-94). La
   lectora: **403**. La cuenta que no es miembro: **404**. El orden de las
   fotos no cambia.
3. **Un texto nuevo** va al final; borrar uno no mueve los demás.
4. **Errores:** si falta un texto, o va uno de otro álbum o el de una foto:
   **409** `text_order_outdated`; si uno se repite: **422**
   `invalid_text_order`.
5. **Páginas:** con más de 30 textos, guarda un orden y pide la página
   siguiente con el `next_cursor` de antes: **409** `text_order_changed`.

### Recuerdos (M1)

No cambia la `0001`: no hace falta recrear la base. Las tres variables
nuevas (`MAX_MEMORIES_PER_USER`, `MAX_PHOTOS_PER_MEMORY` y
`MEMORY_GENERATION_TIMEOUT_MINUTES`) tienen valor por defecto: tu `.env`
sigue sirviendo. Usa el álbum de A5, con fotos (una con su texto) y un
texto suelto.

1. **Generar:** `POST …/albums/{id}/memories` con
   `{"title": "Cusco", "items": [{"photo_id": "…", "with_description": true},
   {"description_id": "…"}, {"photo_id": "…"}]}`: **202** con
   `status: "generating"`. Las páginas se arman después de responder: a los
   pocos segundos `GET …/memories/{memory_id}` dice `"ready"` y
   `page_count`. Solo fotos da un `collage` de una página; con algún texto,
   un `book` con **una página por foto**: los textos sueltos se reparten
   parejo entre las fotos, debajo de cada una (con el ejemplo, 2 páginas).
   Si no caben, la foto se achica y lo que sobra sigue en otra página. Sin
   fotos, una página por texto (RN-95).
2. **Permisos:** la editora genera; la lectora: **403**; la cuenta que no es
   miembro: **404**. Sin elementos, más de 10 fotos, un título vacío o un
   elemento de otro álbum: **422** `invalid_memory`.
3. **Ver:** `GET …/memories` (de a 30, también la lectora) y
   `GET …/memories/{memory_id}/pages/1/file` (JPEG de 1440 × 1800) o
   `…/pages/1/thumbnail` (480 px). `GET /api/v1/albums/{id}` trae
   `memory_count`.
4. **Borrar:** `DELETE …/memories/{memory_id}`: **204** para la dueña o la
   editora que lo generó; la editora en uno de la dueña: **403**. Se borran
   también sus páginas de MinIO (carpeta `memories/`).

Las páginas que quedan en MinIO sin recuerdo las borra la API junto con las
fotos, cada `STORAGE_CLEANUP_INTERVAL_MINUTES`.

### Leer la política de privacidad

`GET /api/v1/legal/privacy-policy` (sin **Authorize**): **200** con
`{"version": "2026-11-borrador", "text": "# Política de privacidad..."}`. La
versión es la de `PRIVACY_POLICY_VERSION` y es la misma que se guarda en
`privacy_consent` al registrarse (RN-50). El texto vive en
`app/modules/auth/adapters/services/privacy_policies/<versión>.md`; si
`PRIVACY_POLICY_VERSION` nombra una versión sin archivo, la API no arranca y
`docker compose logs api` dice qué archivo falta. Hoy es un **borrador no
revisado por un abogado** (D84).

## Ver las tablas con DBeaver

Con Docker levantado (`db` en **healthy**):

1. En DBeaver: **Database → New Database Connection** → **PostgreSQL** →
   Next.
2. Llena la conexión con los valores del `.env`:

   | Campo | Valor |
   |---|---|
   | Host | `127.0.0.1` |
   | Port | `5433` (no 5432) |
   | Database | `memories` |
   | Username | `memories` |
   | Password | `cambiame` |

   Son los valores por defecto de `.env.example`, solo para tu PC. Si cambiaste
   `POSTGRES_PASSWORD` en tu `.env`, usa esa.
3. **Test Connection.** La primera vez DBeaver pide descargar el driver de
   PostgreSQL: acepta con **Download**. Cuando diga "Connected", pulsa
   **Finish**.
4. Las tablas están en `memories` → Databases → `memories` → Schemas →
   **public** → **Tables**: las 16 del modelo más `alembic_version`. Para ver
   el diagrama con las relaciones: clic derecho en `public` → **View Diagram**.

- **No crees ni cambies tablas desde DBeaver.** Todo cambio de esquema va en
  una migración de Alembic; si no, tu base deja de coincidir con la de los
  demás. Mirar datos y hacer consultas, sin problema.
- La base `memories_test` la crean y la borran las pruebas: no trabajes en ella.
- "Connection refused": Docker no está levantado o el puerto no es 5433.
- **`pytest` se queda pegado en la primera prueba** (y al cortarlo con
  `Ctrl+C` sale `psycopg\connection.py`): tu `.env` usa `localhost` en
  `DATABASE_URL` o `TEST_DATABASE_URL`. En Windows cada conexión a `localhost`
  espera unos 2 s probando IPv6. Cambia `localhost` por `127.0.0.1` en esas
  dos líneas (o vuelve a copiar `.env.example`).
  "password authentication failed": la contraseña no coincide con tu `.env`.

## Cada vez que bajes cambios de `main`

Después de un **Pull origin** en `main`:

1. Si el PR cambió `.env.example`, vuelve a copiarlo:
   `Copy-Item .env.example .env -Force` (y repite tus contraseñas si las
   cambiaste).
2. Con `(.venv)` activo: `pip install -r requirements-dev.txt`
3. `docker compose up -d --build`
4. `docker compose exec api alembic upgrade head`
5. `pytest`

Si alguno falla, lo más probable es que te saltaste el paso 1.

**Si el PR cambió la migración `0001`** (lo dice su descripción): hasta el
primer despliegue el esquema se corrige en la misma `0001` (D64), así que tu
base local tiene que recrearse. En lugar del paso 4:

```powershell
docker compose exec api alembic downgrade base
docker compose exec api alembic upgrade head
```

Esto borra las tablas y los datos de prueba de tu base local y la vuelve a
crear con el esquema nuevo. También borra tu superusuario: créalo de nuevo
desde tu `superusers.json`:

```powershell
docker compose exec api python -m app.modules.auth.frameworks.seed_superusers
```

### Limpiar la base local y empezar de cero

Borra todas las cuentas, sesiones y datos de prueba de **tu** Docker local
(también MinIO, Mailpit y Redis). Después quedan solo los superusuarios de tu
`superusers.json`:

```powershell
docker compose down -v
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.modules.auth.frameworks.seed_superusers
```

No afecta a nadie más: cada integrante tiene su propia base.

Nunca hagas merge ni commits en `main` desde tu PC: `main` solo se actualiza
con Pull. Para trabajar, crea tu rama (ver [Cómo contribuir](#cómo-contribuir)).

## Calidad: lint y pruebas

Windows (PowerShell), desde la carpeta del repositorio:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
lint-imports
mypy
pytest
```

macOS o Linux: igual, pero `python3.12 -m venv .venv` y
`source .venv/bin/activate`.

Las pruebas de la base (`tests/db/`) necesitan PostgreSQL: levántalo con
`docker compose up -d db` y deja `TEST_DATABASE_URL` en tu `.env` (viene en
`.env.example`). Usan una base aparte, `memories_test`, que se borra y se crea en
cada corrida: nunca tocan tus datos. Si la base no está levantada, esas pruebas
se saltan con un aviso (en el CI, en cambio, fallan).

El CI de GitHub Actions corre lo mismo en cada Pull Request, contra
PostgreSQL 18.

## Entorno local (Docker)

Levanta la API, PostgreSQL 18, MinIO (con el bucket de fotos ya creado),
Mailpit y Redis.

```powershell
copy .env.example .env      # la primera vez; luego cambia las contraseñas
docker compose up -d --build
docker compose ps           # api, db, minio, mailpit y redis deben decir "healthy"
```

| Servicio | Dónde |
|---|---|
| API | http://localhost:8001/health · documentación en http://localhost:8001/docs |
| PostgreSQL | `127.0.0.1:5433` (usuario, clave y base del `.env`) |
| Consola de MinIO | http://localhost:9011 |
| API S3 de MinIO | http://localhost:9010 |
| Mailpit (correos) | http://localhost:8025 · SMTP en `127.0.0.1:1025` |
| Redis (límite de intentos) | `127.0.0.1:6380` · clave `REDIS_PASSWORD` del `.env` |

- Ver los logs: `docker compose logs -f`
- Apagar: `docker compose down` (los datos se conservan)
- Borrar también los datos: `docker compose down -v` (¡no se puede deshacer!)

### Migraciones de la base

La primera vez, y cada vez que entre una migración nueva:

```powershell
docker compose exec api alembic upgrade head
docker compose exec api alembic current     # debe decir "(head)"
```

Para deshacer la última migración: `docker compose exec api alembic downgrade -1`
(borra tablas y sus datos; úsalo solo en tu entorno local).

La API se recarga sola cuando guardas un archivo de `app/`. Si cambias
`requirements.txt` o el `Dockerfile`, vuelve a ejecutar
`docker compose up -d --build`.

### Si falla con "ports are not available"

Otro programa ya usa ese puerto en tu PC. Revisa, en este orden:

1. **Contenedores viejos** (por ejemplo, del código anterior):
   `docker ps -a`. Si ves alguno que no es de este proyecto usando los mismos
   puertos, detenlo y bórralo desde Docker Desktop o con
   `docker rm -f <nombre>`.
2. **Otro PostgreSQL instalado en Windows** en el puerto 5433:
   `netstat -ano | findstr :5433`. Detén ese servicio o cambia
   `POSTGRES_HOST_PORT` en tu `.env`.
3. Lo mismo vale para los demás puertos del `.env` (8001, 9010, 9011, 1025,
   8025, 6380). Redis usa 6380 para no chocar con otro Redis en 6379.

## API sin Docker (opcional)

Con el entorno virtual activado y la base levantada por Docker:

```powershell
pip install -r requirements-dev.txt
uvicorn app.main:create_app --factory --reload
```

Lee la configuración de tu `.env` y queda en http://localhost:8000.

## Cómo contribuir

1. Crea tu rama desde `main`: `feat/…`, `fix/…`, `chore/…` o `docs/…`.
2. Si es una funcionalidad nueva, primero el spec en `specs/<feature>/`.
3. Abre un Pull Request hacia `main` y completa la plantilla.
4. Revisa tu propio diff y, cuando el CI pase, fusiona tu PR.

`main` está protegido: no acepta push directo, force push ni borrado.
