# Acta de revisión del piloto

Abrir una copia privada por cohorte y versión de política. Completar las columnas de resultados al finalizar la ventana de seguimiento. Una casilla vacía identifica información pendiente. Para una tasa sin denominador, escribir «sin estimación». Conservar la justificación privada y compartir únicamente los agregados autorizados. Las definiciones, fórmulas y límites de decisión están en el [procedimiento del piloto](PILOT_RUNBOOK.md).

## Acuerdo previo

| Dato que se ratifica antes de admitir cambios | Valor o referencia privada |
| --- | --- |
| Objetivo, alcance y exclusiones | |
| Responsable de recogida y soporte | |
| Revisor de referencia, segundo revisor y coincidencias de roles | |
| Responsable de autorizar la decisión final | |
| Ventanas de baseline, calibración, holdout y seguimiento | |
| Rúbrica de clasificación y definición previa de impacto crítico | |
| Versiones verificadas de paquete, política y esquema | |
| Estratos que deben estar representados y regla de muestreo | |
| Regla de asignación por familia y momento de congelación | |
| Umbrales aceptados, versión y fecha de ratificación | |
| Custodio del consentimiento, acceso y plazo de borrado | |
| Canal privado de soporte, bajas e incidentes | |

## Cobertura y trazabilidad

| Recuento | Baseline | Calibración | Holdout |
| --- | --- | --- | --- |
| Cambios elegibles y estratos presentes | | | |
| Consentimientos obtenidos y retiros | | | |
| Excluidos, con motivo agregado | | | |
| Filas admitidas y filas inválidas | | | |
| Familias repetidas o excluidas por cruce del corte | | | |
| Señal desconocida o ausente | | | |
| Etiqueta humana desconocida | | | |
| Pares señal-etiqueta concluyentes / observados | | | |
| Casos de doble revisión, concordancia y desacuerdos pendientes | | | |
| Ejecutados, no ejecutados, aún en ventana y perdidos de seguimiento | | | |
| Outcomes conocidos / ejecutados | | | |
| Fixtures sintéticas excluidas | | | |

## Resultados

Indicar versión de la política congelada, fuente de la medición y tamaño de muestra. Repetir las tablas por estrato candidato al uso y consignar las celdas suprimidas por privacidad. Usar una copia distinta para el ensayo consultivo en que se mostró la señal. Documentar cualquier cambio respecto de la línea de base.

| Métrica | Baseline con n | Calibración con n | Holdout con n | Diferencia, faltantes y límites |
| --- | --- | --- | --- | --- |
| Tiempo pre-CAB en minutos, mediana y p95 | | | | |
| Retrabajo medio y porcentaje con al menos una devolución | | | | |
| Completos / medidos y completos / elegibles | | | | |
| Overrides / disposiciones conocidas y disposiciones desconocidas | | | | |
| Cambios fallidos / outcomes conocidos | | | | |
| Reversiones no planificadas / outcomes conocidos | | | | |
| Incidentes atribuidos / outcomes conocidos | | | | |
| Entradas manuales evitadas verificadas, suma y mediana | | | | |
| Satisfacción, mediana, puntuaciones 4–5 / respuestas y respuestas / invitaciones | | | | |

| Señal en el holdout | Requiere intervención | Listo para revisión ordinaria | Etiqueta desconocida |
| --- | --- | --- | --- |
| Señal positiva | | | |
| Señal despejada | | | |
| Señal desconocida | | | |

| Indicador de seguridad | Numerador / denominador | Estimación | Límite superior unilateral al 95 % | Umbral ratificado |
| --- | --- | --- | --- | --- |
| FPR | | | | |
| FNR | | | | |
| FN de impacto crítico (recuento) | | | | |

| Control de interpretación | Hallazgo y efecto en la decisión |
| --- | --- |
| Diferencias de mezcla o de versión entre baseline y piloto | |
| Sesgo por falta de etiquetas, consentimientos, respuestas o seguimiento | |
| Ocultación de la señal al etiquetar y aislamiento del holdout | |
| Estratos sin muestra suficiente o con intervalos demasiado amplios | |
| Alcance de la revisión independiente efectivamente realizada | |

## Decisión y retorno

- [ ] Se comprobó el consentimiento, la depuración de duplicados y la exclusión de fixtures sintéticas.
- [ ] Se cotejaron métricas y denominadores por estrato contra los umbrales fijados antes de abrir el holdout.
- [ ] Se revisaron FN críticos, waivers, incidentes y desacuerdos.
- [ ] Se probó el retorno al circuito manual y se identificó quién puede detener el uso.
- [ ] Se documentó la aprobación humana para el alcance preciso de la siguiente acción.

| Registro final | Resultado o referencia privada |
| --- | --- |
| Decisión (continuar observación, ampliar uso consultivo, proponer evaluación de bloqueo, pausar o revertir) | |
| Alcance autorizado, estratos excluidos y condiciones de validez | |
| Persona responsable, autoridad acreditada, fecha y referencia al acuerdo | |
| Excepciones, autoridad, control afectado, alcance y vencimiento | |
| Incidentes, contacto de soporte y acciones pendientes | |
| Retorno ensayado, paquete/política recuperados, tiempo y evidencia | |
| Riesgos residuales, sesgos y afirmaciones de adopción que admite la muestra | |
| Correcciones, próxima medición y responsable | |
| Retiro y eliminación acordados de filas y correspondencias privadas | |

Un solo mantenedor puede documentar lo observado y mantener el uso manual. La casilla de aprobación independiente exige otra persona con autoridad y evidencia de su revisión.
