# Spec: users — Requisitos

- Módulo: `users` (y `auth` para el nombre de usuario, que es credencial: D81)
- Requisitos: RF-04 (ver y editar el perfil), RF-25 (desactivar la cuenta),
  RF-26 (eliminar la cuenta; Lista de requisitos)
- Reglas vigentes: RN-07 (datos del perfil), RN-08 (edad mínima), RN-09
  (usuario único y que se puede cambiar), RN-10 (formato del usuario), RN-71
  (la fecha de nacimiento no se cambia), RN-12 (estados de la cuenta), RN-67
  (sesiones), RN-68 (desactivar: lo subido sigue visible y se reactiva al
  entrar), RN-14 (eliminar: 30 días para arrepentirse; después se borra
  todo), RN-15 (sus recuerdos en álbumes ajenos quedan como "usuario
  eliminado")
- Decisiones: D13, D60, D69, D78, D81, D82, D83, D87, D88, D89 (01-decisiones)
- Estado: U1 **aprobada** por Victor el 2026-11-27 y entregada (PR #27). U2
  **aprobada** por Victor el 2026-11-29 y entregada (PR #28). U3
  **aprobada** por Victor el 2026-12-07 y entregada (PR #32). U4
  **aprobada** por Victor el 2026-12-07.

Entregas:

- **U1 · Ver mi perfil** (hecha): leer el perfil propio, para que la app
  muestre el nombre en Inicio y en Perfil.
- **U2 · Editar mi perfil** (D83): cambiar el nombre y los apellidos
  (`users`) y el nombre de usuario (`auth`). El correo y la fecha de
  nacimiento no se cambian.
- **U3 · Desactivar mi cuenta** (RF-25, RN-68): con la contraseña actual.
- **U4 · Eliminar mi cuenta** (RF-26, RN-14, RN-15): con la contraseña
  actual y 30 días para arrepentirse.
- Después, en esta misma spec: las funciones del superusuario (RF-15, U5).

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

## Reglas para las entregas siguientes

- **Fecha de nacimiento fija** (RN-71, registrada en el 05 el 2026-11-29):
  después del registro la fecha de nacimiento no se puede cambiar desde la
  app. U2 la cumple: ningún endpoint la acepta.
- **Cambiar el correo**: fuera de U2 (D83). Si llega, el correo nuevo vale
  solo después de verificarlo.
