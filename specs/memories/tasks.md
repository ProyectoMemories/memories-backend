# Spec: memories — Tareas

Rama: `feat/memories-generate`. Un commit por tarea, con ruff, mypy,
lint-imports y pytest en verde antes de cada uno.

## M1 · Generar y ver recuerdos (backend)

- [ ] Spec aprobada (P1 a P8) · D108 en el 01 y, si se aprueba P3, RN-92 en el 05
- [ ] Módulo `memories` vacío con sus cuatro círculos y los contratos de import-linter (incluido "memories solo usa CurrentUser y MemorySources")
- [ ] Entidades: `Memory`, `MemoryItem`, `shown_status`, `can_be_deleted_by`, `output_type_for`, `check_items`, `check_title` y errores · pruebas unitarias
- [ ] Configuración: `MAX_MEMORIES_PER_USER`, `MAX_PHOTOS_PER_MEMORY` y `MEMORY_GENERATION_TIMEOUT_MINUTES`, con sus valores por defecto y comentadas en `.env.example`
- [ ] albums: `MemorySources` (rol y elementos del álbum filtrados por álbum) · pruebas con cada rol y con ids de otro álbum
- [ ] Gateway `SqlMemoryGateway`: guardar con elementos, listar con cursor, buscar, contar por creador con bloqueo, páginas y borrar · pruebas contra PostgreSQL (restricciones, cascada, RN-58)
- [ ] `PillowPageRenderer` con las fuentes empaquetadas (OFL): collage de 1 a 10 fotos, páginas del libro, texto que sigue en otra página, sin EXIF · pruebas
- [ ] `S3PageStorage` y `CleanUpPages` (prefijo `memories/`) · pruebas con dobles y con MinIO
- [ ] Casos de uso `GenerateMemory` y `RenderMemory` (en segundo plano, `failed` si algo falla) · pruebas con dobles
- [ ] Casos de uso `ListMemories`, `GetMemory`, `GetMemoryPage` y `DeleteMemory` · pruebas con dobles
- [ ] Controllers y respuestas: los seis endpoints, `memory_count` en el álbum · pruebas HTTP con cada rol (RNF-02) y el recorrido completo
- [ ] Composición en `main.py` y la limpieza periódica de páginas
- [ ] README (sección "Recuerdos (M1)"), Guía del backend en Drive y Lista de requisitos (RF-08, RF-12, RF-22 "En curso")
- [ ] Prueba manual en `/docs` contra el Docker local
