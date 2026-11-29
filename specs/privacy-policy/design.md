# Spec: política de privacidad — Diseño

Fase: Implementación. Clean Architecture (D69).

## 1. Contrato

`GET /api/v1/legal/privacy-policy` · sin autenticación

| Respuesta | Cuándo | Cuerpo |
|---|---|---|
| 200 | Siempre | `{"version": "2026-11-borrador", "text": "# Política de privacidad de Memories\n..."}` |

- `text` es Markdown sencillo: títulos `#` y `##`, párrafos, listas con `-` y
  negritas con `**`. La app lo dibuja con esos cuatro elementos.
- Cabecera `Cache-Control: no-cache`: el registro guarda la versión vigente
  del servidor (el cliente solo manda `accepts_privacy_policy`), así que nadie
  debe leer un texto viejo guardado en caché justo después de un cambio de
  versión (RN-50).
- Sin límite de intentos: es público, no revela nada y se lee de memoria.

## 2. Capas (en `auth`)

- `entities/privacy_policy.py`: `PrivacyPolicy(version, text)`, inmutable.
- `use_cases/get_privacy_policy.py`: `GetPrivacyPolicy(policy).execute()`.
- `adapters/services/privacy_policies/<versión>.md`: un archivo por versión.
  Hoy, `2026-11-borrador.md` (el borrador de Drive).
- `adapters/services/privacy_policy_files.py`: `load_privacy_policy(version)`
  lee el archivo al arrancar. La versión solo puede tener letras, números,
  `.`, `_` y `-`, para que no salga de la carpeta. Si falta el archivo,
  `PrivacyPolicyNotFoundError` con la ruta, y la API no arranca.
- `adapters/controllers/legal_controller.py`: `legal_router` con prefijo
  `/api/v1/legal`; `main.py` lo monta junto al de auth.
- `adapters/presenters/responses.py`: `PrivacyPolicyResponse`.
- `frameworks/composition.py`: `AuthModule` carga la política una vez.
  `RegisterUser` recibe `policy.version` de ese mismo objeto, así la versión
  que se lee y la que se guarda no pueden diferir.

La ruta va en `/api/v1/legal` y no en `/api/v1/auth` porque no es de la
sesión; el código vive en `auth` porque `auth` es dueño del consentimiento
(no se crea un módulo nuevo).

## 3. Pruebas

- Cargador: lee el archivo; versión inexistente → error con la ruta; versión
  con `/` o `..` → error.
- API: 200 sin token, con la versión de `Settings` y texto no vacío;
  `Cache-Control: no-cache`.
- Registro: la versión guardada en `privacy_consent` es la que devuelve el
  endpoint.
- `create_app` con una versión sin archivo falla al arrancar.
- Las pruebas usan `PRIVACY_POLICY_VERSION = "2026-11-borrador"` (hoy
  `"2026-11"`), igual que `.env.example`.

## 4. Riesgos

- **Texto sin revisión legal:** es un borrador con datos [PENDIENTE]. No se
  despliega con personas reales hasta tener la versión aprobada (D84).
- **Cambiar de versión:** una versión nueva es un archivo nuevo más el cambio
  de `PRIVACY_POLICY_VERSION`. Una pantalla abierta desde antes del cambio
  todavía muestra el texto viejo; si eso importa, `register` podrá recibir la
  versión leída y rechazarla si no es la vigente. Pedir que las cuentas existentes acepten la
  nueva queda para cuando haya una versión aprobada.
- **Guía del backend en Drive y README:** se actualizan en el mismo PR.
