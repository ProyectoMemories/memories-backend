# Spec: política de privacidad — Tareas

Rama: `feat/privacy-policy`. Un commit por tarea; `/check` en verde antes de
cada commit.

- [x] `PrivacyPolicy`, `GetPrivacyPolicy` y `load_privacy_policy` con el archivo `2026-11-borrador.md` · tests del cargador (versión inexistente, `..`)
- [x] `AuthModule` carga la política y `RegisterUser` usa su versión; las pruebas pasan a `2026-11-borrador` · test: la API no arranca sin el archivo
- [x] `GET /api/v1/legal/privacy-policy` · tests de la API (sin token, versión, caché, igual a la del consentimiento)
- [x] README y guía del backend en Drive
- [x] Prueba manual en `/docs` contra el Docker local
