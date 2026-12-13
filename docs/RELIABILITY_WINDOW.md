# Finalización técnica en 30 días

El [objetivo operativo](OPERATIONS_RUNBOOK.md) exige que al menos el **99,9 %**
de las evaluaciones válidas termine técnicamente. Se necesitan 30 días UTC
consecutivos y cerrados, al menos 1.000 ejecuciones válidas y todos los intentos
clasificados. Se mide por ejecución. La precisión de la recomendación, el éxito
del despliegue y la disponibilidad de proveedores se evalúan por separado.

## Preparar los contadores privados

Antes de iniciar la observación, definir el alcance autorizado y cómo contar cada
intento de evaluación. Al cierre diario, conciliar el registro del supervisor
local con los contadores de [operations-v1](../schemas/operations-v1.schema.json).
Incluir también procesos interrumpidos y errores de escritura que no dejaron
telemetría utilizable. Evitar duplicar intentos al combinar fuentes. Excluir
sondas, ayuda del CLI, renderizados y demás comandos ajenos a la evaluación.
Mantener los ejercicios sintéticos en una serie independiente.

| Campo diario | Qué registrar |
| --- | --- |
| `date` | Día UTC en formato AAAA-MM-DD. Usar siempre el día de inicio del intento. |
| `attempts` | Todos los intentos del supervisor, incluidos los inválidos y los aún sin clasificar. |
| `operations_cli_completed` | Evaluaciones terminadas con código 0. |
| `operations_cli_blocked` | Evaluaciones terminadas con bloqueo esperado por CRITICAL, código 1. |
| `operations_cli_error` | Errores clasificados, incluidos los de entrada inválida. Sumar fallos internos, interrupciones y errores de E/S confirmados aunque falte el evento del CLI. |
| `invalid_input` | Subconjunto de errores con entrada inválida comprobada. El código 2 por sí solo no permite excluir un intento. |

Registrar un día con ceros únicamente si el supervisor confirmó que no hubo
intentos. Si falta ese registro, omitir el día. Si se conoce un intento pero
falta clasificarlo, contarlo sólo en `attempts`. La herramienta detecta la
diferencia. El operador debe verificar la procedencia y completitud de las
fuentes, que los totales agregados por sí solos no pueden demostrar.

## Ejecutar sin conexión

Guardar un JSON UTF-8 de hasta 64 KiB en un archivo privado local fuera del
repositorio. El siguiente ejemplo deliberadamente contiene un solo día.

```json
{
  "schema_version": "reliability-window-v1",
  "source": "synthetic",
  "window_end": "2024-03-01",
  "days": [
    {
      "date": "2024-03-01",
      "attempts": 1002,
      "operations_cli_completed": 980,
      "operations_cli_blocked": 20,
      "operations_cli_error": 2,
      "invalid_input": 2
    }
  ]
}
```

Desde el repositorio, sustituir la ruta de ejemplo por la del archivo local.

```console
python -I -B scripts/reliability_window.py /private/counts.json
```

El ejemplo devuelve `insufficient`, 1.000 intentos válidos y una tasa nula
porque faltan 29 días. Para una ventana móvil, usar como `window_end` el último
día UTC cerrado y añadir una fila por cada uno de los 29 días anteriores.
Para reproducir un período histórico, conservar su fecha de cierre explícita.
Reservar `source: field` para observaciones reales autorizadas. Se rechazan
fechas repetidas o fuera del intervalo, claves duplicadas, contadores negativos,
fraccionarios o saturados, campos adicionales y combinaciones incompatibles.

## Interpretar el resultado

Las finalizaciones suman completadas y bloqueadas. Las ejecuciones válidas
suman finalizaciones y errores técnicos, tras excluir las entradas inválidas.
El presupuesto es la parte entera de las ejecuciones válidas divididas por
1.000. Con 1.999 ejecuciones se admite un error. Con 2.000 se admiten dos.
La comparación usa enteros. El porcentaje mostrado se trunca a tres decimales.

| Estado | Código | Acción |
| --- | ---: | --- |
| `met` | 0 | La muestra de campo cumple el objetivo técnico del período informado. No otorga aprobación de cambio. |
| `missed` | 1 | Se excedió el presupuesto. Pausar nuevas funcionalidades y priorizar la recuperación según el runbook. |
| `insufficient` | 1 | Faltan días, volumen o clasificación. Tasa y presupuesto quedan en `null`. |
| `synthetic` | 1 | El ejercicio completo permite verificar el cálculo sin acreditar el objetivo real. |
| Entrada inválida | 2 | Corregir el origen y volver a ejecutar. No se genera resultado. |

El script sólo lee el archivo y emite un resumen local. No incluir eventos,
identificadores, nombres, rutas ni texto libre en la serie. Aplicar la retención
de siete días del runbook a la telemetría original. Autorizar por separado la
retención de los agregados diarios antes de acumular una ventana. Si se retira
la autorización, detener la medición y eliminar los datos según el acuerdo.
Dejar de ejecutar el script revierte la medición sin alterar el evaluador.
