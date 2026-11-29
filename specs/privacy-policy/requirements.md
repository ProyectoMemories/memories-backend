# Spec: política de privacidad — Requisitos

- Módulo: `auth` (dueño del consentimiento, RN-50)
- Requisitos: RF-23 (registro con aceptación de la política)
- Reglas vigentes: RN-49, RN-50, RN-51, RN-52
- Decisiones: D65, D84 (01-decisiones)
- Estado: **aprobada** por Victor el 2026-11-29

Hoy la app pide aceptar la política de privacidad sin poder mostrarla: el
texto no existía (P27). Con D84, Claude redactó un borrador (Drive,
"Política de privacidad — borrador 2026-11 (no revisado por un abogado)") y el
backend lo entrega para que la app lo muestre.

---

## HU-01 Leer la política de privacidad vigente

Como persona que se registra (o que ya tiene cuenta), quiero leer la política
de privacidad que acepto.

- **Dado** que la API está levantada, **cuando** pido la política, **entonces**
  recibo su versión y su texto, sin necesidad de iniciar sesión.
- **Dado** que la versión vigente es la de `PRIVACY_POLICY_VERSION`, **cuando**
  pido la política y luego me registro, **entonces** la versión que leí es la
  misma que se guarda en mi consentimiento (RN-50).
- **Dado** que `PRIVACY_POLICY_VERSION` nombra una versión sin texto, **cuando**
  arranca la API, **entonces** no arranca y dice qué archivo falta: nunca se
  pide aceptar una versión que nadie puede leer.
- **Dado** que el texto es un borrador, **cuando** se muestra, **entonces** dice
  que es un borrador no revisado por un abogado (D84). Antes de usarlo con
  personas reales hace falta la versión aprobada, con los datos [PENDIENTE]
  completos.
