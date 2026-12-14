# assessment-coverage

## Purpose

Distinguir los controles solicitados de la evidencia disponible, vincular monitores al cambio y conservar la identidad de cada hallazgo.

## Requirements

### Requirement: Alcance verificable de los analizadores

La Action SHALL distinguir entradas omitidas, entradas solicitadas y detección insuficiente sin exponer contenidos sensibles.

#### Scenario: Evaluación explícita

- **WHEN** el usuario solicita un archivo disponible y válido
- **THEN** la Action indica qué analizador recibió el archivo y conserva sus salidas anteriores

#### Scenario: Archivo solicitado inexistente

- **WHEN** falta una ruta de análisis explícita aunque se desactive el umbral de riesgo
- **THEN** el paso termina con error de entrada antes de publicar resultados

#### Scenario: Planes ambiguos

- **WHEN** hay más de un plan de Terraform disponible y no se elige uno
- **THEN** se advierte la ambigüedad y ningún candidato figura como plan evaluado

#### Scenario: Resultado inesperado

- **WHEN** el CLI devuelve un estado no admitido o un nivel de riesgo desconocido
- **THEN** la Action termina con error sin inferir un riesgo bajo

### Requirement: Cobertura de monitoreo del cambio

El motor SHALL contar sólo monitores distintos, habilitados y vinculados al cambio para satisfacer mínimos y proveedores exigidos.

#### Scenario: Monitores pertinentes

- **WHEN** dos referencias diferentes resuelven dos monitores habilitados compatibles
- **THEN** los dos pueden satisfacer el mínimo de la política de viajes

#### Scenario: Inventario compartido

- **WHEN** se añade al inventario un monitor de otro servicio sin modificar las referencias
- **THEN** el nuevo monitor no aumenta la cobertura ni reduce el riesgo

#### Scenario: Evidencia indeterminada

- **WHEN** no hay vínculo demostrable para un control exigido
- **THEN** el control no se acredita y el contrato no permite avanzar

### Requirement: Identidad estable de instancias repetidas

El adaptador SHALL preservar cada hallazgo con una identidad única y estable para la misma evidencia y contexto.

#### Scenario: Repetición y reordenamiento

- **WHEN** dos monitores ausentes provocan la misma regla en distinto orden
- **THEN** se conserva la multiplicidad y la serialización canónica es idéntica

#### Scenario: Entrada nativa ambigua

- **WHEN** la entrada nativa del kernel contiene dos controles con el mismo identificador
- **THEN** se rechaza la entrada sin convertirla en éxito

### Requirement: Selección inequívoca del servicio y el ambiente

El evaluador SHALL resolver el servicio y el ambiente antes de puntuar en la
CLI, la interfaz local y la simulación de políticas. El orden del catálogo
no puede alterar los controles ni el impacto. Un catálogo con una única
entrada para el servicio puede omitir su ambiente.

#### Scenario: Despliegue parcial en producción

- **WHEN** checkout aparece en staging y producción, el cambio indica PROD y los planes contienen sólo valores vacíos
- **THEN** se usan los controles y el impacto de producción, sin acreditar alertas ni pasos de validación en blanco

#### Scenario: Identidad insuficiente

- **WHEN** el destino no está definido, contradice el catálogo o coincide con dos entradas
- **THEN** la CLI devuelve 2, la interfaz descarta el puntaje anterior y el usuario debe corregir los datos

#### Scenario: Corrección del plan

- **WHEN** se agregan un procedimiento de recuperación, una alerta y una prueba de compra a un servicio crítico
- **THEN** se conservan los puntos de producción y criticidad sin aprobar el despliegue automáticamente
