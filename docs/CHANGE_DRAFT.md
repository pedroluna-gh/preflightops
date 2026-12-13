# Preparar un cambio desde el catálogo y el número de PR

Desde la raíz de una copia revisada de PreflightOps, con las dependencias de ejecución
instaladas, usá un catálogo local autorizado y elegí un archivo nuevo en una carpeta
privada. Para ensayar con el catálogo sintético incluido, ejecutá

```sh
python -m scripts.change_draft --services examples/services-high-risk.yaml --pr-number 42 --change-type deployment --output proposed.yaml
```

El script funciona sin red. Del PR sólo recibe el número positivo, de hasta diez dígitos.
En un workflow se puede pasar el número del evento como variable de entorno y citarla al
invocar el script. No le entregues el evento completo, título, cuerpo, comentarios,
credenciales ni datos de autores. El identificador `PR-42` sólo identifica al PR dentro
del repositorio de origen.

## Qué se reutiliza

- Con una sola entrada se toma su nombre. Si hay varias, indicá el nombre exacto con
  `--service checkout-api`. Las coincidencias ambiguas se rechazan.
- El script procesa el catálogo completo en memoria con un límite de 1 MiB. Usá una
  exportación mínima con `name`, `environment` y, cuando corresponda, `rollback_required`.
  El identificador del servicio debe ser publicable en el contexto del cambio.
- Se sugiere el entorno habitual si es `production`, `staging`, `development`, `test`,
  `qa` o `sandbox`. Confirmá el destino real. Un alias como `prod` queda pendiente.
- Si se omite `--change-type`, se solicita el tipo. Los campos de recuperación,
  monitoreo y validación quedan pendientes. Se omite recuperación sólo cuando el
  entorno es conocido, ajeno a producción y el catálogo indica `rollback_required: false`.

## Confirmación humana

La salida usa `draft_change` y `missing_fields`. El motor rechaza ese borrador como
entrada. El código de salida 0 sólo indica creación del archivo. El código 2 indica un
error de entrada o escritura. El script nunca reemplaza archivos existentes.

1. Revisá el destino y el tipo. Completá los campos pendientes con evidencia autorizada.
   Para producción, incluí siempre la recuperación. Si la política exige monitores,
   indicá las referencias específicas del servicio y su entorno.
2. Tras revisar los valores, copiá únicamente el contenido de `draft_change` bajo la
   clave `change` de un archivo nuevo de [solicitud v1](../schemas/change-request-v1.schema.json).
   Seguí la estructura del [ejemplo](../examples/change-low-risk.yaml) con tus propios datos.
3. Evaluá el archivo con la política aplicable y el catálogo de origen. La decisión
   sigue en manos de la persona autorizada. Conservá el borrador sólo durante el plazo
   acordado y excluilo de publicaciones, artefactos y commits.

Para regresar al flujo anterior, omití el script y usá el archivo de cambio preparado
por el responsable. El catálogo y el PR permanecen intactos.
