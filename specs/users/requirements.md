# Spec: users — Requisitos

- Módulo: `users` (y `auth` para el nombre de usuario, que es credencial: D81)
- Requisitos: RF-04 (ver y editar el perfil), RF-25 (desactivar la cuenta),
  RF-26 (eliminar la cuenta), RF-15 (gestión de cuentas del superusuario) y
  la parte del superusuario de RF-02 (Lista de requisitos)
- Reglas vigentes: RN-07 (datos del perfil), RN-08 (edad mínima), RN-09
  (usuario único y que se puede cambiar), RN-10 (formato del usuario), RN-71
  (la fecha de nacimiento no se cambia), RN-12 (estados de la cuenta), RN-67
  (sesiones), RN-68 (desactivar: lo subido sigue visible y se reactiva al
  entrar), RN-14 (eliminar: 30 días para arrepentirse; después se borra
  todo), RN-15 (sus recuerdos en álbumes ajenos quedan como "usuario
  eliminado"), RN-01 y RN-02 (el superusuario ve la lista de cuentas y
  suspende; no ve contenido), RN-16 y RN-17 (suspensión)
- Decisiones: D13, D28, D60, D65, D69, D74, D78, D81, D82, D83, D87, D88, D89;
D90, D91
- Estado: U1 **aprobada** por Victor el 2026-11-27 y entregada (PR #27). U2
  **aprobada** por Victor el 2026-11-29 y entregada (PR #28). U3
  **aprobada** por Victor el 2026-12-07 y entregada (PR #32). U4
  **aprobada** por Victor el 2026-12-07 y entregada (PR #35). U5 **aprobada**
  por Victor el 2026-12-07.

Entregas:

- **U1 · Ver mi perfil** (hecha): leer el perfil propio, para que la app
  muestre el nombre en Inicio y en Perfil.
- **U2 · Editar mi perfil** (D83): cambiar el nombre y los apellidos
  (`users`) y el nombre de usuario (`auth`). El correo y la fecha de
  nacimiento no se cambian.
- **U3 · Desactivar mi cuenta** (RF-25, RN-68): con la contraseña actual.
- **U4 · Eliminar mi cuenta** (RF-26, RN-14, RN-15): con la contraseña
  actual y 30 días para arrepentirse.
- **U5 · Superusuario** (RF-15, D28): las cuentas de superusuario salen de un
  archivo local que no se sube al repo (U5a), y el superusuario ve la lista de
  cuentas y suspende o levanta la suspensión (U5b).

---

## HU-01 Ver mi perfil (RF-04)

Como persona con sesión iniciada, quiero ver mis datos para saber con qué
cuenta entré.

- **Dado** que inicié sesión, **cuando** pido mi perfil, **entonces** recibo
  mi nombre, apellido paterno, apellido materno (o vacío si no lo puse),
  nombre de usuario y correo.
- **Dado** que no envío token, o envío uno vencido, de otra firma o de una
  sesión cerrada, **cuando** pido mi perfil, **entonces** recibo 401 con
  `not_authenticated` o `access_token_expired`, igual que en el resto de la
  API (D56).
- **Dado** dos cuentas, **cuando** cada una pide su perfil, **entonces** cada
  una recibe solo sus propios datos: no hay forma de pedir el perfil de otra
  cuenta por este endpoint (RNF-02).
- **Dado** que pido mi perfil, **cuando** responde, **entonces** no incluye la
  fecha de nacimiento, el hash de la contraseña, el estado de la cuenta ni si
  es superusuario: la app no los necesita para mostrar el nombre (privacidad
  por defecto).

## HU-02 Editar mi nombre y mis apellidos (RF-04, U2)

Como persona con sesión iniciada, quiero corregir mi nombre y mis apellidos
para que la app me muestre como soy.

- **Dado** que inicié sesión, **cuando** envío un nombre, un apellido paterno
  o un apellido materno nuevos, **entonces** se guardan y recibo mi perfil
  actualizado.
- **Dado** que solo envío algunos de los tres campos, **cuando** se guarda,
  **entonces** los que no envié no cambian.
- **Dado** que envío el apellido materno vacío (`null`), **cuando** se
  guarda, **entonces** queda sin apellido materno (es opcional, RN-07). El
  nombre y el apellido paterno no pueden quedar vacíos (RN-07).
- **Dado** que envío un nombre o apellido con espacios alrededor, **cuando**
  se guarda, **entonces** se guardan sin esos espacios, igual que en el
  registro; vacío o de más de 100 caracteres se rechaza con 422 en ese campo.
- **Dado** que envío la fecha de nacimiento, el correo, el nombre de usuario
  o cualquier otro campo, **cuando** pido guardar, **entonces** recibo 422 y
  nada cambia: la fecha de nacimiento no se cambia después del registro
  (RN-71); el usuario se cambia en HU-03 y el correo no se cambia en U2.
- **Dado** dos cuentas, **cuando** una edita su perfil, **entonces** solo
  cambia el suyo: no hay forma de nombrar otra cuenta (RNF-02).
- **Dado** que no envío token, o envío uno vencido o de una sesión cerrada,
  **cuando** pido guardar, **entonces** recibo 401, como en el resto de la API.

## HU-03 Cambiar mi nombre de usuario (RN-09, RN-10, U2)

Como persona con sesión iniciada, quiero cambiar mi nombre de usuario.

- **Dado** que inicié sesión, **cuando** envío un usuario nuevo que cumple
  RN-10 y nadie más usa, **entonces** se guarda tal como lo escribí y desde
  ese momento entro con él (o con mi correo). Mi sesión sigue abierta.
- **Dado** que el usuario ya lo usa otra cuenta, sin importar mayúsculas,
  **cuando** lo envío, **entonces** recibo 409 `username_taken` y el mío no
  cambia.
- **Dado** que envío mi mismo usuario, o el mismo con otras mayúsculas,
  **cuando** se guarda, **entonces** responde bien (con otras mayúsculas, las
  guarda así): no choca conmigo mismo.
- **Dado** que el usuario no cumple RN-10, **cuando** lo envío, **entonces**
  recibo 422 con el mismo mensaje que en el registro.
- **Dado** que pruebo muchos usuarios seguidos, **cuando** paso el límite de
  intentos, **entonces** recibo 429: así no se puede usar para listar qué
  usuarios existen.
- **Dado** que no envío token, o uno vencido o de una sesión cerrada,
  **cuando** lo pido, **entonces** recibo 401.

## HU-04 Desactivar mi cuenta (RF-25, RN-68, U3)

Como persona con sesión iniciada, quiero desactivar mi cuenta por un tiempo,
sin perderla.

- **Dado** que inicié sesión, **cuando** pido desactivarla con mi contraseña
  actual, **entonces** la cuenta pasa a "desactivada" (RN-12) y se cierran
  todas mis sesiones, también esta: ningún dispositivo sigue dentro.
- **Dado** la contraseña incorrecta, **cuando** lo pido, **entonces** recibo
  422 `current_password_incorrect` y la cuenta sigue activa. Vacía, 422 de
  formato (como en "Cambiar contraseña").
- **Dado** que pruebo muchas contraseñas seguidas, **cuando** paso el límite
  de intentos, **entonces** recibo 429.
- **Dado** mi cuenta desactivada, **cuando** inicio sesión con mi correo o mi
  usuario y mi contraseña, **entonces** entro y la cuenta vuelve a "activa"
  (RN-68; ya lo hace el login).
- **Dado** mi cuenta desactivada, **cuando** uso un token de acceso o de
  renovación de antes, **entonces** recibo 401.
- **Dado** mi cuenta desactivada, **cuando** alguien intenta registrarse con
  mi usuario o mi correo, **entonces** recibe 409: siguen siendo míos.
- **Dado** lo que subí o creé en álbumes de otras personas, **cuando** mi
  cuenta está desactivada, **entonces** sigue visible para sus miembros
  (RN-68). Hoy no hay álbumes: se cumple sin hacer nada y queda escrito para
  el módulo `albums`.
- **Dado** que no envío token, o uno vencido o de una sesión cerrada,
  **cuando** lo pido, **entonces** recibo 401.

## HU-05 Eliminar mi cuenta (RF-26, RN-14, RN-15, U4)

Como persona con sesión iniciada, quiero eliminar mi cuenta y todo lo mío,
con tiempo para arrepentirme.

- **Dado** que inicié sesión, **cuando** pido eliminarla con mi contraseña
  actual, **entonces** la cuenta pasa a "pendiente de eliminación" (RN-12)
  con la fecha del pedido y se cierran todas mis sesiones, también esta.
- **Dado** la contraseña incorrecta, **cuando** lo pido, **entonces** recibo
  422 `current_password_incorrect` y no cambia nada. Vacía, 422 de formato.
  Muchas seguidas: 429.
- **Dado** que pasaron menos de 30 días, **cuando** inicio sesión, **entonces**
  entro y la eliminación se cancela: la cuenta vuelve a "activa" (RN-14; ya
  lo hace el login).
- **Dado** que pasaron 30 días o más, **cuando** intento iniciar sesión,
  **entonces** recibo lo mismo que con una cuenta que no existe (ya lo hace
  el login).
- **Dado** que pasaron 30 días o más, **cuando** corre la purga, **entonces**
  se borra la cuenta, sus sesiones, sus consentimientos y los álbumes de los
  que era dueño con todo su contenido; sus recuerdos, fotos y textos en
  álbumes de otras personas se quedan, con el autor vacío ("usuario
  eliminado", RN-15). Lo hace la base con sus claves foráneas.
- **Dado** que pasaron menos de 30 días, **cuando** corre la purga,
  **entonces** la cuenta no se toca.
- **Dado** la cuenta pendiente de eliminación, **cuando** alguien intenta
  registrarse con su usuario o su correo, **entonces** recibe 409: siguen
  siendo suyos hasta la purga. **Después de la purga** quedan libres: se
  puede registrar una cuenta nueva con ellos.
- **Dado** que no envío token, o uno vencido o de una sesión cerrada,
  **cuando** lo pido, **entonces** recibo 401.

## HU-06 Crear los superusuarios desde un archivo local (D28, D90, U5a)

Como integrante del equipo, quiero que mi cuenta de superusuario se cree sola
desde un archivo que solo está en mi PC, para poder limpiar la base y tenerla
de nuevo sin escribir SQL ni subir contraseñas al repo.

- **Dado** el archivo `superusers.json` junto al `.env` (está en el
  `.gitignore`; el repo solo trae `superusers.example.json`), **cuando**
  arranca la API o corro el comando `seed_superusers`, **entonces** se crea
  cada cuenta del archivo que no existe:
  - activa, con el correo ya verificado y `is_superuser`;
  - con la política vigente aceptada (RN-50);
  - con la contraseña guardada solo como hash.
- **Dado** que el correo ya existe en una cuenta verificada, **cuando** corre,
  **entonces** esa cuenta pasa a superusuario, sin tocar su contraseña ni sus
  datos. Si la cuenta está sin verificar, se salta: pudo registrarla otra
  persona con ese correo y su propia contraseña.
- **Dado** un superusuario que ya no está en el archivo, **cuando** corre,
  **entonces** pierde el rol: el archivo dice quién es superusuario.
- **Dado** una entrada con un dato inválido (formato del usuario o del correo,
  contraseña de menos de 8 o más de 64, menor de 14), o con un usuario que ya
  usa otra cuenta, **cuando** corre, **entonces** esa entrada se salta y el
  log dice cuál es y por qué, sin la contraseña. Las demás siguen y la API
  arranca igual.
- **Dado** que alguna entrada no se puede leer (falta un campo, una fecha mal
  escrita), **cuando** corre, **entonces** esa vez nadie pierde el rol: la
  entrada rota podría ser de alguien que lo tiene.
- **Dado** que el archivo falta, no es JSON o no es una lista, **cuando** corre,
  **entonces** no cambia nada y el log lo dice. Una lista vacía `[]` sí es
  válida: nadie queda como superusuario.
- **Dado** que `SUPERUSERS_FILE` está vacío (las pruebas), **cuando** arranca
  la API, **entonces** no se lee ningún archivo ni se toca ningún rol.
- **Dado** que registro una cuenta desde la app, **cuando** se crea,
  **entonces** nunca es superusuario (D28, D65: el registro rechaza
  `is_superuser`). El archivo es la única forma de crear uno.
- **Dado** que quiero empezar de cero, **cuando** sigo "Limpiar la base local"
  del README (`docker compose down -v`, levantar, migrar y correr
  `seed_superusers`), **entonces** queda la base vacía con solo las cuentas
  del archivo.

## HU-07 Ver la lista de cuentas (RF-15, RN-02, U5b)

Como superusuario, quiero ver las cuentas para encontrar una y saber en qué
estado está.

- **Dado** que soy superusuario, **cuando** pido la lista, **entonces** recibo
  las cuentas de la más nueva a la más antigua, de a 20 por página (hasta
  100). Cada una trae id, usuario, correo, nombre, apellidos, estado (RN-12),
  si es superusuario y la fecha de creación. Nada de fecha de nacimiento,
  contraseña, sesiones ni contenido (RN-02).
- **Dado** un texto de búsqueda, **cuando** pido la lista, **entonces** solo
  vienen las cuentas cuyo usuario o correo empieza con ese texto, sin
  importar mayúsculas.
- **Dado** que hay más cuentas, **cuando** pido la página siguiente con el
  `next_cursor` que me dio la anterior, **entonces** sigue donde quedó, sin
  repetir ni saltar cuentas.
- **Dado** un estado (`status`: sin verificar, activa, desactivada, suspendida
  o pendiente de eliminación), **cuando** pido la lista, **entonces** solo
  vienen las cuentas en ese estado (U5c).
- **Dado** `superuser=true` o `superuser=false`, **cuando** pido la lista,
  **entonces** solo vienen los superusuarios o solo las cuentas normales (U5c).
- **Dado** un filtro junto con la búsqueda y el cursor, **cuando** pido la
  página siguiente, **entonces** se aplican todos a la vez, sin repetir ni
  saltar cuentas.
- **Dado** un estado o un `superuser` que no existe, **cuando** pido la lista,
  **entonces** recibo 422.
- **Dado** que no soy superusuario, **cuando** la pido, **entonces** recibo
  404, como si la ruta no existiera (D60, D91). Sin sesión: 401.

## HU-08 Suspender una cuenta y levantar la suspensión (RF-15, RN-16, RN-17, U5b)

Como superusuario, quiero suspender una cuenta que hace mal uso y levantar la
suspensión cuando corresponda.

- **Dado** una cuenta normal (sin verificar, activa o desactivada), **cuando**
  la suspendo, **entonces**:
  - pasa a "suspendida" con la fecha (`suspended_at`);
  - se cierran todas sus sesiones (RN-17);
  - si su correo está verificado, recibe un correo que le avisa, que sale en
    segundo plano (RN-16, D74). Una cuenta sin verificar no lo recibe: ese
    correo puede ser de alguien que nunca se registró (D92).
- **Dado** una cuenta suspendida, **cuando** intenta iniciar sesión o recuperar
  la contraseña, **entonces** no puede (RN-17; ya lo hacen el login y la
  recuperación).
- **Dado** una cuenta suspendida, **cuando** levanto la suspensión,
  **entonces** vuelve a "activa", o a "sin verificar" si nunca verificó el
  correo. No recibe correo (RN-16). Entra con su contraseña de siempre.
- **Dado** un superusuario (otro o yo), **cuando** intento suspenderlo,
  **entonces** recibo 409 `cannot_suspend_superuser`: el rol se quita en el
  archivo (HU-06).
- **Dado** una cuenta pendiente de eliminación, **cuando** intento
  suspenderla, **entonces** recibo 409 `account_pending_deletion`: la purga
  la va a borrar y la base no deja tener los dos estados a la vez.
- **Dado** que la cuenta ya está suspendida (o ya no lo está), **cuando**
  repito la acción, **entonces** recibo 204 sin cambios ni correo nuevo
  (idempotente).
- **Dado** un id que no existe, **cuando** suspendo o levanto, **entonces**
  recibo 404. Si no soy superusuario, también 404 (D60).
- **Dado** una cuenta suspendida, **cuando** los miembros de sus álbumes los
  abren, **entonces** siguen viendo sus recuerdos (RN-16). Se cumple cuando
  llegue `albums`: la suspensión no borra nada.

## Reglas para las entregas siguientes

- **Fecha de nacimiento fija** (RN-71, registrada en el 05 el 2026-11-29):
  después del registro la fecha de nacimiento no se puede cambiar desde la
  app. U2 la cumple: ningún endpoint la acepta.
- **Cambiar el correo**: fuera de U2 (D83). Si llega, el correo nuevo vale
  solo después de verificarlo.
