# first-assessment

## Purpose

Vincular recomendación, evidencia y observación voluntaria a la primera evaluación sin otorgar autoridad de aprobación.

## Requirements

### Requirement: Evaluación reproducible de primera presentación

El producto SHALL emitir a petición un contrato v1 que provenga de la misma evaluación que el informe de riesgo.

#### Scenario: Mismo contexto

- **WHEN** se mantienen fijos contenido, política, hora y contexto
- **THEN** el contrato es estable y el piloto puede validar su señal sin reinterpretar el informe anterior

#### Scenario: Fallo de validación o firma

- **WHEN** se mezclan evidencias de dos casos o falla una firma solicitada
- **THEN** se rechaza la entrega antes de escribir externamente

#### Scenario: Observación ciega

- **WHEN** el custodio solicita una evaluación de observación
- **THEN** se evita exponer la señal en las salidas visibles al revisor y no hay publicación automática

### Requirement: Explicación de la señal

El producto SHALL distinguir exposición inherente, deficiencias y cobertura técnica sin cambiar la escala de riesgo.

#### Scenario: Controles completos en servicio crítico

- **WHEN** la evaluación sólo encuentra el entorno de producción y la criticidad
- **THEN** se explica el riesgo sin fabricar un incumplimiento ni aprobar el despliegue

#### Scenario: Evidencia desconocida

- **WHEN** un control es desconocido o falla técnicamente
- **THEN** la recomendación impide avanzar con independencia del riesgo

### Requirement: Medición privada de utilidad

El registro SHALL distinguir resultados no observados y calcular utilidad con denominadores explícitos.

#### Scenario: Diferencia entre no desplegado y seguimiento perdido

- **WHEN** se resumen observaciones autorizadas selladas
- **THEN** se presentan los denominadores de seguimiento y cobertura sin exportar identificadores ni inferir el resultado faltante

#### Scenario: Medición del ruido

- **WHEN** existen alertas concluyentes y un coste unitario explícito
- **THEN** se muestran precisión positiva, falsas alertas por cien cambios y coste estimado sin adjudicar causalidad
