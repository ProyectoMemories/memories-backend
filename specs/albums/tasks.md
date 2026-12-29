# Spec: albums — Tareas

Rama de A1: `feat/albums-crud`. Un commit por tarea; `/check` en verde antes
de cada commit. Las tareas de A2 a A5 se escriben al aprobar su diseño.

## A1 · Mis álbumes (RF-06)

- [x] Estructura del módulo `albums` y contratos de import-linter (capas, entidades puras, casos de uso sin HTTP ni SQL, solo `CurrentUser` de `auth`, `auth` y `users` no dependen de `albums`) · `lint-imports` en verde
- [x] Entidad `Album` (categoría, fechas, largos, `create` y `edit`) y sus errores · tests de la entidad
- [x] Puerto `AlbumGateway` y casos de uso `CreateAlbum`, `ListMyAlbums`, `GetAlbum`, `UpdateAlbum` y `DeleteAlbum` · tests de los interactores con dobles
- [x] `AlbumRecord`, `AlbumMemberRecord` y `SqlAlbumGateway` (con `find_for_user`, la lista por páginas y el índice único → `AlbumNameTakenError`) · tests contra PostgreSQL
- [x] Controller `/api/v1/albums` (POST, GET lista, GET, PATCH, DELETE), presenter y composición en `main.py` · tests de la API, incluidas las de acceso entre cuentas (RNF-02)
- [x] README y guía del backend en Drive: módulo nuevo, endpoints y cómo probarlos en `/docs`
- [x] D93 registrada en el 01 (aprobada por Victor el 2026-12-10)
- [x] Prueba manual en `/docs` contra el Docker local

## A2 · Etiquetas (RF-29)

Rama `feat/albums-tags`. Cambia la migración `0001` (D94): cada integrante
recrea su base local.

- [x] D94 en el 01 y RN-72 a RN-74 en el 05 (aprobadas por Victor el 2026-12-10)
- [x] Modelo v1.7 en la `0001`: `ck_tag_name_lowercase` y el trigger que borra etiquetas sin uso · tests del trigger contra PostgreSQL (quitar, borrar el álbum, purgar la cuenta)
- [x] Entidad `TagName` y `AlbumTag.can_remove` (RN-41, RN-72, RN-73) · tests de la entidad
- [x] Puerto `TagGateway` y casos de uso `AddAlbumTag` y `RemoveAlbumTag`; `GetAlbum` con etiquetas · tests con dobles
- [x] `TagRecord`, `AlbumTagRecord` y `SqlTagGateway` (insertar sin fallar a la vez, reintento ante la carrera) · tests contra PostgreSQL
- [x] `POST /albums/{id}/tags`, `DELETE /albums/{id}/tags/{name}` y `tags` en el detalle · tests de la API con dos cuentas (RNF-02)
- [x] README y guía del backend en Drive; Lista de requisitos (RF-29 en curso)
- [x] Prueba manual en `/docs` contra el Docker local

## A2b · Tope de etiquetas (RF-29, RN-75)

Rama `feat/albums-tag-limit`. No cambia la `0001` ni `.env.example`. Spec
aprobada por Victor el 2026-12-11.

- [x] D95 en el 01 y RN-75 en el 05 (aprobadas por Victor el 2026-12-11)
- [x] `ALBUM_TAG_LIMIT`, `check_room_for` y `TooManyTagsError` · tests de la entidad
- [x] `AddAlbumTag` revisa el tope antes de agregar · tests con dobles (incluye lector con 10)
- [x] 422 `too_many_tags` en el POST y en el OpenAPI · tests de la API contra PostgreSQL
- [x] README y guía del backend en Drive
- [x] Hallazgos del reviewer: prueba del bloqueo contra PostgreSQL, otra cuenta con 10 (404) y el orden de los errores en design §8.1
- [x] Prueba manual en `/docs` contra el Docker local

## A3 · Invitaciones (RF-07, RF-21, RN-28)

Rama `feat/albums-members`. No cambia la `0001` ni `.env.example`. Spec
aprobada por Victor el 2026-12-11 (D96, P1 a P8).

- [x] D96 en el 01 y RN-76 a RN-80 en el 05
- [x] Entidad `Invitation`, tope de 10 personas y sus errores · tests de la entidad
- [x] Puertos (`member_ports.py`), `InvitationMailer` y casos de uso `InviteMember`, `ListInvitations` y `RevokeInvitation` · tests con dobles
- [x] Puertos y casos de uso `PreviewInvitation` y `AcceptInvitation` · tests con dobles
- [x] `AlbumInvitationRecord`, `PersonRecord`, gateways y `SecretInvitationTokens` · tests contra PostgreSQL (incluye el bloqueo al aceptar)
- [x] Límite de 10 invitaciones por minuto por cuenta (segundo contador de D77) · tests
- [x] Controller de invitaciones, presenter y composición · tests de la API con tres cuentas (RNF-02)
- [x] README y guía del backend en Drive; Lista de requisitos (RF-07 y RF-21 en curso)
- [x] Prueba manual en `/docs` y Mailpit contra el Docker local

## A3b · Miembros (RF-27, RF-32, RN-27, RN-69, RN-70)

Rama `feat/albums-members-manage`. No cambia la `0001` ni `.env.example`.
Requisitos aprobados con D96; diseño (§10) aprobado por Victor el 2026-12-11.

- [x] Errores `owner_role_fixed`, `owner_cannot_leave` y `member_not_found` · tests
- [x] `AlbumMember` y `MemberGateway` (`list_of`, `get`, `set_role`, `remove`) en los puertos; `ListMembers` y `ChangeMemberRole` · tests con dobles
- [x] `RemoveMember`, `LeaveAlbum` y el correo "salió" (`InvitationMailer.left`) · tests con dobles
- [x] `SqlMemberGateway` con las cuatro · tests contra PostgreSQL
- [x] `list_for_user` con `UNION ALL` y el dueño (`AlbumListItem`) · tests del gateway y de `ListMyAlbums`
- [x] Controller de miembros, presenters, `owner` en la lista y composición · tests de la API con tres cuentas (RNF-02)
- [x] README y guía del backend en Drive; Lista de requisitos (RF-27 y RF-32 en curso)
- [x] Prueba manual en `/docs` y Mailpit contra el Docker local

## A4a · Fotos y portada (RF-11, RF-06, RN-23, RN-24, RN-37 a RN-39, RN-54, RN-62)

Rama `feat/albums-photos`. **Cambia la `0001`** (modelo v1.8, D98) y
`.env.example` (variables S3 y la limpieza periódica). Requisitos y diseño
(§11) aprobados por Victor el 2026-12-15 (D97, D98).

- [x] D97 y D98 en el 01, RN-81 en el 05 y memories-physical-v1.8.sql en Drive
- [x] Modelo v1.8 en la `0001` y CLAUDE.md al día · test de `ck_photo_unknown_day_first`
- [x] `boto3` y `Pillow` fijados; variables S3 en la configuración, `.env.example` y `docker-compose.yml`
- [x] Entidad `Photo` y `PhotoDate`, y los errores nuevos · tests de la entidad
- [x] Puertos (`photo_ports.py`) y `UploadPhoto`, `ListPhotos`, `GetPhotoFile`, `DeletePhoto` · tests con dobles
- [x] `SetCoverPhoto`, `UploadCover`, `RemoveCover`, `GetCover`; `DeleteAlbum` borra los archivos · tests con dobles
- [x] `PillowPhotoInspector` y `S3PhotoStorage` · tests con archivos reales y contra MinIO (también en el CI)
- [x] `SqlPhotoGateway` y la portada en el gateway del álbum · tests contra PostgreSQL
- [x] Controllers de fotos y portada, presenters, `cover` en las respuestas y composición · tests de la API con cuatro cuentas (RNF-02)
- [x] `CleanUpStorage`, la tarea periódica y el comando · tests
- [x] README y guía del backend en Drive; Lista de requisitos (RF-11 y RF-06 en curso)
- [x] Prueba manual en `/docs` contra el Docker local

## A4b · Lugar de las fotos y editar la fecha (RF-18, RF-11, RN-34, RN-35, RN-83, RN-84)

Rama `feat/albums-location`. **No cambia la `0001`.** Cambia
`.env.example` (`GEOCODER_BASE_URL`, `GEOCODER_CONTACT`). Requisitos y
diseño (§12) aprobados el 2026-12-17.

- [x] D99 en el 01, RN-83 y RN-84 en el 05 (al aprobar)
- [x] `PhotoLocation` y `Photo.location`; `Place`; errores nuevos · tests de la entidad
- [x] `photo_to_change`; `UpdatePhoto` y el lugar en `UploadPhoto` · tests con dobles
- [x] `SqlPhotoGateway` lee y guarda el lugar; `update` · tests contra PostgreSQL
- [x] `PATCH` de la foto, lugar en el multipart y `location` en `PhotoResponse` · tests de la API por rol (RNF-02)
- [x] Puertos `Geocoder` y `PlaceCache`; `SearchPlaces` y `ReversePlace` con caché y tope global · tests con dobles
- [x] `NominatimGeocoder` (urllib) y `RedisPlaceCache` · tests con un servidor HTTP falso y contra Redis
- [x] `/places` y `/places/reverse`, límite por cuenta y configuración (`GEOCODER_*`) · tests de la API
- [x] README, `.env.example`, guía del backend en Drive y Lista de requisitos (RF-18 y RF-11 en curso)
- [ ] Prueba manual en `/docs` contra el Docker local


## A4d · Fecha flexible de las fotos (RF-11, RF-33, D101, D102, RN-85, RN-86)

Rama `feat/albums-flexible-date`. **Cambia la `0001`** (v1.9). No cambia
`.env.example`. Requisitos y diseño (§13) aprobados el 2026-12-17.

- [x] RN-85 y RN-86 en el 05, y el modelo v1.9 en Drive (al aprobar)
- [x] `0001` v1.9 y `PhotoRecord` · tests de los `CHECK` contra PostgreSQL
- [x] `PhotoDate` con `DatePrecision` · tests de la entidad
- [x] `UploadPhoto` y `UpdatePhoto` con el año como mínimo (P4) · tests con dobles
- [x] `SqlPhotoGateway` guarda y lee el nivel · tests contra PostgreSQL
- [x] `PillowPhotoInspector.clean` en fotos y portada (P5) · tests con archivos con EXIF
- [x] Multipart, `PATCH` y `PhotoResponse` · tests de la API por rol (RNF-02)
- [x] README, guía del backend en Drive y Lista de requisitos (RF-11 y RF-33 en curso)
- [ ] Prueba manual en `/docs` contra el Docker local

## A4e · Orden de las fotos (RF-34, RN-87, RN-88)

Rama `feat/albums-photo-order`. **Cambia la `0001`** (v1.10). No cambia
`.env.example`. Requisitos y diseño (§14) aprobados el 2026-12-20 (D103).

- [x] D103 en el 01, RN-87 y RN-88 en el 05, RF-34 en la Lista y el modelo v1.10 en Drive (al aprobar)
- [x] `0001` v1.10, `AlbumRecord` y `PhotoRecord` · tests de los `CHECK` y del `UNIQUE` diferible contra PostgreSQL
- [x] `PhotoOrder`, `Album.change_photo_order` y `photo_arrangement.py` · tests de la entidad
- [x] `UploadPhoto` pone la posición al final con el álbum bloqueado · tests con dobles y contra PostgreSQL
- [x] `SqlPhotoGateway.list_of` con los cuatro órdenes y el cursor con el modo · tests contra PostgreSQL
- [x] `ArrangePhotos` y `PUT …/photos/order` · tests con dobles y de la API por rol (RNF-02)
- [x] `photo_order` en `PATCH /albums/{id}` y `AlbumResponse` · tests de la API
- [x] README, guía del backend en Drive y Lista de requisitos (RF-34 en curso)
- [x] Prueba manual: ya no aplica, la reemplazó la A4e revisada (D104)

## A4e revisada · Un solo orden, arrastrando (D104)

Rama `feat/albums-single-photo-order`. **Cambia la `0001`** (v1.11). No
cambia `.env.example`. Victor aprobó la revisión el 2026-12-20 (D104):
reemplaza los modos de D103 y RN-87, y ajusta RN-88.

- [x] D104 en el 01, RN-89 en el 05 (reemplaza RN-87 y ajusta RN-88) y el modelo v1.11 en Drive
- [x] `0001` v1.11 (sin `photo_order`, con `order_version`) y `AlbumRecord` · tests de los `CHECK` contra PostgreSQL
- [x] `Album.order_version`, `photos_arranged()` y `can_arrange_photos(role)` sin modos · tests de la entidad
- [x] `SqlPhotoGateway.list_of` por `position` y el cursor con `order_version` · tests contra PostgreSQL y del cursor
- [x] `ArrangePhotos` para dueño y editor, que sube `order_version`; `ListPhotos` con 409 `photo_order_changed` · tests con dobles
- [x] Sin `photo_order` en `PATCH /albums/{id}` ni en `AlbumResponse` · tests de la API por rol (RNF-02)
- [x] README, guía del backend en Drive y CLAUDE.md (modelo v1.11)
- [x] Prueba contra el Docker local: desde la app de Victor y el recorrido en Chrome del frontend (2026-12-21)

## A4c · Descargar fotos (RF-28, D105)

Rama `docs/albums-download`. No cambia la `0001` ni `.env.example`. Sin
cambios en la API: la app usa `GET …/photos/{photo_id}/file`.

- [x] A4c en `requirements.md` (sin endpoint nuevo, permisos de RN-05)
- [x] Prueba de que el dueño, el editor y el lector descargan la foto (la de 404 para quien es de fuera ya estaba) · `test_photos_api.py`

## A5 · Descripciones (RF-10, D106)

Rama `feat/albums-descriptions`. No cambia la `0001` ni `.env.example`.
Requisitos y diseño (§15) aprobados el 2026-12-27 (D106, RN-90 y RN-91).

- [x] D106 en el 01 y RN-90 y RN-91 en el 05 (al aprobar)
- [x] `Description`, `description_text` y sus permisos · tests de la entidad
- [x] `DescriptionRecord` y `SqlDescriptionGateway` (lista con cursor, upsert por foto, conteo) · tests contra PostgreSQL
- [x] La foto trae su descripción en la misma consulta · tests del gateway de fotos
- [x] Interactores: escribir, ver, poner el de una foto, cambiar y borrar · tests con dobles
- [x] `standalone_description_count` en el álbum · tests con dobles
- [x] `description_controller.py`, `PUT …/photos/{id}/description` y `description` en las fotos · tests de la API por rol (RNF-02)
- [x] README, guía del backend en Drive y Lista de requisitos (RF-10 en curso)
- [ ] Prueba manual en `/docs` contra el Docker local

## A5b · Ordenar los textos sueltos (RF-10, D109)

Rama `feat/albums-text-order` (después de M1b). **Cambia la `0001`**; no
cambia `.env.example`.

- [x] Spec aprobada (Pt1 a Pt4) · D109 en el 01, RN-94 en el 05, RF-35 en la Lista y el modelo v1.12 en Drive
- [x] `0001`: `description.position` y `album.text_order_version` · tests contra PostgreSQL (restricciones)
- [x] Gateway: posición al escribir, lista por posición con cursor y guardar el orden · tests contra PostgreSQL
- [x] Interactor `ArrangeTexts` (rol, lista completa, 409/422) · tests con dobles
- [x] `PUT …/descriptions/order` y el 409 del cursor · tests de la API por rol (RNF-02)
- [ ] README, Guía del backend en Drive y Lista de requisitos
- [ ] Prueba manual en `/docs` contra el Docker local
