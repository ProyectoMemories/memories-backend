# Spec: albums — Requisitos

- Módulo: `albums` (álbumes, con sus fotos y descripciones: D13, 04-arquitectura §2)
- Requisitos: RF-06 (gestión de álbum), RF-29 (etiquetas), RF-07, RF-21,
  RF-27 y RF-32 (miembros e invitaciones), RF-11, RF-18 y RF-28 (fotos),
  RF-10 (descripciones) y la parte de los roles del álbum de RF-02 (Lista de
  requisitos)
- Reglas vigentes: RN-03, RN-05 (jerarquía y permisos), RN-20 (campos), RN-21
  (nombre único por dueño), RN-22 y RN-63 (categoría), RN-23 y RN-24
  (portada), RN-25 y RN-66 (fecha), RN-26 (borrar el álbum borra sus
  recuerdos), RN-36 (largos), RN-14 y RN-68 (cuentas eliminadas o
  desactivadas)
- Decisiones: D9, D13, D18, D29, D35, D39, D44, D46, D60, D63, D69, D78, D93,
  D94
- Modelo físico: memories-physical-v1.7.sql (tablas `album`, `album_member`,
  `album_invitation`, `tag`, `album_tag`, `photo`, `description`). A1 no
  cambió el modelo; A2 lo pasa a la v1.7 (D94: etiquetas en minúsculas y
  borrar las que nadie usa).
- Estado: A1 **hecha** (D93; backend PR #40, frontend PR #30). A2 y A2b
  **hechas** (D94, D95, RN-72 a RN-75; backend PR #41 y #42, frontend PR #31
  y #32). A3 y A3b (miembros) **aprobadas** por Victor el 2026-12-11 (D96). A4 y A5: por detallar.

Entregas (un PR del backend y luego uno del frontend por cada una, D78):

- **A1 · Mis álbumes** (RF-06): crear, listar, ver, editar y borrar un álbum.
  Sin portada: se elige entre las fotos o se sube una imagen, así que llega
  con A4.
- **A2 · Etiquetas** (RF-29, RN-05, RN-41, RN-53 y las reglas nuevas de
  abajo): poner y quitar etiquetas en un álbum y verlas en él. Buscar por
  etiqueta es RF-19, después.
- **A3 · Invitaciones** (RF-07, RF-21, RN-04, RN-05, RN-28): el dueño
  invita por correo como editor o lector, ve las invitaciones pendientes y
  las cancela; quien la recibe la acepta y entra al álbum.
- **A3b · Miembros** (RF-27, RF-32, RN-27, RN-69, RN-70): ver los miembros,
  cambiar el rol, sacar a alguien y salir del álbum. Con A3 y A3b cierra
  RF-02 y RF-07.
- **A4 · Fotos y portada** (RF-11, RF-18, RF-28, RN-23, RN-24, RN-37 a
  RN-40, RN-55, RN-62, RN-64), con el almacenamiento S3 (MinIO en local,
  D46, D63). D97 la parte en tres:
  - **A4a · Fotos y portada** (RF-11 y la portada de RF-06): subir, ver y
    borrar fotos y elegir la portada. Aprobada (D97, D98).
  - **A4b · Ubicación y mapa** (RF-18, RN-34, RN-35) y editar la fecha y el
    lugar de una foto. Aprobado el 2026-12-17 (abajo).
  - **A4c · Descargar fotos** (RF-28, RN-40). Aprobada el 2026-12-27 (D105): sin cambios en la API (abajo).
- **A5 · Descripciones** (RF-10, RN-36, RN-54, RN-64). Aprobada el 2026-12-27 (D106, abajo). Sin cambios en el modelo.

---

## HU-01 Crear un álbum (RF-06, A1)

Como persona con sesión iniciada, quiero crear un álbum para guardar en él mis
fotos y descripciones.

- **Dado** un nombre, una categoría base (Familia, Amigos, Pareja, Viajes,
  Celebraciones, Estudios, Trabajo o Personal) y, si quiero, una descripción y
  una fecha, **cuando** creo el álbum, **entonces** queda guardado, soy su
  dueño y recibo sus datos (RN-03, RN-20, RN-22).
- **Dado** una categoría personalizada en vez de una base, **cuando** creo el
  álbum, **entonces** se guarda esa categoría solo en este álbum (RN-22,
  RN-63). Si mando las dos, o ninguna, recibo 422.
- **Dado** un nombre que ya usé en otro de mis álbumes, aunque cambien las
  mayúsculas o los espacios a los lados, **cuando** creo el álbum, **entonces**
  recibo 409 `album_name_taken` (RN-21). Otra cuenta sí puede usar ese nombre.
- **Dado** una fecha única, **cuando** creo el álbum, **entonces** se guarda
  como fecha de inicio sin fecha de fin. **Dado** un rango, **entonces** se
  guardan las dos (RN-25). Si la fecha de fin es anterior a la de inicio, o
  mando fin sin inicio, recibo 422. Si inicio y fin son el mismo día, queda
  como fecha única.
- **Dado** un nombre vacío o de más de 100 caracteres, una categoría
  personalizada vacía o de más de 50, o una descripción de más de 500,
  **cuando** creo el álbum, **entonces** recibo 422 (RN-36, D39). El nombre y
  la categoría se guardan sin los espacios de los lados.
- **Dado** que no tengo sesión, **cuando** creo un álbum, **entonces** recibo
  401, como en el resto de la API (D56).

## HU-02 Ver mis álbumes (RF-06, A1)

Como persona con sesión iniciada, quiero ver la lista de mis álbumes para
entrar a uno.

- **Dado** que tengo álbumes, **cuando** pido la lista, **entonces** recibo
  los álbumes de los que soy dueño y, desde A3, también aquellos de los que soy
  miembro. Cada uno indica mi rol (`owner`, `editor` o `viewer`, RN-03).
- **Dado** muchos álbumes, **cuando** pido la lista, **entonces** llegan de a
  20 (hasta 100), del más nuevo al más antiguo (por fecha de creación), y
  la siguiente página se pide con el `next_cursor` de la anterior, sin repetir
  ni saltar álbumes.
- **Dado** dos cuentas, **cuando** cada una pide su lista, **entonces** ninguna
  ve los álbumes de la otra (RNF-02, D9).
- **Dado** que no tengo álbumes, **cuando** pido la lista, **entonces** recibo
  una lista vacía.

## HU-03 Ver un álbum (RF-06, A1)

- **Dado** un álbum mío (o del que soy miembro, desde A3), **cuando** lo pido
  por su id, **entonces** recibo sus datos y mi rol.
- **Dado** el id de un álbum de otra cuenta, o uno que no existe, **cuando** lo
  pido, **entonces** recibo 404 `not_found`, sin decir si existe (D60).

## HU-04 Editar un álbum (RF-06, RN-05, A1)

Como dueño, quiero corregir los datos de mi álbum.

- **Dado** un álbum mío, **cuando** cambio el nombre, la categoría, la
  descripción o la fecha, **entonces** se guardan solo los campos que mando y
  recibo el álbum actualizado. Mandar `null` en la descripción o en la fecha la
  borra.
- **Dado** el cambio, **cuando** lo guardo, **entonces** se aplican las mismas
  reglas que al crear: nombre único (409 `album_name_taken`), una sola
  categoría, largos y fechas válidas (422). La categoría que mando reemplaza a
  la anterior. La fecha se revisa junto con la guardada: si el inicio nuevo
  queda después del fin guardado, recibo 422 `invalid_album_dates`.
- **Dado** un álbum en el que soy editor o lector (desde A3), **cuando**
  intento editarlo, **entonces** recibo 403 `album_permission_denied` (RN-05,
  D93).
- **Dado** un álbum de otra cuenta en el que no soy miembro, **cuando** intento
  editarlo, **entonces** recibo 404 `not_found` (D60).

## HU-05 Borrar un álbum (RF-06, RN-26, A1)

Como dueño, quiero borrar un álbum que ya no quiero.

- **Dado** un álbum mío, **cuando** lo borro, **entonces** desaparece junto con
  todo su contenido: miembros, invitaciones, etiquetas, fotos, descripciones y
  recuerdos (RN-26). Recibo 204.
- **Dado** un álbum en el que soy editor o lector, **cuando** intento borrarlo,
  **entonces** recibo 403 `album_permission_denied` (RN-05, D93).
- **Dado** un álbum de otra cuenta, o uno que no existe, **cuando** intento
  borrarlo, **entonces** recibo 404 `not_found` (D60).
- La app pide escribir el nombre del álbum para confirmar, como al suspender
  una cuenta; la API no pide la contraseña (ninguna regla lo exige).

## A2 · Etiquetas

Reglas nuevas, aprobadas por Victor el 2026-12-10 y registradas en el 05:

- **RN-72** El dueño quita cualquier etiqueta de su álbum; un
  editor quita solo las que puso él. Si quien la puso ya no existe, solo la
  quita el dueño. Mismo criterio que fotos y descripciones (RN-54).
- **RN-73** Las etiquetas se guardan y se muestran en minúsculas:
  `#Cusco` y `#CUSCO` son `#cusco`. Precisa RN-41 ("no distinguen
  mayúsculas").
- **RN-74** Una etiqueta que ya no usa ningún álbum se borra (al
  quitarla, al borrar el álbum o al purgar la cuenta): de una cuenta
  eliminada no queda nada (Ley 29733, RN-14).

### HU-06 Poner una etiqueta (RF-29, RN-05, RN-41, A2)

Como dueño (o editor, desde A3), quiero etiquetar un álbum para encontrarlo y
agruparlo después.

- **Dado** un álbum mío y un texto como `Cusco`, `#viaje_2026` o `Perú`,
  **cuando** lo agrego, **entonces** el álbum queda con esa etiqueta en
  minúsculas y sin el `#` (`cusco`, `viaje_2026`, `perú`), y recibo la lista
  de etiquetas del álbum en orden alfabético.
- **Dado** una etiqueta que el álbum ya tiene, aunque cambien las mayúsculas,
  **cuando** la agrego otra vez, **entonces** no se repite y recibo la misma
  lista (no es error).
- **Dado** un texto vacío, de más de 50 caracteres o con algo distinto de
  letras (con tildes y ñ), números y guion bajo (un espacio, un guion, un
  punto, un emoji), **cuando** lo agrego, **entonces** recibo 422
  `validation_error` (RN-41). Se aceptan un `#` al inicio y espacios a los
  lados, que se quitan.
- Hasta 10 etiquetas por álbum (RN-75, D95; ver HU-09). Antes no había
  máximo (RN-53).
- **Dado** un álbum en el que soy lector (desde A3), **cuando** intento
  etiquetarlo, **entonces** recibo 403 `album_permission_denied` (RN-05,
  D93). **Dado** un álbum ajeno, recibo 404 `not_found` (D60).

### HU-07 Ver las etiquetas de un álbum (RF-29, A2)

- **Dado** un álbum al que tengo acceso, **cuando** lo pido, **entonces**
  recibo sus etiquetas en orden alfabético, y en cada una si yo puedo
  quitarla (RN-72).
- La lista de álbumes no trae las etiquetas todavía: llegan con la búsqueda
  (RF-19).

### HU-08 Quitar una etiqueta (RF-29, RN-72, RN-74, A2)

- **Dado** un álbum mío con la etiqueta `cusco`, **cuando** la quito (con
  cualquier mayúscula), **entonces** el álbum ya no la tiene y recibo 204. Si
  ningún otro álbum la usa, la etiqueta desaparece de la base (RN-74).
- **Dado** que el álbum no tiene esa etiqueta, **cuando** la quito, **entonces**
  recibo 204 igual: el resultado es el que quería.
- **Dado** un álbum en el que soy editor, **cuando** quito una etiqueta que
  puso otra persona, **entonces** recibo 403 `album_permission_denied`; si la
  puse yo, se quita (RN-72, desde A3). Lector: 403. Álbum ajeno: 404.
- **Dado** que borro el álbum, o que se purga la cuenta de su dueño, **cuando**
  sus etiquetas ya no las usa ningún otro álbum, **entonces** también
  desaparecen (RN-74).
- **Dado** dos cuentas con la etiqueta `cusco`, **cuando** una la quita de su
  álbum, **entonces** la otra la conserva (RNF-02).

## A2b · Tope de etiquetas

Regla nueva, aprobada por Victor el 2026-12-11 y registrada en el 05 (D95 en
el 01):

- **RN-75** Un álbum tiene como máximo 10 etiquetas. Volver a poner una que
  ya tiene no cuenta. Reemplaza el "No hay máximo por álbum" de RN-53.

Fuera de A2b (D95): filtrar palabras malsonantes. Los álbumes son privados y
los filtros fallan con palabras inocentes; se revisa más adelante.

### HU-09 No pasar de 10 etiquetas (RF-29, RN-75, A2b)

- **Dado** un álbum con 9 etiquetas, **cuando** agrego una nueva,
  **entonces** queda con 10 y recibo la lista.
- **Dado** un álbum con 10 etiquetas, **cuando** agrego una que no tiene,
  **entonces** recibo 422 `too_many_tags` ("Un álbum puede tener hasta 10
  etiquetas.") y el álbum queda igual.
- **Dado** un álbum con 10 etiquetas, **cuando** agrego una que ya tiene
  (con cualquier mayúscula o con `#`), **entonces** recibo 200 con la misma
  lista: no cuenta como nueva.
- **Dado** un álbum con 10 etiquetas, **cuando** quito una y agrego otra,
  **entonces** se guarda.
- **Dado** dos personas que agregan la etiqueta número 10 y la 11 a la vez,
  **entonces** solo una entra y la otra recibe 422: el álbum nunca pasa de
  10.
- Los permisos y errores de HU-06 siguen igual y se revisan antes del tope:
  un lector recibe 403 y un álbum ajeno 404, aunque tenga 10.

## Fuera de A1

Portada (A4), etiquetas (A2), miembros e invitaciones (A3), fotos (A4),
descripciones (A5), buscar y filtrar álbumes (RF-19, después de A2) y el
aviso anual por correo (RF-14, con el módulo `memories` o después).

## A3 y A3b · Miembros e invitaciones

Partido en dos entregas para que cada PR sea corto: sin A3 no hay miembros,
así que A3 va primero.

Decisiones **aprobadas por Victor el 2026-12-11** (D96 en el 01; RN-76 a
RN-80 en el 05):

- **P1 · La invitación es del correo** (RN-76): solo la acepta la
  cuenta con ese correo (sin importar mayúsculas). Precisa "personal" de
  RN-28. Otra cuenta que abre el enlace ve "Esta invitación es para otro
  correo".
- **P2 · Una pendiente por correo y álbum** (RN-77): invitar otra
  vez al mismo correo anula la anterior y manda un enlace nuevo. Sirve de
  "reenviar" y cambia el rol si el dueño se equivocó.
- **P3 · Ver antes de aceptar**: al abrir el enlace, la persona
  ve el álbum, quién la invita y con qué rol, y decide si acepta (el usuario
  decide, D9). No aceptarla es simplemente no tocar el botón: vence sola.
- **P4 · Quién ve a quién** (RN-78): todos los miembros ven la
  lista de miembros (nombre, @usuario y rol, nunca el correo). Las
  invitaciones pendientes, con su correo, solo las ve el dueño.
- **P5 · Correo en segundo plano y con límite**: el correo de la
  invitación sale después de responder (como D74) y cada cuenta puede
  invitar hasta 10 veces por minuto con el límite de intentos de D77. La
  respuesta es la misma si el correo tiene cuenta o no: nadie averigua qué
  correos están registrados.
- **P6 · Cuentas en otros estados** (RN-79): un miembro con la
  cuenta desactivada o pendiente de eliminación sigue en la lista (RN-68).
  Al purgarse la cuenta, la base lo saca del álbum (cascada). Una cuenta
  suspendida no puede entrar, así que no acepta invitaciones.
- **P7 · Hasta 10 personas por álbum** (RN-80): cuentan el dueño, los
  miembros y las invitaciones pendientes (sin vencer). Invitar otra vez a un
  correo pendiente no suma. En el futuro el tope dependerá del plan (gratis,
  mensual…): eso es comercial y queda fuera del MVP; por ahora es un solo
  número fácil de cambiar.
- **P8 · Avisos al dueño por correo**: cuando alguien acepta su invitación
  (A3) y cuando alguien sale del álbum (A3b). Salen en segundo plano y, si
  fallan, no se reintentan (D74).

Fuera de A3 y A3b: avisar a la persona cuando la sacan o le cambian el rol
(Victor eligió solo los dos avisos de P8). Compartir un recuerdo suelto
(RF-09) sí es del MVP, pero va con el módulo `memories`.

### HU-10 Invitar a alguien al álbum (RF-07, RF-21, RN-28, A3)

Como dueño, quiero invitar por correo a alguien como editor o lector.

- **Dado** un álbum mío, **cuando** invito a `ana@ejemplo.pe` como editor,
  **entonces** recibo 201 con la invitación (correo, rol y vencimiento a las
  24 h) y a ese correo le llega un enlace a la app. La respuesta es igual si
  el correo tiene cuenta o no (P5).
- **Dado** que ya invité a ese correo y la invitación sigue pendiente,
  **cuando** lo invito otra vez (con otro rol o el mismo), **entonces** la
  anterior queda anulada y sale un enlace nuevo (P2).
- **Dado** un correo que ya es miembro del álbum, **cuando** lo invito,
  **entonces** recibo 409 `already_member`. **Dado** mi propio correo, 422
  `cannot_invite_yourself`.
- **Dado** un álbum con 10 personas entre dueño, miembros e invitaciones
  pendientes, **cuando** invito a un correo nuevo, **entonces** recibo 422
  `album_full` ("Un álbum puede tener hasta 10 personas.") (P7). Invitar
  otra vez a un correo pendiente sí se puede.
- **Dado** un correo mal escrito o un rol que no es `editor` ni `viewer`,
  **entonces** recibo 422 `validation_error`.
- **Dado** que soy editor o lector del álbum, **cuando** invito, **entonces**
  recibo 403 `album_permission_denied` (RN-05, D93). Álbum ajeno: 404.
- **Dado** que invito más de 10 veces en un minuto, **entonces** recibo 429
  `too_many_requests` con `Retry-After` (P5).

### HU-11 Ver y cancelar invitaciones pendientes (RF-21, A3)

- **Dado** un álbum mío, **cuando** pido sus invitaciones, **entonces**
  recibo las pendientes (sin usar, sin anular y sin vencer), de la más nueva
  a la más antigua, con correo, rol y vencimiento.
- **Dado** una invitación pendiente, **cuando** la cancelo, **entonces** el
  enlace deja de servir y recibo 204. Si ya estaba usada, anulada o vencida,
  recibo 204 igual.
- Editor o lector: 403. Álbum ajeno: 404. Una invitación de otro álbum: 404.

### HU-12 Ver y aceptar una invitación (RF-07, RF-21, RN-28, A3)

Como persona invitada, quiero ver a qué álbum me invitan y entrar.

- **Dado** un enlace vigente y que entré con la cuenta de ese correo,
  **cuando** lo abro, **entonces** veo el nombre del álbum, quién me invita
  (nombre y @usuario) y el rol (P3).
- **Dado** eso, **cuando** acepto, **entonces** quedo como miembro con ese
  rol, la invitación queda usada y recibo el id del álbum y mi rol. El álbum
  aparece en mi lista con ese rol, y al dueño le llega un correo: "Ana
  aceptó tu invitación al álbum Viaje a Cusco" (P8).
- **Dado** que no tengo cuenta, **cuando** me registro con ese correo, lo
  verifico y entro antes de que venza, **entonces** puedo aceptarla
  (RN-28).
- **Dado** un enlace vencido, **entonces** recibo 400 `invitation_expired` (como el `expired_token` de auth)
  ("Pídele al dueño que te invite otra vez"). **Dado** un enlace usado,
  anulado o que no existe, 404 `invitation_not_found`.
- **Dado** que entré con otra cuenta, **entonces** recibo 403
  `invitation_for_another_account` y la invitación sigue pendiente (P1).
- **Dado** que ya soy miembro de ese álbum (entré con otra invitación),
  **cuando** acepto, **entonces** la invitación queda usada y mi rol no
  cambia: recibo el rol que ya tenía.
- **Dado** dos aceptaciones a la vez del mismo enlace, **entonces** solo una
  la usa; la otra recibe 404.

### HU-13 Ver los miembros del álbum (RF-27, RN-05, A3b)

- **Dado** un álbum al que tengo acceso, **cuando** pido sus miembros,
  **entonces** recibo primero al dueño y después a los miembros por nombre,
  cada uno con nombre, apellido paterno, @usuario y rol (P4). Nunca el
  correo.
- La lista de álbumes trae el nombre del dueño en los que me compartieron,
  para "COMPARTIDOS CONMIGO".
- Álbum ajeno: 404.

### HU-14 Cambiar el rol de un miembro (RF-27, RN-69, A3b)

- **Dado** un álbum mío con un editor, **cuando** lo cambio a lector,
  **entonces** recibo 200 con el miembro y desde ese momento solo puede ver
  (RN-05). Lo que subió y las etiquetas que puso se quedan.
- **Dado** el mismo rol que ya tiene, **entonces** recibo 200 sin cambios.
- **Dado** que intento cambiar mi propio rol de dueño, **entonces** recibo
  422 `owner_role_fixed`. Una cuenta que no es miembro: 404.
- Editor o lector: 403. Álbum ajeno: 404.

### HU-15 Sacar a un miembro (RF-27, RN-27, A3b)

- **Dado** un álbum mío con un miembro, **cuando** lo saco, **entonces**
  pierde todo acceso al álbum (su próxima petición recibe 404) y lo que subió
  se queda (RN-27). Recibo 204; si ya no era miembro, 204 igual.
- **Dado** que intento sacarme a mí, **entonces** recibo 422
  `owner_cannot_leave` (RN-70: el dueño borra el álbum, no sale).
- Editor o lector: 403. Álbum ajeno: 404.

### HU-16 Salir de un álbum (RF-32, RN-70, A3b)

- **Dado** un álbum en el que soy editor o lector, **cuando** salgo,
  **entonces** pierdo todo acceso, lo que subí o creé se queda y recibo 204.
  Al dueño le llega un correo: "Ana salió del álbum Viaje a Cusco" (P8).
- **Dado** un álbum mío, **cuando** intento salir, **entonces** recibo 422
  `owner_cannot_leave`.
- Álbum ajeno o del que ya salí: 404.

---

## A4a · Fotos y portada

- Requisitos: RF-11 (fotos del álbum) y la portada de RF-06.
- Reglas: RN-05 (permisos), RN-23 y RN-24 (portada), RN-37 a RN-39 (formato,
  tamaño y validación), RN-54 (cada uno borra lo suyo; el dueño, todo), RN-55
  y RN-62 (fecha), RN-58 (los recuerdos no cambian), RN-15 (cuenta eliminada).
- Decisiones: D46, D63 (MinIO local, un solo adaptador S3), D60, D93, D97
  (subir por la API y borrar los archivos al confirmar, con una limpieza
  periódica) y D98 (P1 a P6 de abajo).
- Reglas nuevas: RN-81 (se guarda si se conoce el día de la foto).
- Modelo: **v1.8** (D98), tablas `photo` (con `taken_on_day_known` y
  `ck_photo_unknown_day_first`) y `album` (`cover_photo_id`,
  `cover_upload_key`, `ck_album_one_cover`, `fk_album_cover_photo`). **Cambia
  la `0001`**: cada integrante recrea su base local (D64).
- Fuera de A4a: la ubicación y editar la fecha (A4b), descargar (A4c), la
  descripción ligada a una foto (A5, RN-54, RN-64) y el calendario (RF-13).
- Estado: **aprobada** por Victor el 2026-12-15 (D97; P1 a P6 como se proponen abajo, D98).

### HU-17 Subir una foto (RF-11, RN-37 a RN-39, RN-55, RN-62)

- **Dado** un álbum en el que soy dueño o editor, **cuando** subo una foto
  JPEG, PNG o WebP de hasta 5 MB con su mes y año (y el día si lo sé),
  **entonces** recibo 201 con la foto: id, fecha, ancho, alto, quién la subió
  y cuándo. Se guarda en el almacenamiento y queda en el álbum.
- Sin día, la fecha se guarda como el día 1 y la respuesta dice que el día
  no se conoce (RN-62, RN-81), para que la app muestre "marzo de 2026".
- **Dado** un archivo de otro tipo aunque diga ser JPEG (se revisa el
  contenido, no el nombre ni el tipo declarado), **entonces** 422
  `unsupported_photo_type` "Sube una foto JPEG, PNG o WebP." (RN-37, RN-39).
- **Dado** un archivo de más de 5 MB, **entonces** 413 `photo_too_large`
  "La foto pesa más de 5 MB." (RN-38, RN-39). No se guarda nada.
- **Dado** una fecha futura o un mes o día inválido, **entonces** 422
  `invalid_photo_date` "Elige una fecha válida que no esté en el futuro."
- Lector: 403 `album_permission_denied` (D93). Álbum ajeno: 404 (D60).
- Las fotos se suben de a una (RN-39); reintentar después de un error no
  deja archivos sueltos (D97).

### HU-18 Ver las fotos de un álbum (RF-11)

- **Dado** un álbum al que tengo acceso (cualquier rol), **cuando** pido sus
  fotos, **entonces** recibo la lista de la más reciente a la más antigua
  por fecha de la foto, de a 30 con "cargar más" (P4).
- Puedo ver cada foto en tamaño completo y en miniatura (P1, P2).
- **Dado** que me sacaron del álbum, **entonces** ya no veo ni la lista ni
  los archivos: 404.

### HU-19 Borrar una foto (RF-11, RN-54, RN-24, RN-58)

- **Dado** una foto que subí, **cuando** la borro, **entonces** recibo 204,
  la foto sale del álbum y su archivo y miniatura se borran del
  almacenamiento (D97). Los recuerdos ya generados no cambian (RN-58).
- El dueño borra cualquier foto, también las de una cuenta eliminada
  (`uploaded_by` vacío, RN-15). Un editor solo las suyas: las de otros, 403.
- **Dado** que era la portada, **entonces** el álbum queda sin portada
  (RN-24).
- Lector: 403. Álbum ajeno o foto que no existe: 404.

### HU-20 Elegir la portada (RN-23, RN-24, RF-06)

- **Dado** un álbum mío, **cuando** elijo una de sus fotos como portada,
  **entonces** el álbum (y la lista de álbumes) muestra esa foto.
- **Cuando** subo una imagen que no está en el álbum, **entonces** queda
  como portada con las mismas reglas de formato y tamaño (RN-23, P3); no
  aparece entre las fotos.
- **Cuando** quito la portada, **entonces** el álbum queda sin portada.
- Cambiar o quitar la portada borra del almacenamiento la imagen subida
  que se reemplaza (no las fotos del álbum).
- Una foto de otro álbum: 404. Editor o lector: 403. Álbum ajeno: 404.

### HU-21 Archivos sin foto (D97)

- **Dado** que borro un álbum o que se purga una cuenta, **entonces** los
  archivos de sus fotos y su portada se borran del almacenamiento: al
  momento si se borra el álbum, y en la limpieza periódica si vienen de la
  purga (auth no puede depender de albums, D69).
- **Dado** un archivo que quedó sin fila (falló algo a mitad de camino),
  **entonces** la limpieza periódica lo borra después de un margen, para no
  tocar una subida en curso (P5).

### Decisiones de A4a (P1 a P6, aprobadas el 2026-12-15, D98)

- **P1 · Cómo ve la app las fotos.** [PROPUESTA] La API entrega el archivo
  (`GET …/photos/{id}/file` y `…/thumbnail`) después de revisar el acceso, y
  la app lo pide con su sesión. Así el permiso se revisa en cada foto y
  funciona igual en Chrome y en el emulador. La otra opción, enlaces
  firmados de MinIO, ahorra trabajo a la API pero el enlace sirve a
  cualquiera mientras no vence y su dirección (`localhost:9010`) no existe
  en el emulador.
- **P2 · Miniatura.** [PROPUESTA] La API la genera al subir: JPEG de lado
  largo 480 px, para la cuadrícula del álbum. El modelo ya la exige
  (`thumbnail_key`). Necesita **Pillow** (abrir y achicar imágenes, y de
  paso leer ancho, alto y el tipo real); es la librería estándar de Python
  para esto y está mantenida.
- **P3 · Portada subida.** [PROPUESTA] Se guarda como una sola imagen (sin
  miniatura aparte) con las mismas reglas que una foto, y la API la entrega
  en `GET /albums/{id}/cover`. La lista de álbumes dice si hay portada y de
  qué tipo, sin URL.
- **P4 · Orden y páginas.** [PROPUESTA] De la fecha de la foto más reciente
  a la más antigua (empate: la última subida primero), de a 30 con cursor,
  como la lista de álbumes. Sin tope de fotos por álbum en el MVP (las
  reglas no lo piden); queda anotado como riesgo de espacio.
- **P5 · Limpieza periódica.** [PROPUESTA] Corre dentro de la API como la
  purga de cuentas (D89), cada `STORAGE_CLEANUP_INTERVAL_MINUTES` (60 por
  defecto; **variable nueva en `.env.example`**) y con un comando para
  correrla a mano. Solo borra archivos sin fila con más de 1 hora.
- **P6 · ¿El día se eligió o no?** RN-62 guarda "solo mes y año" como el
  día 1, pero el modelo no dice si ese 1 lo eligió la persona: una foto del
  1 de enero se vería como "enero de 2026". [PROPUESTA] Agregar
  `taken_on_day_known boolean NOT NULL` a `photo` en una v1.8 del modelo
  (D64: se edita la `0001` y cada uno recrea su base local). Si no, se
  acepta que el día 1 siempre se muestre como mes y año.

---

## A4b · Lugar de las fotos y editar la fecha

- Requisitos: RF-18 (ubicación de cada foto en un mapa) y la parte de RF-11
  que faltaba (cambiar la fecha y el lugar después de subir).
- Reglas: RN-34 (mapa de OpenStreetMap), RN-35 (latitud, longitud y nombre;
  el buscador exige su atribución y limita las consultas), RN-55 (fecha y
  lugar van en cada foto), RN-62 y RN-81 (fecha), RN-05 (permisos), RN-15
  (cuenta eliminada).
- Decisiones: D59 (la ubicación nunca se guarda sin que la persona la
  confirme; no se lee del EXIF), D60, D64 (la fecha y el lugar se editan
  después de subir: `photo.updated_at`), D93, D97 y D98.
- Respuestas de Victor del 2026-12-16: el mapa se ve solo en "Foto" (no hay
  mapa del álbum); el buscador lo consulta **la API**, no la app; la fecha y
  el lugar los cambian **quien subió la foto y el dueño**, como para
  borrarla.
- Reglas nuevas, registradas en el 05: **RN-83** (quién cambia la fecha y
  el lugar) y **RN-84** (el lugar son las tres cosas juntas). D99 en el 01
  con P1 a P5.
- Modelo: **no cambia**. `photo` ya tiene `location_name`, `latitude`,
  `longitude` (con `ck_photo_latitude`, `ck_photo_longitude`,
  `ck_photo_coordinates_pair` y `ck_photo_location_name_not_blank`) y
  `updated_at` con su trigger (D64). No se toca la `0001`.
- `.env.example` suma `GEOCODER_BASE_URL` y `GEOCODER_CONTACT` (P1).
- Fuera de A4b: un mapa con todas las fotos del álbum, buscar álbumes por
  lugar (RF-19), leer el lugar del EXIF (D59, RF-33) y descargar (A4c).
- Estado: **aprobado** por Victor el 2026-12-17 (P1 a P5 sin cambios).

### HU-22 Ponerle lugar a una foto al subirla (RF-18, RN-35, RN-55)

- **Dado** que subo una foto como dueño o editor, **cuando** mando también
  un lugar (nombre, latitud y longitud), **entonces** la foto queda con ese
  lugar y la respuesta lo trae.
- El lugar es opcional: sin él, la foto se sube igual (RN-55).
- **Dado** un lugar a medias (por ejemplo, nombre sin coordenadas), una
  latitud fuera de -90 a 90, una longitud fuera de -180 a 180 o un nombre
  vacío o de más de 150 caracteres, **entonces** 422 `invalid_location`
  "Elige un lugar de la lista o marca el punto en el mapa." y no se guarda
  nada (RN-84).
- Las coordenadas se guardan con 6 decimales (unos 10 cm), lo que admite el
  modelo.

### HU-23 Ver el lugar de una foto (RF-18, RN-34)

- **Dado** una foto con lugar, **cuando** cualquier miembro pide la lista
  de fotos, **entonces** cada foto trae `location` con `name`, `latitude` y
  `longitude`; sin lugar, `location` es `null`. La app dibuja el mapa con
  esos datos (P3).
- Las fotos sin lugar siguen saliendo igual que en A4a.

### HU-24 Buscar un lugar (RF-18, RN-35)

- **Dado** que tengo sesión, **cuando** busco un texto de 2 a 100
  caracteres (por ejemplo, "Machu Picchu"), **entonces** recibo hasta 5
  lugares de OpenStreetMap, cada uno con su nombre corto, un detalle ("Aguas
  Calientes, Cusco, Perú"), latitud y longitud, en español si existe (P1).
- **Dado** un punto que toqué en el mapa, **cuando** pido qué lugar es,
  **entonces** recibo un lugar con nombre, detalle y las mismas coordenadas
  que mandé (P2). Si ahí no hay nada con nombre, 404 `place_not_found`.
- Se busca al tocar "Buscar" o Enter, no letra por letra: la política de
  Nominatim prohíbe autocompletar (P1).
- **Dado** que busco más de 10 veces en un minuto, **entonces** 429
  `too_many_place_searches` "Espera un momento antes de buscar otra vez." con
  `Retry-After` (P1).
- **Dado** que el buscador no responde o está ocupado, **entonces** 503
  `place_search_unavailable` "No pudimos buscar lugares ahora. Intenta de
  nuevo o marca el punto en el mapa." El resto de la app sigue andando.
- Sin sesión: 401. Lo que busco no queda guardado con mi cuenta.

### HU-25 Cambiar la fecha y el lugar de una foto (RF-11, RF-18, D64)

- **Dado** una foto que subí, o cualquier foto de mi álbum si soy el dueño,
  **cuando** cambio su fecha, su lugar o los dos, **entonces** recibo 200
  con la foto actualizada (RN-83). Lo que no mando no cambia.
- **Cuando** mando el lugar vacío (`null`), **entonces** la foto queda sin
  lugar.
- La fecha sigue las reglas de A4a: mes y año obligatorios, día opcional,
  no futura (422 `invalid_photo_date`, RN-62, RN-81). El lugar, las de
  HU-22.
- Cambiar la fecha puede moverla en la lista, que se ordena por fecha (P4
  de A4a).
- Un editor con una foto de otro, o un lector: 403
  `album_permission_denied`. Las fotos de una cuenta eliminada solo las
  cambia el dueño (RN-15). Álbum ajeno o foto que no existe: 404 (D60).
- Los recuerdos ya generados no cambian (RN-58).

### Propuestas de A4b (P1 a P5)

- **P1 · Cómo busca la API.** [DECIDIDO] La API le pregunta a Nominatim
  (el buscador gratuito de OpenStreetMap) por `GET /api/v1/places?q=` y
  `GET /api/v1/places/reverse?lat=&lon=`. Su política pide:
  - identificarse con un contacto real: `GEOCODER_CONTACT` en `.env`
    (cada integrante pone el suyo en local; el correo oficial es un
    pendiente del lanzamiento);
  - como mucho 1 consulta por segundo en total: la API las pone en fila con
    Redis, guarda cada respuesta 24 h (la misma búsqueda no vuelve a salir)
    y limita a cada cuenta a 10 por minuto;
  - no autocompletar y mostrar la atribución.

  `GEOCODER_BASE_URL` apunta a `https://nominatim.openstreetmap.org` y se
  puede cambiar por otro servidor compatible sin tocar el código (D63, la
  misma idea que S3). Para la versión pública, el volumen permitido es un
  pendiente del lanzamiento.
- **P2 · Tocar el mapa.** [DECIDIDO] Como en el mockup ("También puedes
  tocar el mapa para marcar el punto"), la persona puede tocar el mapa; la
  app pide `places/reverse` para ponerle nombre, y si no hay nombre ahí, se
  ve "Lugar sin nombre" y no se puede guardar hasta elegir otro punto o
  buscar. Así RN-35 (nombre siempre) se cumple.
- **P3 · Mapa en la app.** [DECIDIDO] Lo dibuja la app con `flutter_map`
  y las teselas de `tile.openstreetmap.org`, que pide atribución ("©
  colaboradores de OpenStreetMap", como el mockup) y no permite uso masivo.
  En el MVP y en local alcanza; con usuarios reales quizá haga falta otro
  proveedor de teselas (va al doc "Pendientes para el lanzamiento"; sin
  presupuesto no se elige ahora). El servidor de teselas ve la IP de quien
  mira el mapa y la zona: se dirá en la política de privacidad (pendiente
  legal ya abierto). La API no entrega teselas.
- **P4 · Editar con `PATCH`.** [DECIDIDO] `PATCH
  /api/v1/albums/{id}/photos/{photo_id}` con `year`, `month`, `day` y
  `location` (objeto o `null`), mandando solo lo que cambia, como el `PATCH`
  del álbum. La fecha va completa (los tres a la vez) para no dejarla a
  medias.
- **P5 · Nombre que se guarda.** [DECIDIDO] La app guarda el nombre corto
  y la región que la persona eligió ("Machu Picchu, Cusco"), hasta 150
  caracteres, no la dirección completa de Nominatim (que puede tener calle
  y código postal y es más de lo que la foto necesita).


---

## A4d · Fecha flexible de las fotos

- Requisitos: RF-11 (la fecha pide solo el año como mínimo) y RF-33, que
  entra al MVP **solo para la fecha** (D101). Leer la fecha de la foto lo
  hace la app; la API no lee el EXIF.
- Reglas: RN-55 y RN-62 (fecha de la foto), RN-81 (se reemplaza: ya no es
  "se conoce o no el día", sino el nivel de la fecha), RN-83 (quién la
  cambia), RN-61 (el calendario usa la fecha de la foto).
- Decisiones: **D101** y **D102** (la fecha sigue obligatoria, con el año
  como mínimo; no hay "sin fecha"), D59 (el GPS es dato personal y no se
  guarda sin que la persona lo confirme), D64 (se edita la `0001` antes del
  primer despliegue), D98 (4) (orden de la lista), D99 (4) (la fecha se
  cambia con `PATCH` y va completa).
- Reglas nuevas, registradas en el 05: **RN-85** (la fecha de una foto
  tiene tres niveles; reemplaza a RN-81) y **RN-86** (el archivo guardado
  no conserva los datos de la cámara, P5).
- Modelo: **v1.9**. `taken_on_day_known` se cambia por
  `taken_on_precision` (P1). **Cambia la `0001`**: cada integrante recrea su
  base local (`docker compose down -v`, borra los datos locales).
- No cambia `.env.example`.
- Fuera de A4d: leer el lugar de la foto (RF-33 sigue fuera del MVP para la
  ubicación, D59), el calendario (RF-13) y descargar (A4c).
- Estado: **aprobada** por Victor el 2026-12-17 (P1 a P5, con el ajuste de
  D102: sin "sin fecha").

### HU-26 Subir una foto solo con el año (RF-11, RN-85)

- **Dado** que subo una foto como dueño o editor, **cuando** mando solo el
  año, **entonces** queda con ese año; con año y mes, con ese mes; con los
  tres, con esa fecha (como hasta ahora).
- **Dado** que mando un día sin mes, un mes o día inválido, un año anterior
  a 1900 o una fecha futura, **entonces** 422 `invalid_photo_date` "Elige
  una fecha válida que no esté en el futuro." (P2). Sin el año, el
  formulario no es válido: 422 `validation_error`, como cualquier campo
  obligatorio que falta (en el `PATCH`, sin año: `invalid_photo_date`).

### HU-27 Ver las fotos con fechas de distinto nivel (RF-11, D98)

- **Dado** un álbum con fotos de distintos niveles, **cuando** pido sus
  fotos, **entonces** cada una dice su nivel (`year`, `month` o `day`) para
  que la app escriba "2024", "marzo de 2024" o "12 de marzo de 2024".
- El orden sigue de la más reciente a la más antigua por fecha (P3): "2024"
  cuenta como el 1 de enero de 2024 y "marzo de 2024" como el 1 de marzo,
  así que quedan después de las fotos con más detalle del mismo año o mes.

### HU-28 Cambiar la fecha (RF-11, RN-83, D99)

- **Dado** una foto que puedo cambiar (la subí o soy el dueño), **cuando**
  mando una fecha de cualquier nivel con `PATCH`, **entonces** queda así.
- La fecha sigue yendo completa: si mando alguno de los tres campos, los
  que falten cuentan como null (P4). Sin año: 422 `invalid_photo_date`.
- Los permisos y errores son los de A4b (403, 404, 422).

### HU-29 El archivo no guarda los datos de la cámara (RN-86, D59)

- **Dado** que subo una foto que trae datos de la cámara (EXIF: modelo,
  fecha, **ubicación GPS**), **cuando** se guarda, **entonces** el archivo
  guardado y su miniatura no los tienen: quien abra o descargue la foto no
  puede ver dónde se tomó, salvo el lugar que la persona eligió (P5).
- La foto se sigue viendo derecha (la orientación se aplica antes de
  quitar los datos) y con sus colores.
- Igual para la imagen de portada subida.

### Decisiones de A4d (P1 a P5, aprobadas el 2026-12-17, D102)

- **P1 · Modelo.** [DECIDIDO] `taken_on date NOT NULL` y
  `taken_on_precision text NOT NULL` con `year`, `month` o `day`; con `year`
  la fecha es el 1 de enero y con `month`, el día 1 (`CHECK`). Reemplaza a
  `taken_on_day_known` y `ck_photo_unknown_day_first`. El índice
  `(album_id, taken_on)` sigue sirviendo al calendario.
- **P2 · API.** [DECIDIDO] La respuesta cambia `day_known` por
  `date_precision` (`year`, `month` o `day`). Subir pide `year` y acepta
  `month` y `day` opcionales. Años de 1900 al actual, como la rueda de la
  app. Rompe el contrato, pero solo lo usa nuestra app y se regenera en el
  PR del frontend.
- **P3 · Orden.** [DECIDIDO] Sin cambios: `taken_on DESC, created_at DESC,
  id DESC`, con el mismo cursor. Como nunca falta la fecha, no hace falta un
  tramo aparte (D102).
- **P4 · `PATCH` de la fecha.** [DECIDIDO] Si viene cualquiera de `year`,
  `month` o `day`, la fecha nueva son los tres (los que faltan, null); sin
  año, 422. Hoy un `PATCH` con `year` y `month` sin `day` da 422; con esto
  pasa a ser "mes y año", que es lo que la app ya manda con
  `patchWithNulls`.
- **P5 · Quitar los datos de la cámara.** [DECIDIDO] **Problema que ya
  existía desde A4a:** la API guardaba el archivo tal como llega y la app no
  lo limpia, así que una foto de un celular con GPS guardaba su ubicación
  exacta y cualquier miembro del álbum la podía ver (choca con D59 y la Ley
  29733). La API, con Pillow (ya está en el proyecto), vuelve a guardar la
  imagen sin EXIF ni XMP: JPEG con calidad 95, PNG y WebP sin pérdida (un
  WebP que ya venía con pérdida, como un JPEG, con calidad 95); el perfil de
  color y la transparencia se conservan.

## A4e · Orden de las fotos

- Requisitos: **RF-34** ("Ordenar las fotos del álbum"), MVP, Should. Lo
  pidió Victor Vergara el 2026-12-17 y los tres lo confirmaron el 2026-12-20
  (D49, D103). Relacionado: RF-11 (fotos), RF-13 (el calendario sigue usando
  la fecha de la foto, no este orden).
- Reglas: RN-05 (permisos por rol), RN-83 (quién cambia una foto),
  **RN-89** (D104: un solo orden, armado arrastrando por el dueño y los
  editores con las mismas condiciones; sin arrastrar, las fotos quedan en el
  orden en que se agregaron y las nuevas van al final), que reemplaza RN-87
  (los modos) y la parte de RN-88 sobre "Personalizado" y el editor.
- Decisiones: D98 (4) (de a 30 con cursor; esto cambia el orden), D93 (403 a
  un miembro sin permiso, 404 a quien no es miembro), D64 (se edita la
  `0001` antes del primer despliegue), D103 (primera versión, con cuatro
  modos) y **D104** (esta revisión).
- Modelo: **v1.11** (P1). **Cambia la `0001`**: cada integrante recrea su
  base local.
- No cambia `.env.example`.
- Fuera de A4e: ordenar dentro del calendario (RF-13) o del recuerdo (RF-08,
  que tiene su propio orden con arrastrar y soltar), un orden distinto para
  cada persona (el orden es del álbum) y ordenar por fecha (D104: el único
  orden es el que se arma arrastrando).
- Estado: la primera versión (D103, cuatro modos) se fusionó en el backend
  PR #49. Victor la cambió el 2026-12-20, antes de fusionar el frontend, y
  aprobó la revisión (D104).

### Cambio del 2026-12-20 (D104)

Al probarla, Victor prefirió un solo orden: el que se arma arrastrando, con
las mismas condiciones para el dueño y los editores. Se quitan los cuatro
modos (`album.photo_order`, el `PATCH` de ese campo y la regla de que el
editor solo ordena en "Personalizado"). No cambian el `PUT` con la lista
entera, sus errores ni las fotos nuevas al final.

### HU-30 Ver las fotos en el orden del álbum (RF-34, D98)

- **Dado** un álbum, **cuando** pido sus fotos, **entonces** llegan en el
  orden del álbum, de a 30 con cursor, como hoy.
- **Dado** que nadie ordenó nada, **entonces** el orden es el de llegada al
  álbum: la primera que se subió va primero (P2).
- **Dado** que alguien guarda un orden mientras otra persona pasa las
  páginas, **cuando** esa persona pide la página siguiente con el cursor
  viejo, **entonces** 409 `photo_order_changed`, y la app vuelve a la
  primera página (P3).

### HU-31 Ordenar las fotos (RF-34, RN-88)

- **Dado** que soy el dueño o un editor, **cuando** guardo un orden,
  **entonces** las fotos quedan en ese orden para todos los miembros. El
  dueño y los editores tienen las mismas condiciones (D104).
- **Dado** que soy lector, **entonces** 403 `album_permission_denied`; si no
  soy miembro, 404 (D93).
- **Dado** que alguien subió o borró fotos mientras yo ordenaba, **cuando**
  guardo, **entonces** 409 `photo_order_outdated` "Las fotos del álbum
  cambiaron mientras ordenabas. Vuelve a intentarlo." y no cambia nada (P4).
- Mandar una foto repetida: 422 `invalid_photo_order`. Una foto de otro álbum
  da 409 `photo_order_outdated`: desde la API no se distingue de una recién
  borrada (P4).

### HU-32 Las fotos nuevas (RN-88)

- **Dado** un álbum, ordenado o no, **cuando** alguien sube fotos,
  **entonces** van al final, en el orden en que se subieron (P5).
- Borrar una foto no mueve las demás.

### Decisiones de A4e (D103 y su revisión D104, aprobadas el 2026-12-20)

- **P1 · Modelo v1.11.** `photo.position integer NOT NULL`
  (`CHECK position >= 1`, `UNIQUE (album_id, position) DEFERRABLE INITIALLY
  IMMEDIATE`, que además sirve de índice para listar en ese orden) y
  `album.order_version integer NOT NULL DEFAULT 0` (`CHECK >= 0`). Se quita
  `album.photo_order` (v1.10).
- **P2 · Un solo orden** (D104): por `position`, de menor a mayor. Toda
  foto tiene posición desde que se sube, así que sin ordenar nada quedan en
  el orden de llegada.
- **P3 · Cursor.** El cursor (que la app no lee) lleva la posición de la
  última foto de la página y el `order_version` del álbum. Guardar un orden
  suma 1 a `order_version`; si el del cursor ya no es el del álbum, 409
  `photo_order_changed`. Así nadie ve una foto repetida ni se salta una
  mientras otro reordena.
- **P4 · Guardar el orden completo.** `PUT
  /api/v1/albums/{id}/photos/order` con `{"photo_ids": [...]}`: la lista
  entera, en el orden nuevo. Debe traer exactamente las fotos del álbum
  (si no, 409 `photo_order_outdated`). Se reescriben las posiciones del 1
  al N en una sola transacción, con el álbum bloqueado (`FOR UPDATE`). Así
  la API no tiene que adivinar qué movió la persona y nunca queda un orden a
  medias. Tope del cuerpo: 5000 ids (no hay tope de fotos por álbum, D98;
  si un álbum pasa de ese número, se revisa).
- **P5 · Fotos nuevas.** Al subir, `position` es la última + 1, con el
  álbum bloqueado para que dos subidas a la vez no choquen.

# A4c · Descargar fotos (RF-28, RN-05, RN-40, RN-86, D105)

Estado: **aprobada** por Victor el 2026-12-27 (D105). La spec completa está en `memories-frontend/specs/albums` (HU-33 y HU-34).

- **Sin cambios en la API.** La app descarga con `GET /albums/{id}/photos/{photo_id}/file` (HU-18 de A4a): la foto guardada, de hasta 3840 px y sin EXIF (RN-86).
- **Permisos** (RN-05): la descargan el dueño, los editores y los lectores; quien no es miembro recibe 404 (D60). El invitado anónimo no tiene sesión, así que no descarga (RN-40).
- **Prueba nueva:** `test_dueno_editor_y_lector_descargan_la_foto`, junto a la que ya exige 404 para alguien de fuera (RNF-02).
- Fuera de A4c: descargar varias fotos o el álbum entero (.zip) y descargar un recuerdo (RF-22, módulo `memories`).

# A5 · Descripciones (RF-10, RN-05, RN-36, RN-54, RN-55, RN-58, RN-64)

- Requisitos: **RF-10** ("Descripciones del álbum"), MVP, Must: escribir y
  eliminar descripciones en un álbum, sueltas o ligadas a una foto. Lo
  necesita RF-08 (generar un recuerdo con fotos y descripciones, RN-56).
- Reglas:
  - RN-54: las escriben el dueño y los editores; cada uno borra lo suyo y el
    dueño, todo.
  - RN-36 y D39: hasta 2000 caracteres.
  - RN-55: una descripción no tiene fecha ni lugar.
  - RN-64 y D36: borrar una foto borra su descripción ligada.
  - RN-58: borrar una descripción no cambia los recuerdos ya generados.
  - RN-60: el lector ve todas las descripciones.
  - RN-68 y RN-15: las descripciones de una cuenta desactivada o eliminada se
    quedan.
- Decisiones: D33 y D34 (una descripción ligada a una foto o suelta), D36,
  D39, D60 y D93 (404 a quien no es miembro, 403 a un miembro sin permiso),
  D98 (4) (de a 30 con cursor).
- Modelo: **no cambia**. La tabla `description` de la `0001` (modelo v1.11)
  ya tiene todo:
  - `photo_id` vacío para una descripción suelta;
  - `uq_description_photo`: una sola descripción por foto;
  - el borrado en cascada desde la foto (RN-64);
  - `written_by` en `NULL` cuando la cuenta ya se eliminó;
  - el largo de 1 a 2000 sin contar los espacios de los bordes.
- No cambia `.env.example`.
- Mockup: V4Descripcion ("Escribir", "Un texto para el álbum", "Guardar en el
  álbum"), V4TextoGuardado (las tarjetas de texto suelto en el álbum, el
  aviso "Texto guardado en el álbum" y el ícono "Tiene descripción" en la
  miniatura) y V4Foto (el texto de la foto entre comillas, debajo de la
  fecha).
- Fuera de A5:
  - usar las descripciones en un recuerdo (RF-08, módulo memories);
  - buscar dentro de los textos (RF-19);
  - darles formato (negrita, listas);
  - más de una descripción por foto (`uq_description_photo`).
- Estado: **aprobada** por Victor el 2026-12-27 (P1 a P7 como se proponen
  abajo, D106; reglas nuevas RN-90 y RN-91).

### HU-35 Escribir un texto suelto en el álbum (RF-10, RN-54)

- **Dado** que soy el dueño o un editor, **cuando** escribo un texto y lo
  guardo, **entonces** queda en el álbum como texto suelto, con mi nombre y
  la fecha en que lo escribí.
- **Dado** un texto vacío, solo con espacios o de más de 2000 caracteres,
  **entonces** 422 y no se guarda nada. Los espacios del principio y del
  final se quitan antes de guardarlo.
- **Dado** que soy lector, **entonces** 403 `album_permission_denied`. Si no
  soy miembro, 404 (D93).

### HU-36 Ver los textos sueltos (RF-10, RN-60)

- **Dado** un álbum, **cuando** pido sus textos sueltos, **entonces** llegan
  del más reciente al más antiguo, de a 30 con cursor (P3).
- **Entonces** cada uno trae:
  - su texto y quién lo escribió (nombre y @usuario), o vacío si la cuenta
    ya se eliminó;
  - si yo lo puedo editar o borrar, para que la app sepa qué botones
    mostrar.
- Lo ven todos los miembros, también los lectores (RN-60).
- El álbum dice cuántos textos sueltos tiene, para "38 FOTOS · 3 TEXTOS
  SUELTOS" (P4).

### HU-37 El texto de una foto (RF-10, RN-54, RN-64, RN-91)

- **Dado** que puedo escribir en la foto (P2), **cuando** le pongo un texto,
  **entonces** la foto queda con esa descripción. Si ya tenía una, se
  reemplaza: una foto lleva como máximo una (`uq_description_photo`).
- **Dado** un álbum, **cuando** pido sus fotos o una foto, **entonces** cada
  foto trae su descripción, o vacío si no tiene. Así la app muestra el texto
  en "Foto" y el ícono en la miniatura sin pedir nada más (P5).
- **Dado** que se borra la foto, **entonces** se borra su descripción
  (RN-64). Los recuerdos ya generados no cambian (RN-58).

### HU-38 Cambiar un texto (P1, RN-90)

- **Dado** que soy quien lo escribió, **cuando** cambio el texto, **entonces**
  se guarda el texto nuevo, con las mismas reglas de largo.
- **Dado** que no lo escribí yo (aunque sea el dueño), **entonces** 403
  `album_permission_denied`.

### HU-39 Borrar un texto (RF-10, RN-54, RN-58)

- **Dado** que lo escribí yo, o que soy el dueño del álbum, **cuando** lo
  borro, **entonces** se borra. Esto vale para los textos sueltos y para los
  de una foto. Los recuerdos ya generados no cambian (RN-58).
- **Dado** que soy editor y no lo escribí, o que soy lector, **entonces** 403.
- **Dado** que su autor ya no tiene cuenta, **entonces** solo lo borra el
  dueño, como las fotos (RN-83) y las etiquetas (RN-72).

### Decisiones de A5 (P1 a P7, aprobadas el 2026-12-27, D106)

- **P1 · Cambiar un texto (RN-90).**
  - RF-10 dice "escribir y eliminar", no editar.
  - **[PROPUESTA]** Que quien lo escribió pueda corregirlo, porque un error de
    tipeo no debería obligar a borrarlo y escribirlo de nuevo. El dueño no
    cambia lo que escribió otro, solo lo borra (RN-54). Es la voz de cada
    persona.
  - Los recuerdos ya generados no cambian (RN-58).
- **P2 · Quién escribe el texto de una foto (RN-91).**
  - **[PROPUESTA]** Quien subió la foto o el dueño del álbum: las mismas
    personas que cambian su fecha y su lugar (RN-83).
  - Así un editor no le pone un texto a la foto de otra persona.
  - Si la foto ya tiene un texto de otra persona, el dueño puede
    reemplazarlo.
- **P3 · Orden de los textos sueltos.** Del más reciente al más antiguo,
  con el mismo cursor de 30 que las fotos (D98 (4)). No se ordenan
  arrastrando: el orden que importa es el del recuerdo (RF-08), que tiene el
  suyo.
- **P4 · Conteo.**
  - El álbum suma `standalone_description_count` (cuántos textos sueltos
    tiene), para "38 FOTOS · 3 TEXTOS SUELTOS".
  - Se cuenta con una consulta al pedir el álbum, sin una columna nueva: el
    modelo no cambia.
- **P5 · La descripción va dentro de la foto.**
  - `GET` de fotos y de una foto suman `description`: la misma
    `Description` de la lista (con `can_change` y `can_delete`) o `null`.
  - Se trae en la misma consulta (JOIN por `photo_id`), así la lista de 30
    fotos no hace 30 consultas.
  - Un endpoint aparte para las descripciones de las fotos obligaría a la
    app a cruzar dos listas.
- **P6 · Sin tope de textos por álbum**, como las fotos (D98 (4)). Cada
  texto tiene hasta 2000 caracteres (RN-36).
- **P7 · Cuenta desactivada o eliminada.**
  - Los textos de una cuenta desactivada se quedan y se ven (RN-68).
  - Los de una cuenta eliminada también se quedan, con el autor vacío, y la
    app los muestra como "Escrito por una cuenta eliminada" (RN-15).

# A5b · Ordenar los textos sueltos (RF-35, D109)

- Requisitos: RF-35 (ordenar los textos sueltos, nuevo en la Lista; sale
  de RF-10, descripciones). Lo pidió Victor Vergara en la prueba
  manual de M1, el 2026-12-29: los textos sueltos se ordenan arrastrando en
  el álbum, en su propia sección, sin mezclarse con las fotos.
- Reglas: **RN-94** (nueva), RN-54, RN-60. Mismo criterio que las fotos
  (RN-89).
- Decisiones: **D109** (nueva; reemplaza D106 (3), "sin ordenarlos
  arrastrando").
- Modelo: **v1.12**. **Cambia la `0001`** (D64): cada integrante recrea su
  base local.
- No cambia `.env.example`.
- Fuera de A5b: mezclar textos y fotos en un mismo orden (cada sección tiene
  el suyo) y ordenar los textos de las fotos (van con su foto).
- Estado: **aprobada** por Victor el 2026-12-29 (D109).

### HU-46 Ver los textos sueltos en el orden del álbum (RN-94)

- **Dado** un álbum, **cuando** pido sus textos sueltos, **entonces** llegan
  en el orden del álbum, de a 30 con cursor (D106).
- **Dado** que nadie los ordenó, **entonces** van en el orden en que se
  escribieron: el primero que se escribió va primero (Pt2). *Cambia lo de
  hoy (el más reciente primero), igual que las fotos.*
- **Dado** que alguien guarda un orden mientras otra persona pasa las
  páginas, **cuando** pide la siguiente con el cursor viejo, **entonces** 409
  `text_order_changed` y la app vuelve a la primera página (Pt3).

### HU-47 Ordenar los textos sueltos (RN-94)

- **Dado** que soy el dueño o un editor, **cuando** guardo un orden,
  **entonces** los textos quedan así para todos los miembros.
- **Dado** que soy lector, **entonces** 403 `album_permission_denied`; si no
  soy miembro, 404 (D93).
- **Dado** que alguien escribió o borró un texto suelto mientras yo
  ordenaba, **cuando** guardo, **entonces** 409 `text_order_outdated` "Los
  textos del álbum cambiaron mientras ordenabas. Vuelve a intentarlo." y no
  cambia nada (Pt4).
- Un texto repetido: 422 `invalid_text_order`. Uno de otro álbum o de una
  foto: 409 `text_order_outdated`.
- **Dado** que alguien escribe un texto suelto, **entonces** va al final.
  Borrar uno no mueve los demás. Corregir uno no lo mueve.

### Decisiones de A5b

- **Pt1 · Modelo v1.12.** `description.position integer` (NULL en los textos
  de una foto, obligatorio en los sueltos: `CHECK ((photo_id IS NULL) =
  (position IS NOT NULL))`, `CHECK position >= 1`, `UNIQUE (album_id,
  position) DEFERRABLE INITIALLY IMMEDIATE`, que sirve de índice para
  listar) y `album.text_order_version integer NOT NULL DEFAULT 0`
  (`CHECK >= 0`). Se quita `ix_description_album (album_id, created_at)`
  si ya nada lista por fecha.
- **Pt2 · Orden** por `position`, de menor a mayor; un texto nuevo toma la
  última + 1, con el álbum bloqueado (`FOR UPDATE`), como las fotos (A4e P5).
- **Pt3 · Cursor** con la posición del último texto y el
  `text_order_version`; guardar un orden le suma 1.
- **Pt4 · Guardar el orden completo.** `PUT
  /api/v1/albums/{id}/descriptions/order` con `{"description_ids": [...]}`:
  exactamente los textos sueltos del álbum, en el orden nuevo; se reescriben
  del 1 al N en una transacción con el álbum bloqueado. Tope del cuerpo:
  5000 ids, como las fotos. Responde 204.
