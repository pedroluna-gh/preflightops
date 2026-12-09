## Context

En observación hay tres momentos distintos. En la primera presentación se congela la señal. El revisor etiqueta la evidencia disponible sin verla. Después del despliegue el custodio recoge un resultado medido.

## Decisions

| Diseño | Consecuencia |
| --- | --- |
| Conservador: completar a mano una fila JSON | Un cambio accidental puede reemplazar la recomendación o la etiqueta inicial. |
| Balanceado: registro SQLite local con actualizaciones transaccionales y exportación v1 | Permite retomar por clave opaca, impone el orden de las operaciones y aprovecha el esquema vigente. Es la opción elegida. |
| Servicio alojado con cuentas | Exige administrar identidad, acceso y retención para múltiples participantes. Excede el alcance del piloto personal. |

La custodia conserva la recomendación validada de la primera presentación y la señal usada en calibración. Se registran tres resultados después de siete días completos. Las claves, las fechas y el contenido original se excluyen del extracto v1. El custodio recoge por separado la etiqueta ciega y opera el archivo privado. El control de acceso al equipo y a las copias depende del custodio.

## Migration and rollback

El sitio y la aplicación explican cómo participar. Para escribir desde la aplicación se requiere una sesión personal en loopback y una ruta externa configurada por el operador. La evaluación habitual sigue disponible. Para interrumpir la captura se cierra el registro, se mantiene la revisión manual y se aplican el retiro y la retención acordados. Los ensayos con datos sintéticos prueban el procedimiento y quedan fuera de las estimaciones reales.
