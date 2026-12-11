# Spec: albums — Tareas

Rama de A1: `feat/albums-crud`. Un commit por tarea; `/check` en verde antes
de cada commit. Las tareas de A2 a A5 se escriben al aprobar su diseño.

## A1 · Mis álbumes (RF-06)

- [x] Estructura del módulo `albums` y contratos de import-linter (capas, entidades puras, casos de uso sin HTTP ni SQL, solo `CurrentUser` de `auth`, `auth` y `users` no dependen de `albums`) · `lint-imports` en verde
- [ ] Entidad `Album` (categoría, fechas, largos, `create` y `edit`) y sus errores · tests de la entidad
- [ ] Puerto `AlbumGateway` y casos de uso `CreateAlbum`, `ListMyAlbums`, `GetAlbum`, `UpdateAlbum` y `DeleteAlbum` · tests de los interactores con dobles
- [ ] `AlbumRecord`, `AlbumMemberRecord` y `SqlAlbumGateway` (con `find_for_user`, la lista por páginas y el índice único → `AlbumNameTakenError`) · tests contra PostgreSQL
- [ ] Controller `/api/v1/albums` (POST, GET lista, GET, PATCH, DELETE), presenter y composición en `main.py` · tests de la API, incluidas las de acceso entre cuentas (RNF-02)
- [ ] README y guía del backend en Drive: módulo nuevo, endpoints y cómo probarlos en `/docs`
- [x] D93 registrada en el 01 (aprobada por Victor el 2026-12-10)
- [ ] Prueba manual en `/docs` contra el Docker local
