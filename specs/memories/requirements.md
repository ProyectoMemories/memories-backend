# Spec: memories — Requisitos

- Módulo: `memories` (recuerdos, con la generación de su archivo: D13,
  04-arquitectura §2)
- Requisitos: RF-08 (generar, ver y eliminar un recuerdo), RF-12 (formato:
  collage o libro) y la parte del servidor de RF-22 (descargar el recuerdo)
- Reglas vigentes: RN-05 (permisos por rol), RN-15 (cuenta eliminada), RN-29
  (el recuerdo es de un álbum), RN-31 (tope de fotos configurable), RN-33
  (quién crea y quién borra), RN-36 (título de hasta 100), RN-54 a RN-58
  (contenido, formato, inmutable), RN-59 (tope de recuerdos por usuario),
  RN-60 (el lector ve todo el álbum), RN-26 (borrar el álbum borra sus
  recuerdos)
- Decisiones: D19, D33, D34, D37, D39, D45, D60, D69, D74, D97, D98
- Modelo físico: memories-physical-v1.11.sql, tablas `memory`, `memory_item`
  y `memory_page`. **No cambia el modelo.**
- Mockup: "Recuerdos 4.0", V4Generar1, V4Generar1Textos, V4Generar2,
  V4Generando, V4RecuerdoCollage, V4RecuerdoLibro, V4AlbumRecuerdos,
  V4EliminarRecuerdo, V4RecuerdoEditor y V4RecuerdoLector (W4Generar y
  W4Recuerdo en PC).
- Estado: M1 **aprobada** por Victor el 2026-12-28 (D108, RN-92), con P1 a P8
  tal como están abajo.

Entregas (un PR del backend y luego uno del frontend por cada una, D78):

- **M1 · Generar y ver recuerdos** (RF-08, RF-12 y la descarga de RF-22):
  elegir fotos y textos del álbum, ordenarlos, ponerle título y generar el
  collage o el libro; ver los recuerdos del álbum, abrir uno, descargarlo y
  borrarlo. Esta spec.
- **M2 · Compartir un recuerdo** (RF-09 y la invitación a un recuerdo de
  RF-21; RN-45 a RN-48): después.
- **M3 · Calendario de recuerdos y búsqueda** (RF-13 y RF-19): después, junto
  con lo que falta del álbum.

---

# M1 · Generar y ver recuerdos

## HU-01 Generar un recuerdo (RF-08, RN-33, RN-56)

Como dueño o editor de un álbum, quiero elegir y ordenar fotos y textos del
álbum y ponerles un título, para guardar ese momento como un recuerdo.

- **Dado** un título y una lista ordenada de elementos del álbum, **cuando**
  genero el recuerdo, **entonces** queda guardado a mi nombre, con la fecha
  de hoy, y empieza a generarse su archivo (P1).
- Cada elemento es uno de estos (RN-56, D37):
  - una **foto sin su texto**;
  - una **foto con su texto**: entra con el texto que la foto tiene al
    generar;
  - un **texto suelto** del álbum.
- **Dado** que elijo una foto que tiene texto, **cuando** la mando sin
  marcar el texto, **entonces** entra solo la foto ("Quitar texto" del
  mockup).
- **Dado** un elemento que no es de este álbum, o un texto que va ligado a
  una foto mandado como texto suelto, **cuando** genero, **entonces** recibo
  422 y no se guarda nada.
- **Dado** que pido "foto con su texto" de una foto sin texto, **entonces**
  recibo 422.
- **Dado** que el mismo elemento aparece dos veces en el recuerdo,
  **entonces** recibo 422. Sí puede usarse en otros recuerdos (RN-56).
- **Dado** que no mando ningún elemento, o mando más de 10 fotos (el tope es
  configurable, RN-31), **entonces** recibo 422.
- **Dado** un título vacío o de más de 100 caracteres sin contar los espacios
  de los bordes, **entonces** recibo 422 (RN-36).
- **Dado** que soy lector, **entonces** recibo 403 `album_permission_denied`
  (RN-05). **Dado** que no soy miembro, **entonces** recibo 404 (D60).
- **Dado** que ya llegué al tope de recuerdos por usuario, **entonces**
  recibo 422 `too_many_memories` (RN-59, P5), como los otros topes
  (`too_many_tags`, `album_full`).

## HU-02 El formato sale solo (RF-12, RN-57, D34)

Como quien genera un recuerdo, quiero que la app arme el archivo sin que yo
elija el formato.

- **Dado** que todos los elementos son fotos sin texto, **entonces** el
  recuerdo es un **collage**: una sola imagen con todas las fotos, en el
  orden elegido (P2).
- **Dado** que hay al menos un texto (suelto o de una foto), **entonces** es
  un **libro**: una página por elemento, en el orden elegido (P2, P3).
- **Dado** un texto tan largo que no cabe en su página, **entonces** sigue en
  la página siguiente (P3).

## HU-03 Esperar a que se genere (P1)

Como quien generó un recuerdo, quiero saber cuándo está listo.

- **Dado** que acabo de generar, **cuando** pido el recuerdo, **entonces**
  está "generándose" hasta que sus páginas están guardadas, y después
  "listo".
- **Dado** que la generación falla (por ejemplo, el archivo de una foto ya
  no está), **entonces** el recuerdo queda "falló" y solo se puede borrar.
  No guarda páginas a medias.
- **Dado** que la API se reinició mientras generaba, **entonces** un recuerdo
  que lleva más de 10 minutos "generándose" se muestra como "falló".

## HU-04 Ver los recuerdos del álbum (RF-08, RN-60)

Como miembro de un álbum (dueño, editor o lector), quiero ver sus recuerdos.

- **Dado** que soy miembro, **cuando** abro los recuerdos del álbum,
  **entonces** los veo del más reciente al más antiguo, de a 30, con
  "cargar más" (P6).
- Cada uno trae el título, el formato, el estado, la fecha de generación,
  quién lo creó ("una cuenta eliminada" si ya no existe, RN-15), cuántas
  páginas tiene y si puedo borrarlo.
- **Dado** que no soy miembro, **entonces** recibo 404 (D60).
- El álbum dice cuántos recuerdos tiene, para la pestaña "Recuerdos" sin
  pedir la lista (P6).

## HU-05 Abrir y descargar un recuerdo (RF-08, RF-22, RN-48)

Como miembro de un álbum, quiero abrir un recuerdo listo y descargarlo.

- **Dado** un recuerdo listo, **cuando** pido su página *n*, **entonces**
  recibo la imagen (JPEG) con caché privada, como las fotos (D98). La
  miniatura de cada página sirve para la lista.
- La misma imagen sirve para descargarlo: un collage es una imagen; un
  libro, una imagen por página (RN-57, P8).
- **Dado** un recuerdo que se está generando o que falló, o una página que no
  existe, **entonces** recibo 404.
- **Dado** un recuerdo de otro álbum con un id válido, **entonces** recibo
  404 (D60).

## HU-06 Borrar un recuerdo (RF-08, RN-33, RN-58)

Como quien creó un recuerdo, o como dueño del álbum, quiero borrarlo.

- **Dado** que lo creé y sigo siendo dueño o editor del álbum, o que soy el
  dueño, **cuando** lo borro, **entonces** se borra completo, con sus
  páginas (RN-33). Las fotos y los textos del álbum no cambian.
- **Dado** que soy editor y no lo creé, o soy lector, **entonces** recibo
  403 `album_permission_denied`, como al borrar un
  texto ajeno.
- Un recuerdo de una cuenta eliminada solo lo borra el dueño (RN-15).
- Un recuerdo que falló también se borra así.

## HU-07 El recuerdo no cambia (RN-58, D19, D33)

- No hay forma de cambiar un recuerdo: ni título, ni elementos, ni orden.
- **Dado** que después se borra o se cambia una foto o un texto del álbum,
  **entonces** el recuerdo ya generado se ve igual: sus páginas son
  archivos propios.
- **Dado** que se borra el álbum, **entonces** se borran sus recuerdos con
  sus páginas (RN-26).

## Pruebas obligatorias (RNF-02)

- Cada endpoint, con cada rol: dueño, editor, lector y alguien de afuera.
- Un recuerdo y una página de otro álbum, con ids válidos: 404.
- Una foto o un texto de otro álbum dentro de la lista de elementos: 422.

---

## Decisiones de M1 (aprobadas el 2026-12-28, D108)

| # | Pregunta | Propuesta |
|---|---|---|
| P1 | ¿Dónde y cuándo se arma el archivo? | **En el servidor, con Pillow, en segundo plano**, como propone el 04 §2. `POST` responde 202 con el recuerdo "generándose", y la app pregunta cada 2 s hasta que esté listo (pantalla V4Generando). Así sale igual en Android y en web, y la app no sube imágenes que la API no puede comprobar. Si la API se reinicia a mitad, el recuerdo pasa a "falló" a los 10 minutos. |
| P2 | ¿Cómo se ve el archivo? | Imágenes JPEG de **1440 × 1800 px** (4:5, vertical, como el mockup) sobre el fondo crema de la app. **Collage:** una plantilla fija para cada cantidad de fotos, de 1 a 10. **Libro:** cada página es la foto en un marco tipo polaroid con el texto abajo en Fraunces itálica (V4RecuerdoLibro); un texto suelto ocupa la página entera. Las fuentes van empaquetadas en el backend con su licencia OFL, como en la app (D79). |
| P3 | ¿Qué pasa con un texto largo? | La letra se achica hasta un mínimo; si aún no cabe, **el texto sigue en la página siguiente**, sin repetir la foto. Por eso el libro puede tener más páginas que elementos. La app lo dice como "de al menos N páginas" antes de generar. |
| P4 | ¿El título va en las páginas? | **No**, como en el mockup: el título y la fecha se ven en la pantalla del recuerdo. Las páginas descargadas solo llevan fotos y textos. |
| P5 | ¿Cuál es el tope de recuerdos por usuario (RN-59)? | Una variable de entorno, **`MAX_MEMORIES_PER_USER`, con 200 por defecto**, que cuenta los recuerdos que creé en todos los álbumes. El número real se decide con los planes, que siguen pendientes. Las fotos por recuerdo van en `MAX_PHOTOS_PER_MEMORY`, con 10 (RN-31). |
| P6 | ¿Cómo se listan? | Del más reciente al más antiguo, **de a 30 con cursor**, como las fotos y los textos. El álbum trae `memory_count`, como `standalone_description_count`. |
| P7 | ¿Qué pasa con la cuenta del creador? | Como en las fotos: si se elimina la cuenta, el recuerdo se queda con "una cuenta eliminada" y solo lo borra el dueño (RN-15). Si el creador sale del álbum, también pierde el permiso de borrar, porque ya no es miembro. |
| P8 | ¿La descarga (RF-22) entra en M1? | **Sí**: en el backend son las mismas imágenes de las páginas, así que no agrega endpoints. En la app es el botón "Descargar", como en A4c (D105). Un libro se baja página por página; bajarlo como un solo archivo (PDF o video) queda fuera del MVP (D34). |
