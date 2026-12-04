## Context

El proyecto personal dispone de fixtures y pruebas de CI. Una observación real requiere
consentimiento, una recomendación emitida con la política fijada, una etiqueta humana
obtenida por separado y un período de seguimiento. Al diseñar el piloto no se dispone de
una muestra con estas características.

## Decisions

| Opción | Evidencia que permite obtener | Costo y límite |
| --- | --- | --- |
| Conservadora | Una planilla libre por revisión | Puesta en marcha rápida. Las definiciones pueden variar entre revisores. |
| Balanceada | Registros locales con schema cerrado, línea base y protocolo de etiquetado | Exige disciplina manual. Permite reconstruir numeradores, denominadores y exclusiones. |
| Enterprise | Captura continua en sistemas de cambio y tablero central | Requiere permisos, operación de datos y participantes que el proyecto todavía debe conseguir. |

Se adopta la opción balanceada. El operador valida filas con el schema, reserva una cohorte
para evaluación y registra la versión de la política y los umbrales por ronda. Se conserva
el formato v1 junto a su versión de protocolo. Una modificación que cambie la semántica de
una etiqueta o de un denominador requiere una versión nueva y un análisis separado.

## Risks / Trade-offs

La selección voluntaria puede sesgar la muestra. El informe identifica estratos vacíos,
pérdidas de seguimiento, incertidumbre y desacuerdos de etiquetado. Un único operador
puede ensayar el procedimiento. Para acreditar la precisión que permitiría recomendar
un bloqueo se necesita una referencia humana revisada y evidencia representativa.

Los registros y cualquier correspondencia privada permanecen bajo control del operador.
El repositorio sólo contiene el protocolo, el schema y pruebas sintéticas. La recuperación
consiste en detener la captura y continuar el proceso humano habitual.
