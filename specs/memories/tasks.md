# Spec: memories — Tareas

Rama: `feat/memories-generate`. Un commit por tarea, con ruff, mypy,
lint-imports y pytest en verde antes de cada uno.

## M1 · Generar y ver recuerdos (backend)

- [x] Spec aprobada (P1 a P8) · D108 en el 01 y RN-92 en el 05
- [x] Módulo `memories` vacío con sus cuatro círculos y los contratos de import-linter (incluido "memories solo usa CurrentUser y MemorySources")
- [x] Entidades: `Memory`, `MemoryItem`, `shown_status`, `can_be_deleted_by`, `output_type_for`, `check_choices`, `memory_title` y errores · pruebas unitarias
- [x] Configuración: `MAX_MEMORIES_PER_USER`, `MAX_PHOTOS_PER_MEMORY` y `MEMORY_GENERATION_TIMEOUT_MINUTES`, con sus valores por defecto y comentadas en `.env.example`
- [x] albums: `MemorySources` (rol y elementos del álbum filtrados por álbum) · pruebas con cada rol y con ids de otro álbum
- [x] Gateway `SqlMemoryGateway`: guardar con elementos, listar con cursor, buscar, contar por creador con bloqueo, páginas y borrar · pruebas contra PostgreSQL (restricciones, cascada, RN-58)
- [x] `PillowPageRenderer` con las fuentes empaquetadas (OFL): collage de 1 a 10 fotos, páginas del libro, texto que sigue en otra página, sin EXIF · pruebas
- [x] `S3PageStorage` y `CleanUpPages` (prefijo `memories/`) · pruebas con dobles y con MinIO
- [x] Casos de uso `GenerateMemory` y `RenderMemory` (en segundo plano, `failed` si algo falla) · pruebas con dobles
- [x] Casos de uso `ListMemories`, `GetMemory`, `GetMemoryPage` y `DeleteMemory` · pruebas con dobles
- [x] Controllers y respuestas: los seis endpoints, `memory_count` en el álbum · pruebas HTTP con cada rol (RNF-02) y el recorrido completo
- [x] Composición en `main.py` y la limpieza periódica de páginas
- [x] README (sección "Recuerdos (M1)"), Guía del backend en Drive y Lista de requisitos (RF-08, RF-12, RF-22 "En curso")
- [ ] Prueba manual en `/docs` contra el Docker local

## M1b · El libro junta las fotos con sus textos (D109)

Rama `feat/memories-book-texts` (sale de `fix/memories-openapi-tag`, que
lleva la etiqueta `memory` del OpenAPI). No cambia la `0001` ni
`.env.example`.

- [x] Spec aprobada (Pb1 a Pb6) · D109 en el 01, RN-93 en el 05 (después reemplazada por RN-95, D110) y el GIF como "No MVP" en la Lista (RF-36)
- [x] `book_entries` y `BookEntry` · pruebas unitarias
- [x] `PillowPageRenderer.book` con las tres alturas y Nunito Sans (OFL) · pruebas
- [x] `RenderMemory` usa `book_entries` · pruebas con dobles (las tres en un commit: el puerto `book` cambia de tipo y no compila por partes)
- [x] README y Guía del backend en Drive
- [x] Segunda prueba manual (2026-12-29): una foto salió sin texto → reparto proporcional (D110, RN-95), aprobado
- [x] `book_entries` reparte en proporción · pruebas
- [x] README y Guía del backend en Drive (reparto proporcional)
- [ ] Prueba manual en `/docs` y en la app contra el Docker local
