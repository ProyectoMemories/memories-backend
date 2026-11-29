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
- [ ] README y guía del backend en Drive: endpoints nuevos y cómo probarlos
- [ ] Prueba manual en `/docs` contra el Docker local
