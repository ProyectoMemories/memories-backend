# Spec: users — Tareas

Ramas: `feat/users-me` (U1) y `feat/users-edit-profile` (U2). Un commit por tarea; `/check` en verde antes de cada
commit.

## U1 · Ver mi perfil (`GET /api/v1/users/me`)

- [x] Estructura del módulo `users` y contratos de import-linter (capas, entidades puras, casos de uso sin HTTP ni SQL, frontera con `auth`) · `lint-imports` en verde
- [x] `Profile` (entidad) y `GetMyProfile` con el puerto `ProfileGateway` · tests del interactor con un doble
- [x] `ProfileRecord` y `SqlProfileGateway` sobre `app_user` · test contra PostgreSQL
- [x] Controller `GET /api/v1/users/me` con `CurrentUser`, presenter y composición en `main.py` · tests de la API, incluido "dos cuentas, cada una ve solo lo suyo"
- [x] README y guía del backend en Drive: endpoint nuevo y cómo probarlo
- [x] Prueba manual en `/docs` contra el Docker local

## U2 · Editar mi perfil (`PATCH /api/v1/users/me` y `PATCH /api/v1/auth/username`, D83)

- [x] `Name` a `shared/adapters/request_fields.py`; auth lo usa desde ahí · las pruebas del registro siguen en verde
- [x] `Profile.rename()` y `UpdateMyProfile`, con `get_for_update` y `save` en el puerto · tests del interactor con un doble
- [x] `SqlProfileGateway.get_for_update` y `save` (solo los nombres) · test contra PostgreSQL
- [x] `PATCH /api/v1/users/me` con `UpdateProfileRequest` · tests de la API, incluidos RN-71 y dos cuentas
- [x] `User.change_username()` y `ChangeUsername`; `save` del gateway con `flush` y `UsernameTakenError` · tests del interactor y del gateway
- [x] `PATCH /api/v1/auth/username` con límite de intentos · tests de la API, incluidos dos cuentas y login con el usuario nuevo
- [x] README y guía del backend en Drive: endpoints nuevos y cómo probarlos
- [x] Prueba manual en `/docs` contra el Docker local

## U3 · Desactivar mi cuenta (`POST /api/v1/auth/account/deactivate`, RF-25, RN-68)

- [x] `ensure_current_password` y "Cambiar contraseña" usándolo · las pruebas de cambiar contraseña siguen en verde
- [x] `User.deactivate()` · test de la entidad
- [x] `DeactivateAccount` · tests del interactor con dobles
- [x] `POST /api/v1/auth/account/deactivate` con límite de intentos y borrado de la cookie · tests de la API (tokens viejos, reactivar con el login, dos cuentas, 409 al registrarse)
- [x] README y guía del backend en Drive: endpoint nuevo y cómo probarlo
- [x] Prueba manual en `/docs` contra el Docker local

## U4 · Eliminar mi cuenta (`POST /api/v1/auth/account/delete` y la purga, RF-26, RN-14, RN-15, D88)

- [x] `User.request_deletion(now)` · test de la entidad
- [x] `DeleteAccount` · tests del interactor con dobles (también cancelar con el login y los 30 días)
- [x] `POST /api/v1/auth/account/delete` con límite de intentos y borrado de la cookie · tests de la API (registrarse con su usuario después de la purga está en `tests/modules/auth/frameworks`)
- [x] `PurgeDeletedAccounts` y `delete_pending_deletion_before` · tests del interactor y del gateway contra PostgreSQL
- [x] Comando `python -m app.modules.auth.frameworks.purge_accounts` · test del comando
- [x] Purga automática en la API cada `ACCOUNT_PURGE_INTERVAL_MINUTES` (en `.env.example`) · test de la tarea
- [x] README y guía del backend en Drive: endpoint, purga y cómo probarlos
- [x] Prueba manual en `/docs` y con el comando contra el Docker local

## U5a · Superusuarios desde un archivo local (`feat/users-superuser`, D28, D90)

- [x] `is_superuser` en `User` y en el mapeo; `create_superuser`, `promote_to_superuser` y `demote_superuser` · tests de la entidad
- [x] Validar cada entrada con las reglas del registro: el formato con los tipos de `requests.py` (`superusers_file.py`) y la edad y la contraseña en el caso de uso · tests del lector y del interactor
- [x] `SeedSuperusers` con `get_by_email` y `list_superusers` · tests del interactor y del gateway contra PostgreSQL
- [x] Lectura de `superusers.json`, comando `seed_superusers` y arranque de la API (`SUPERUSERS_FILE`) · tests del comando y del arranque
- [x] `superusers.example.json`, `.gitignore`, `docker-compose.yml` (montaje y `SUPERUSERS_FILE`), CI y README ("Superusuarios" y "Limpiar la base local")
- [x] Guía del backend en Drive y D90 en el 01; prueba manual con `docker compose down -v`

## U5b · Lista de cuentas y suspensión (`/api/v1/admin/accounts`, RF-15, RN-02, RN-16, RN-17, D91)

- [x] `User.suspend` y `User.lift_suspension` · tests de la entidad
- [x] `require_superuser` (404 para quien no lo es) · tests de la API con una cuenta normal
- [x] `ListAccounts` y `UserGateway.list_accounts` (cursor y búsqueda) · tests contra PostgreSQL
- [x] `GET /api/v1/admin/accounts` · tests de la API (páginas, búsqueda, campos)
- [x] `SuspendAccount` con `revoke_all` y el correo en segundo plano; `LiftSuspension` · tests del interactor
- [x] `POST …/suspend` y `…/unsuspend` · tests de la API (401 de tokens viejos, 403 en el login, 409, idempotencia, Mailpit)
- [x] `is_superuser` en `GET /users/me` · test de la API
- [x] README y guía del backend en Drive; D91 en el 01; prueba manual en `/docs`

## U5c · Filtros y suspender sin verificar (`feat/admin-filters-unverified`, RF-15, D92)

- [x] Modelo físico v1.6: `ck_app_user_verified` acepta `suspended`; `0001` editada (D64) · test de la restricción
- [x] Suspender y levantar una cuenta sin verificar · tests del interactor y de la API
- [x] Filtros `status` y `superuser` en `GET /api/v1/admin/accounts` (`AccountFilter`) · tests del gateway, del interactor y de la API
- [x] Una cuenta suspendida sin verificar no recibe el correo de suspensión ni el rol de `seed_superusers` (`User.has_verified_email`) · tests con dobles y contra PostgreSQL
- [x] README, guía del backend, v1.6 en Drive y D92 en el 01
