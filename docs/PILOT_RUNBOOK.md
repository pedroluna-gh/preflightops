# Piloto de calibración de PreflightOps

**Estado inicial: listo para preparar una cohorte. Adopción y precisión en uso real: no demostradas.** Este procedimiento mide si la recomendación técnica ayuda a preparar cambios del proyecto personal. El modo inicial es de observación (*shadow*). La evaluación se ejecuta localmente y la persona responsable mantiene el control sobre cada cambio.

## Carta del piloto

| Decisión previa a la primera observación | Acuerdo que debe quedar en el registro privado |
| --- | --- |
| Responsable del piloto | Mantenedor que custodia las observaciones, atiende incidencias y puede detener la recogida. |
| Participantes | Autores de los cambios, persona que etiqueta y persona que revisa resultados. Si alguien cubre varios roles, registrar la coincidencia y limitar cualquier conclusión sobre revisión independiente. |
| Alcance | Cambios propios, autorizados y con información suficiente para una revisión retrospectiva o prospectiva. Mantener las integraciones desactivadas durante el piloto. |
| Pregunta | ¿La señal identifica cambios que necesitan intervención técnica antes de decidir, con menos retrabajo y sin pasar por alto casos importantes? |
| Ventanas propuestas | Tomar las ocho semanas anteriores como línea de base. Observar los cambios consecutivos de las ocho semanas siguientes y esperar siete días completos tras cada despliegue. Documentar las fechas reales, inclusiones y exclusiones antes de medir. |
| Congelación | Anotar versión verificable del paquete, digest de política, reglas de elegibilidad, rúbrica de etiquetado, reparto de muestras y umbrales. Conservar en privado la autorización y la fecha. |
| Salida | Resumen por cohorte, decisión firmada por las personas responsables y procedimiento de retorno probado. La [plantilla de revisión](PILOT_REVIEW_TEMPLATE.md) deja los resultados en blanco. |

Invitar a quienes aporten cambios o etiquetas y explicar qué datos se recogen, durante cuánto tiempo, quién puede verlos y cómo retirar el consentimiento. El custodio registra el acuerdo antes de consultar o exportar datos, incluidos los históricos. Quien decline queda fuera. Acordar un canal privado para bajas, incidencias y soporte y dejar una copia de los criterios a los participantes.

## Muestreo y etiquetas

1. Inventariar, **en privado**, cuántos cambios elegibles hay por nivel de criticidad, tecnología y tipo de cambio. Asignar `tier-0` al mayor impacto y `tier-3` al menor con criterios congelados de alcance y recuperación. Usar `unknown` cuando falte un dato. Registrar el motivo y el recuento de exclusiones. Si una combinación carece de muestra, queda fuera de cualquier recomendación de uso.
2. Usar la misma regla de inclusión para la línea de base y la cohorte observada. Mantener intervenciones rutinarias, fallos, cancelaciones y casos con poca evidencia. Si se sobremuestrea un estrato raro, presentar por separado su tasa y su peso real. Comparar sólo estratos presentes en ambos períodos y mostrar el tamaño de cada uno.
3. Dentro de la cohorte observada, reservar por adelantado el primer 60 % de la ventana para calibración y el último 40 % para evaluación reservada (*holdout*). Mantener juntos revisiones, reintentos y cambios de una misma iniciativa. Si una familia cruza el corte, asignarla a calibración y consignar su exclusión del conjunto reservado. Conservar la correspondencia sólo en el registro privado. Cada cambio lógico aporta una observación de su primera presentación para revisión.
4. En modo de observación, guardar la señal y ocultarla al revisor hasta que cierre su etiqueta. El revisor usa sólo la evidencia disponible **antes de decidir**. `needs_review` indica que una deficiencia técnica concreta exigía corrección, aclaración o escalamiento. `ready` indica que la evidencia permitía continuar con la revisión humana ordinaria. Usar `unknown` ante evidencia insuficiente o desacuerdo sin resolver. Conservar la justificación privada.
5. Un segundo revisor vuelve a etiquetar a ciegas una muestra aleatoria del 20 %, todos los casos críticos y los desacuerdos. Registrar cuántos tuvieron doble revisión y cuántos coincidieron antes de conciliar. Si sólo participa el mantenedor, la segunda revisión y la independencia quedan pendientes. El resultado a siete días se clasifica aparte. Un incidente posterior por sí solo no cambia retrospectivamente la etiqueta.
6. Ajustar política y rúbrica sólo con calibración. Congelar la versión elegida antes de abrir la muestra reservada. Si se usa un resultado reservado para ajustar una regla, retirar ese conjunto de la evaluación final y reservar datos nuevos. Identificar por separado cualquier ensayo en que se muestre la recomendación al operador.

## Instrumentación local

### Registro privado por cambio

El primer participante puede usar el piloto con un cambio propio autorizado. Antes de recoger datos, el custodio confirma el consentimiento, el estrato y la partición acordada. La evaluación habitual de un PR sigue siendo independiente de esa decisión. Quien quiera conocer el producto puede ejecutar sus ejemplos sin inscribirse.

**Si usás la GitHub Action.** La versión de desarrollo admite `assessment-output` en una ruta privada nueva y `observe-only: "true"` para registrar la primera presentación sin publicar su recomendación. El custodio obtiene el contrato por la ruta `assessment-contract-path` y lo importa en el registro privado. No se inscribe a nadie automáticamente. Restringí el runner, sus logs y los archivos al custodio. Conservá sólo el primer intento, aunque existan reejecuciones. Si el revisor vio la señal, elegí otro que no la haya visto o marcá `unknown`. El JSON habitual, un informe renderizado y una ejecución verde siguen siendo insuficientes para reconstruir la señal inicial. [Uso de la Action](GITHUB_ACTION.md) · [Contrato y migración](ASSESSMENT_CONTRACT_V1.md)

En la terminal usá `preflightops --services services.yaml --change change.yaml --assessment-output RUTA_PRIVADA_NUEVA --assessment-change-id ALIAS_OPACO --observe-only`. Un código 0 confirma la escritura sin comunicar el riesgo. Para repetir la evaluación con contexto congelado, indicá una fecha RFC 3339 en `--governance-at` y una ruta distinta. No uses tickets, nombres ni identificadores personales como alias.

**Desde la aplicación personal.** Usá una copia de `main` que incluya el registro. Creá una carpeta llamada `preflightops-private` en tu carpeta de usuario, fuera del proyecto. En Windows, comprobá en sus propiedades de seguridad quién tiene acceso. En macOS o Linux, creala con `mkdir -m 700 ~/preflightops-private` y usá la ruta física de la carpeta. Desde la raíz del proyecto, instalá las dependencias del piloto con `python -m pip install -e ".[app,test]"`. En PowerShell, indicá el archivo que se creará al admitir el primer caso:

```powershell
$env:PREFLIGHTOPS_PILOT_DB = Join-Path $env:USERPROFILE 'preflightops-private/pilot.sqlite3'
python -m streamlit run app.py --server.address=127.0.0.1 --server.enableCORS=true --server.enableXsrfProtection=true
```

En macOS o Linux, configurá la ruta con `export PREFLIGHTOPS_PILOT_DB="$HOME/preflightops-private/pilot.sqlite3"` y usá el mismo comando de Streamlit. En la aplicación seleccioná **Voluntary pilot**. Podés calcular la primera evaluación con tus propios datos y la señal oculta, importar el contrato de la primera presentación o dejar la señal desconocida. El custodio opera esta sesión en su propio equipo. Conservá la clave opaca del caso en el índice privado y recogé la etiqueta fuera de la vista de los resultados. Si vos también revisás, hacelo antes de ver la recomendación. La base de datos y los extractos contienen datos privados incluso si los casos se identifican con claves aleatorias.

**Desde la terminal.** El siguiente recorrido es una alternativa para el custodio. Usá la misma base y el contrato privado de la primera presentación. El ejemplo crea una clave de antemano para poder reintentar el ingreso con la misma clave. Elegí los valores reales del estrato y la partición antes de abrir el caso.

```powershell
$db = $env:PREFLIGHTOPS_PILOT_DB
$contract = Join-Path (Split-Path $db) 'assessment-v1.json'
$case = python -c "import uuid; print(uuid.uuid4().hex)"
python -m scripts.pilot_observation --db $db open --case $case --consent-basis obtained_before_collection --source shadow --tier tier-2 --technology application --change-type deployment --partition calibration --assessment $contract
```

`$contract` es la ruta privada al Assessment Contract v1. Omití `--assessment` si falta el contrato. Para ensayar usá una base descartable, `--consent-basis synthetic_fixture` y datos sintéticos. El custodio conserva el vínculo entre la clave y el cambio real fuera del extracto. Un reintento del mismo cambio conserva la misma clave.

1. **Juicio humano.** Antes de revelar la señal, el revisor responde si la evidencia previa al cambio bastaba para continuar. El custodio fija una vez `label $case --human-label ready`, `needs_review` o `unknown` conforme a la rúbrica. Todos los subcomandos llevan el prefijo `python -m scripts.pilot_observation --db $db`.
2. **Ejecución.** En el momento del despliegue usá `deploy $case`. Si se canceló definitivamente, usá `not-deployed $case`. El seguimiento se cuenta desde el despliegue registrado. Un caso pendiente conserva `outcome=null`.
3. **Resultado posterior.** Después de siete días completos, verificá las tres respuestas con evidencia privada. Usá `outcome $case --change-failed yes|no --unplanned-rollback yes|no --change-incident yes|no`, eligiendo un valor por campo. Una reversión no planificada o un incidente atribuible exige marcar fallo. Si se perdió el seguimiento de un cambio desplegado, usá `lost $case`.
4. **Reevaluación o retiro.** Usá `export --output RUTA_NUEVA` para crear un extracto privado de casos reales en JSONL y validalo con el esquema que figura debajo. Primero cerrá las etiquetas que queden pendientes del conjunto que vas a exportar. Para exportar sólo ensayos, agregá `--synthetic-only`. La fila contiene la señal agrupada, la etiqueta y el resultado. La acción técnica exacta queda en la custodia privada. Ante retiro, usá `withdraw $case` y aplicá el acuerdo de borrado también a las copias y extractos previos.

Una fila representa un cambio lógico. Usar el [esquema de observación v1](../schemas/pilot-observation-v1.schema.json), con `schema_version=pilot-observation-v1` y todos los campos presentes. Mantener las filas privadas. La marca `synthetic_fixture` identifica pruebas de formato y se excluye de todas las cifras de adopción. Las observaciones reales requieren `consent_basis=obtained_before_collection`.

| Momento | Qué registrar y cómo |
| --- | --- |
| Ingreso | Registrar `source=baseline` o `shadow`, `tier`, `technology`, `change_type`. Sólo `shadow` tiene `partition=calibration` o `holdout`. La línea de base usa `partition=null`. |
| Primera presentación | Medir `pre_cab_minutes` en minutos transcurridos desde que el autor inicia la preparación hasta la primera presentación formal. Incluir las esperas. Contar en `rework_count` las solicitudes de corrección durante esa preparación y antes de la revisión formal. Si el historial de devoluciones está incompleto, dejar el retrabajo en `null`. |
| Evidencia disponible | Congelar una lista de campos obligatorios aplicables por estrato. `evidence_completeness_pct` es 100 × campos completos y verificables / campos aplicables. Guardar el entero redondeado hacia abajo para que 100 exija completitud total. Registrar `null` si el denominador es desconocido o cero. |
| Predicción técnica | Extraer `recommendation.action` del [Assessment Contract v1](ASSESSMENT_CONTRACT_V1.md) emitido en la primera evaluación de `shadow`. Controles requeridos `ERROR` o `UNKNOWN`, veredicto indeterminado, fallo de ejecución, contrato ausente o inválido y acciones desconocidas o futuras producen `signal=unknown`. Para evaluaciones concluyentes, `BLOCK`, `DO_NOT_PROCEED` o `REVIEW` producen `flagged`. `PROCEED` y `PROCEED_WITH_CAUTION` producen `clear`. Esta agrupación es la hipótesis que se calibra. Conservar riesgo, confianza y decisión humana separados en sus fuentes privadas. En la línea de base `signal=null`. |
| Revisión humana | Registrar `human_label` con la rúbrica anterior. Usar `override=null` en línea de base y en observación ciega. En una cohorte consultiva, registrar `true` si la persona vio la señal concluyente y optó expresamente por otro curso, `false` si documentó que la siguió, y `null` si se desconoce. Una discrepancia entre señal y etiqueta ciega se contabiliza en la matriz de precisión. |
| Esfuerzo y satisfacción | En `manual_fields_avoided` contar una sola vez cada entrada manual efectivamente evitada y verificable. En línea de base es `null`. En observación ciega, usar `null` cuando falte medición y 0 sólo si se comprobó que el autor completó todos los campos a mano. Los ahorros potenciales quedan fuera del dato medido. Preguntar una vez al revisor por cambio «¿Qué tan útil fue la preparación para revisar este cambio?» y registrar `reviewer_rating` entre 1 y 5, o `null` si declina. Mantener el mismo enunciado y comunicar cuándo vio la señal. |
| Seguimiento | Tras siete días completos desde la ejecución, registrar en `outcome` los booleanos `change_failed`, `unplanned_rollback` y `change_incident`. Clasificar fallo cuando el cambio causó una degradación que requirió remediación no planificada. Un rollback no planificado o un incidente atribuible al cambio también cuentan como fallo. La reversión planificada queda fuera. Exigir trazabilidad privada de atribución. Si el cambio no se ejecutó, faltan días o se perdió el seguimiento, registrar `outcome=null`. |

Medir cada variable con las mismas unidades en ambas cohortes. Un cero requiere observación efectiva. Un dato ausente se codifica con `null` o la categoría `unknown` del campo. Guardar por separado los conteos agregados de no ejecutados, seguimiento pendiente y pérdida de seguimiento. La fila carece de identificadores y de fechas, por lo que esos motivos y los intervalos reales se conservan en la hoja privada del custodio.

**Protección y control de calidad.** Utilizar un directorio privado con acceso limitado al custodio y revisores autorizados. Mantener el índice local para deduplicación y retiro separado del extracto. Excluir nombres, identificadores de tickets o repositorios, hashes de identidades, URLs internas, timestamps exactos, texto libre, manifiestos y credenciales. Validar cada fila con un validador JSON Schema Draft 2020-12. Para comprobar el contrato con fixtures locales se puede ejecutar `python -m pytest -q tests/test_pilot_observation.py` desde la raíz del proyecto. Comparar filas válidas más exclusiones con el inventario elegible y conservar el recuento de inválidas. Nunca completar una fila faltante con datos sintéticos.

El custodio propone borrar filas e índice privado 30 días después del cierre de la revisión, sujeto al plazo consentido. Acordar el plazo antes de iniciar. Un retiro interrumpe la recolección de ese participante y elimina sus filas vinculables del análisis posterior. Publicar únicamente agregados autorizados y suprimir celdas con menos de cinco casos y subtotales que permitan reconstruirlas. Aplicar la política de retención propia del [runbook operativo](OPERATIONS_RUNBOOK.md) a su telemetría.

**Validar las filas.** Desde la raíz del proyecto, con Python y `jsonschema` instalados, sustituir la ruta final por el extracto privado. El ejemplo de PowerShell lee un objeto JSON por línea y usa el esquema local. Devuelve 0 si todas las filas son válidas, 1 si hay filas rechazadas y 2 si falta un archivo o no hay filas para evaluar. La salida contiene recuentos y números de fila.

```powershell
@'
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator

total = invalid = 0
try:
    schema = json.loads(Path("schemas/pilot-observation-v1.schema.json").read_bytes())
    validator = Draft202012Validator(schema)
    with open(sys.argv[1], "rb") as rows:
        for total, line in enumerate(rows, start=1):
            try:
                valid = validator.is_valid(json.loads(line))
            except (ValueError, UnicodeError, RecursionError):
                valid = False
            if not valid:
                invalid += 1
                print(f"fila_invalida={total}")
except OSError:
    sys.exit(2)
print(f"filas={total} invalidas={invalid}")
sys.exit(2 if not total else int(invalid > 0))
'@ | python - './privado/observaciones.jsonl'
```

## Medición local por cohorte

Al abrir el caso, el formulario **Optional measurements at first presentation** permite anotar minutos de preparación, solicitudes de corrección, porcentaje de evidencia completa y entradas manuales evitadas. La revisión ciega incluye una valoración opcional de 1 a 5. Dejá en blanco lo que no mediste. La terminal admite los mismos valores mediante `open --pre-cab-minutes`, `--rework-count`, `--evidence-completeness-pct`, `--manual-fields-avoided` y `label --reviewer-rating`. La interfaz de revisión conserva oculta la señal.

Tras cerrar las etiquetas, el custodio puede consultar una sola cohorte por vez desde una consola privada. Los ejemplos usan la variable `$db` definida arriba. El segundo supone diez minutos de atención por falsa alerta. Acordá ese supuesto y el presupuesto de atención antes de medir.

```powershell
python -m scripts.pilot_observation --db $db metrics --cohort baseline
python -m scripts.pilot_observation --db $db metrics --cohort calibration --minutes-per-false-alert 10
```

Usá `--cohort holdout` sólo tras congelar la política y la rúbrica. Por defecto se incluyen exclusivamente los registros con consentimiento previo de la cohorte elegida. Agregá `--synthetic-only` para ensayar con datos ficticios separados. Si queda una etiqueta sin sellar en la selección, la consulta falla sin mostrar resultados. El retiro elimina la observación de consultas posteriores.

El comando muestra JSON agregado en la consola. Lee fases y resultados directamente del registro SQLite y conserva intacto el formato de exportación JSONL v1. No muestra claves, fechas, acciones individuales ni datos del cambio. Las siguientes reglas permiten interpretar el resumen.

| Sección | Interpretación |
| --- | --- |
| `accuracy` | En observación, matriz completa de señal y etiqueta, dos clases de abstenciones y cobertura de pares concluyentes. PPV = TP / (TP + FP). Falsas alertas por 100 cambios concluyentes = 100 × FP / (TP + FP + TN + FN). Mostrar ambas cifras junto a la cobertura para detectar exclusiones. FPR y FNR incluyen el límite superior unilateral de Wilson al 95 %. |
| `estimated_false_alert_minutes` | FP × minutos supuestos por falsa alerta. Queda en `null` sin supuesto explícito o sin pares concluyentes. Es una estimación de esfuerzo de revisión adicional. El ahorro real requiere una evaluación separada con señal visible y tiempos medidos. |
| `followup` | Separa despliegue sin confirmar, no desplegados, desplegados con seguimiento pendiente, perdidos y completos. Cobertura = completos / (pendientes + perdidos + completos). Fallos, reversiones e incidentes usan como denominador sólo los completos. |
| `measurements` | Muestra cuántos registros tienen cada medición. El p95 usa rango entero superior. La completitud se calcula sobre valores medidos y sobre admitidos. Conciliá aparte los elegibles fuera del registro y las invitaciones efectivas para medir representatividad y tasa de respuesta. |

Una tasa con denominador cero tiene porcentaje `null`. `suppressed: true` indica protección de privacidad. Se oculta la cohorte si tiene menos de cinco casos y se omiten secciones enteras cuando una celda no vacía, su complemento o una combinación de resultados tiene entre uno y cuatro casos. No difundas cortes sucesivos que permitan reconstruir observaciones por diferencia. Reservá todo resumen al custodio hasta la revisión y autorización de divulgación. El comando no toma decisiones de aprobación.

## Especificación del panel

Preparar el panel localmente. Mostrar versión de política, ventana de admisión y de seguimiento, unidad de análisis, número elegible, número observado, exclusiones, faltantes y fecha de corte. Separar línea de base, calibración y muestra reservada. Mostrar por `tier`, `technology` y `change_type` cuando el tamaño de la celda lo permita. A cada tasa acompañan numerador, denominador y porcentaje. Un denominador cero se presenta como **sin estimación**.

| Panel | Cálculo sobre las filas elegibles de la cohorte |
| --- | --- |
| Tiempo y retrabajo | Mediana y p95 de `pre_cab_minutes` con dato. Media de `rework_count` y proporción de cambios con al menos una devolución, sobre los cambios presentados con dato conocido. La reducción relativa es (media baseline − media piloto) / media baseline. Para comparar estratos usar pesos fijos de la línea de base o informar sólo diferencias por estrato. Mostrar faltantes de ambas cohortes. |
| Completitud | Cambios con `evidence_completeness_pct=100` / cambios con porcentaje conocido. Mostrar también el número de cambios completamente documentados dividido por todos los elegibles, para hacer visible el efecto de las ausencias. |
| Matriz de señal | En `shadow`, sólo señales y etiquetas concluyentes. TP = `flagged/needs_review`, FP = `flagged/ready`, TN = `clear/ready`, FN = `clear/needs_review`. FPR = FP / (FP + TN). FNR = FN / (FN + TP). Mostrar las cuatro celdas y límites de confianza en la muestra reservada. |
| Cobertura y abstenciones | Mostrar `signal=unknown` / total shadow, `human_label=unknown` / total shadow y pares concluyentes / total shadow. Incluir filas desconocidas en la tabla completa señal × etiqueta. Para interpretar un estrato se necesita conocer su propia cobertura y su tamaño. |
| Intervención humana | Overrides verdaderos / señales concluyentes con disposición documentada. Mostrar también disposiciones ausentes / señales concluyentes, motivos categorizados en privado y si la señal estuvo visible al decidir. |
| Resultados de cambio | Tres tasas independientes sobre cambios ejecutados con seguimiento completo: `change_failed`, `unplanned_rollback`, `change_incident`. Un cambio puede contar en más de un indicador. Mostrar observaciones con outcome conocido / ejecutados, pendientes de siete días, perdidos y no ejecutados. |
| Entrada manual y satisfacción | Suma y mediana de `manual_fields_avoided` sobre valores verificados en shadow y porcentaje de filas con medición. Mostrar mediana y porcentaje con nota 4–5 de `reviewer_rating` sobre respuestas, junto a respuestas / invitaciones. |

El panel separa **preparación técnica**, **decisión humana** y **resultado posterior**. Describir sesgos de autoselección, cambios de mezcla, observadores compartidos y resultados censurados. Una mejora antes/después no establece causalidad.

## Decisión, soporte y retorno

Estos son umbrales **propuestos para ratificación previa**. Registrar los valores aceptados antes de abrir el conjunto reservado. Si un estrato no cumple tamaño o cobertura, continuar recogiendo evidencia sólo si el consentimiento sigue vigente, o declararlo fuera de alcance.

| Decisión | Condiciones y acción |
| --- | --- |
| Iniciar observación | Consentimiento para el 100 % de los cambios admitidos, paquete y política fijados, fuente de referencia disponible, canal de soporte y ensayo local de retorno completado. Mantener toda decisión en manos del responsable. |
| Presentar uso consultivo limitado | Muestra reservada de al menos 100 cambios reales, al menos 60 con `needs_review` y señal concluyente y 30 con `ready` y señal concluyente. Pares concluyentes ≥90 %, resultados conocidos en ≥80 % de ejecutados, FNR observada ≤5 %, FPR observada ≤15 % y cero FN críticos. Examinar por separado los estratos incluidos. Una autorización humana documentada habilita solamente el alcance que mencione. |
| Evaluar candidatura a bloqueo | Además de lo anterior, límite superior unilateral del 95 % de la FNR ≤5 % y de la FPR ≤15 %. Cero FN con impacto crítico. Completitud en ≥95 % de elegibles, ≥30 % de reducción de retrabajo medio contra baseline comparable con media positiva, mediana de satisfacción ≥4/5 y respuesta ≥70 %. Documentar el resultado del ensayo consultivo, un responsable distinto del autor para autorizar excepciones y un ensayo de reversión. El piloto entrega una recomendación al responsable. Una futura activación requiere aprobación separada, explícita y por estrato. |
| Pausar y revisar | Cualquier FN crítico, filtración de una etiqueta reservada a la calibración, pérdida de consentimiento, tasas fuera de umbral o cobertura insuficiente impiden avanzar. Seguir el flujo manual para las decisiones afectadas. Registrar causa, alcance y nuevo criterio de reanudación. Confirmar cualquier señal de daño con el revisor antes de ampliar. |
| Interrumpir y volver al flujo anterior | Ante exposición de datos, escritura inesperada, aprobación automática o `ERROR/UNKNOWN` tratado como pase, detener inmediatamente la recogida y cualquier uso consultivo. Revocar acceso al directorio privado cuando corresponda. El responsable conserva los datos mínimos autorizados para investigar y comunica el incidente por el canal acordado. |

Para los límites de FPR y FNR usar el extremo superior de Wilson unilateral al 95 %. Para `x` errores de `n` observaciones y `p=x/n`, calcular `(p + z²/(2n) + z·sqrt(p·(1-p)/n + z²/(4n²))) / (1 + z²/n)` con `z=1,645`. Documentar los recuentos antes de redondear. Un FN crítico es un FN que afecte a un cambio clasificado de impacto crítico al ingreso o cuyo fallo posterior haya tenido la severidad crítica predefinida en la carta. Calcular cobertura e intervalos también dentro de cada combinación de estratos propuesta para bloqueo. Si el intervalo de ese estrato supera el límite, incluso con cero errores observados, mantenerlo fuera. Con un único mantenedor no se alcanza la condición de revisión independiente para proponer bloqueo.

**Excepciones y soporte.** Un participante puede solicitar revisión manual en cualquier momento. El responsable anota en privado motivo, alcance, vencimiento y persona que autorizó la excepción. La excepción conserva la señal original y el desacuerdo en el análisis. Si sólo está disponible el autor, mantener el caso en revisión manual. Atender un incidente de privacidad o de falsa aprobación antes de aceptar el siguiente cambio. Para dudas de clasificación, acordar una revisión en el próximo día hábil y marcar lo pendiente como desconocido.

**Ensayo de retorno.** Antes de abrir la cohorte, comprobar sobre un caso sintético que el responsable puede retirar la señal del circuito de revisión, recuperar la política y el paquete previamente verificados y tramitar un cambio manualmente. Comprobar que la decisión, el historial y el estado del cambio se conservan. Registrar tiempo de recuperación, responsable y evidencia privada en la plantilla. Para reanudar tras una pausa, verificar la corrección, repetir el ensayo y renovar la autorización en el alcance afectado.
