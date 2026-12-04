# maturity-review Specification

## Purpose

Definir la evidencia necesaria para emitir y reproducir un veredicto de madurez sobre
una revisión determinada del producto y explicitar los límites de cada conclusión.

## Requirements

### Requirement: Evaluación trazable por dimensión
El informe SHALL identificar la revisión de fuentes, los controles repetidos, la
rúbrica, la evidencia de cada una de las 13 dimensiones y los límites de la comparación
histórica. El veredicto SHALL distinguir la falta de evidencia de un resultado medido.

#### Scenario: Control repetido
- **WHEN** el revisor comprueba un resultado en una copia limpia de la revisión indicada
- **THEN** registra el control, la evidencia obtenida y el límite del alcance demostrado

#### Scenario: Fuente histórica incompleta
- **WHEN** falta una puntuación inicial directamente comparable
- **THEN** la revisión identifica la fuente disponible y omite el cálculo de una diferencia numérica

### Requirement: Veredicto con condiciones obligatorias
La revisión MUST evaluar por separado los riesgos P0/P1, la evidencia de operación,
la gobernanza de release, las pruebas de recuperación y compatibilidad y la precisión
medida en una cohorte representativa. El veredicto SHALL especificar alcance, brechas,
afirmaciones permitidas y el trabajo mínimo pendiente.

#### Scenario: Pruebas técnicas correctas y piloto pendiente
- **WHEN** los controles técnicos pasan pero faltan etiquetas humanas y resultados representativos
- **THEN** se reconoce la evidencia técnica y se deniega la pretensión de madurez 5/5

#### Scenario: Brecha descubierta durante la evaluación
- **WHEN** la revisión detecta un defecto o un control sin demostrar
- **THEN** registra severidad y criterio de resolución en el informe y conserva intacto el producto evaluado
