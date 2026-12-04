# advisory-pilot Specification

## Purpose

Definir cómo evaluar en observación la utilidad y la precisión de una recomendación
pre-CAB, con datos consentidos, resultados verificables y decisiones reversibles.

## Requirements

### Requirement: Piloto consentido en observación
El protocolo SHALL definir la población, la línea base, el etiquetado humano, los
resultados y los responsables antes de comenzar. La decisión efectiva SHALL permanecer
en el proceso humano ya autorizado.

#### Scenario: Observación autorizada
- **WHEN** un operador inicia una cohorte con consentimiento y criterios fijados
- **THEN** la recomendación se registra junto con el estrato y el seguimiento previsto sin cambiar la decisión externa

#### Scenario: Ausencia de participantes
- **WHEN** todavía faltan consentimiento o casos reales con etiquetas humanas
- **THEN** el informe conserva la precisión, adopción y aptitud para bloqueo como no demostradas

### Requirement: Datos de evaluación minimizados
Los registros SHALL ajustarse a un schema versionado y cerrado. El análisis SHALL
distinguir datos faltantes y resultados pendientes de valores legítimos iguales a cero.

#### Scenario: Registro con información sensible
- **WHEN** un registro incorpora un campo adicional con el texto de un ticket o una credencial
- **THEN** la validación local rechaza el registro

#### Scenario: Seguimiento incompleto
- **WHEN** falta la referencia humana o un caso todavía carece de resultado
- **THEN** el tablero declara la cobertura y excluye ese registro del denominador que depende del dato ausente

### Requirement: Decisión de promoción reversible
La evaluación SHALL distinguir calibración y evaluación, documentar denominadores de
falsos positivos y negativos y prever umbrales, pausa, soporte y rollback.

#### Scenario: Umbral incumplido
- **WHEN** la muestra es insuficiente o se incumple un umbral previo
- **THEN** el protocolo conserva la operación en observación o la pausa y registra el motivo

#### Scenario: Recomendación para una revisión humana
- **WHEN** los resultados de la cohorte reservada satisfacen todos los umbrales
- **THEN** un responsable puede solicitar una aprobación humana posterior para el alcance evaluado
