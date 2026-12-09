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

### Requirement: Captura privada de una observación
El registro SHALL exigir una base de consentimiento explícita, preservar la primera señal técnica y registrar por separado la etiqueta humana ciega. El extracto SHALL contener sólo los campos del esquema de observación v1.

#### Scenario: Primer participante
- **WHEN** el custodio abre un caso de observación consentido en una instalación personal
- **THEN** recibe una clave opaca y el recorrido de etiquetado no expone la recomendación

#### Scenario: Evidencia insuficiente
- **WHEN** la primera evaluación falta, es inválida o es indeterminada
- **THEN** la señal técnica es desconocida incluso si el revisor considera suficiente la evidencia

#### Scenario: Seguimiento incompleto
- **WHEN** faltan horas para completar siete días desde el despliegue registrado
- **THEN** se rechaza un resultado medido y el resultado exportado sigue siendo nulo

#### Scenario: Retiro del consentimiento
- **WHEN** el custodio retira un caso
- **THEN** los extractos posteriores lo excluyen y conservan los otros casos

#### Scenario: Sesión habitual
- **WHEN** alguien abre la aplicación sin la configuración privada de loopback
- **THEN** encuentra instrucciones para participar y la aplicación no crea casos ni guarda datos de participantes
