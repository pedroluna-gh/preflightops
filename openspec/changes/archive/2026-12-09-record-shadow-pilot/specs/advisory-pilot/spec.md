## ADDED Requirements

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
