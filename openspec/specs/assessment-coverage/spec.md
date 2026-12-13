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
