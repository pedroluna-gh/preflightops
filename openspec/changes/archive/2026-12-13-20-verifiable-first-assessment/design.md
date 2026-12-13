## Context

En un flujo con PR, la recomendación se debe sellar antes de la revisión. El operador de un piloto voluntario controla el acceso al registro y conserva por separado la evidencia del consentimiento.

## Goals / Non-Goals

Generar y verificar un contrato de la misma ejecución. Explicar correcciones frente a riesgo inherente. Evitar efectos externos ante fallos de validación o firma. Preservar la decisión humana y el uso offline. No habilitar clientes reales ni decidir aprobaciones.

## Decisions

| Opción | Ventaja | Coste |
| --- | --- | --- |
| Conservadora | Importación manual del contrato | Posible diferencia con el primer análisis |
| Balanceada | Contrato optativo en la primera ejecución, firma verificable y métricas locales | Exige separar al operador de quien revisa |
| Enterprise | Servicio central de decisión y almacenamiento | Custodia y despliegue externos |

Elegimos la opción balanceada. Usar identificadores opacos, una proyección técnica de la evaluación y un contexto explícito que permita reproducir la emisión. Los campos declarativos de exposición no constituyen una deficiencia por sí solos. Mantener los estados indeterminados y la independencia de riesgo y confianza.

## Risks / Trade-offs

El cegamiento necesita aislamiento del revisor respecto de logs y artefactos. El fallo de una entrega remota puede ser ambiguo. Exigir destino inequívoco y verificación previa. El cálculo de minutos se comunica como hipótesis explícita y no demuestra ahorro.

## Migration Plan

El consumidor elige la salida adicional. El registro se habilita mediante consentimiento informado, sin telemetría nueva ni inscripción por usar el producto. Para volver al flujo previo, desactivar estas opciones, retirar la etapa de entrega y conservar sólo los datos permitidos.
