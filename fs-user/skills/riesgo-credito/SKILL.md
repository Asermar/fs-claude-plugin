---
name: riesgo-credito
description: "Evalúa en FacturaScripts, mediante fs-mcp, el riesgo de crédito de la cartera de clientes: uso del límite de riesgo, clientes que lo superan o que no lo tienen configurado, deuda vencida y días medios de cobro, para decidir a quién limitar o pedir garantías."
---

# Riesgo de crédito de clientes

Responde a la pregunta "¿a qué clientes les estamos dando demasiado crédito?". Cruza el **límite de riesgo** de cada cliente con lo que ya debe, lo que tiene vencido y lo que tarda en pagar, y propone a quién limitar, a quién revisar el límite y a quién configurárselo. Para reclamar los cobros vencidos usa [`clientes-morosos`](../clientes-morosos/SKILL.md).

Antes de empezar, lee completo el perfil [`../../agents/reporting-analyst.md`](../../agents/reporting-analyst.md): sus reglas de conexión, paginación, fechas y bases de cálculo son obligatorias en esta skill. Si en Codex delegas el análisis en un subagente, sigue las indicaciones de [`reporting-analyst`](../reporting-analyst/SKILL.md).

## Datos que puedes pedir (opcionales)

- **Umbral de alerta** de uso del crédito. Por defecto, 80 %.
- **Periodo** para los días medios de cobro. Por defecto, 12 meses.
- **Clientes concretos** si el usuario solo quiere revisar algunos.

## Definiciones

- **Riesgo máximo** (`riesgomax`): límite de crédito del cliente. Con 0 o vacío (`null`), el cliente no tiene límite.
- **Riesgo alcanzado** (`riesgoalcanzado`): lo que el ERP considera ya comprometido: pedidos y albaranes pendientes y facturas sin cobrar (`tu-primer-cliente-459`). Al superar el riesgo máximo, el ERP impide guardar nuevas ventas al cliente. Un riesgo alto sin deuda vencida no es un impago: suele ser trabajo en curso (pedidos o albaranes sin facturar) o facturas aún no vencidas.
- **Uso del crédito:** riesgo alcanzado / riesgo máximo, en %. **Sobreexpuesto:** uso por encima del 100 %.
- **Deuda vencida:** recibos con `pagado = false` y vencimiento anterior a hoy, con impuestos (`get_clientes_morosos`).
- **Días medios de cobro (DSO):** media de días entre la fecha del recibo y su pago, solo de los recibos ya cobrados (`get_dso`).

## Procedimiento

Lanza las consultas una detrás de otra: cada una recorre todos los clientes o recibos y, juntas, pueden superar el límite de peticiones por minuto de la API (error 429).

1. **Conexión.** Elige la conexión según el perfil.
2. **Uso del crédito.** `get_clientes_riesgo_credito` (solo `connection`): clientes con riesgo máximo configurado, ordenados por uso, con `sobreExpuesto` y `debaja`. Sepáralos en tres grupos: sobreexpuestos, por encima del umbral y el resto. Si devuelve una lista vacía, ningún cliente tiene límite: dilo en el resumen como el primer hallazgo y basa el análisis en los pasos 3 a 6.
3. **Clientes sin límite.** `get_clientes` (paginando con `offset` hasta recibir menos de 50) y quédate con los que tienen `riesgomax` 0 o vacío y `riesgoalcanzado` > 0: tienen deuda o pedidos sin ningún tope. Ordénalos por `riesgoalcanzado`. Separa los clientes genéricos de ventas al contado o "varios" (un único código para tickets y clientes sin ficha): su riesgo agrupa a muchos compradores y no tiene sentido ponerles límite.
4. **Deuda vencida.** `get_clientes_morosos` (solo `connection`): deuda vencida y recibos por cliente. Cruza por `codcliente` con los pasos 2 y 3. Para la antigüedad, toma el recibo más antiguo con importe positivo: los recibos negativos o a 0 son de rectificativas y compensan otros. Si un cliente tiene muchos recibos que se anulan entre sí, propón revisarlos.
5. **Antigüedad de la cartera.** `get_aging_cobros` (solo `connection`): total pendiente por tramos, para situar el riesgo individual en el conjunto. La suma de los tramos vencidos debe coincidir con el total de `get_clientes_morosos`.
6. **Comportamiento de pago.** `get_dso` con `meses`: DSO global y por cliente. Marca los clientes con un DSO de más de 30 días y por encima del doble del global. Si el DSO global es de unos pocos días, la empresa cobra casi todo al contado: no uses el DSO para clasificar y dilo.
7. **Peso comercial** (opcional). `get_clientes_top_facturacion` con el ejercicio en curso y un `limit` alto, para saber cuánto factura cada cliente de riesgo: no es lo mismo limitar a un cliente pequeño que a uno de los principales.
8. **Clasificación.** Asigna a cada cliente de los pasos 2 y 3 un nivel:
   - **Crítico:** sobreexpuesto con deuda vencida, o deuda vencida de más de 90 días sin límite configurado.
   - **Alto:** uso por encima del umbral con deuda vencida o DSO alto, o sin límite con deuda vencida.
   - **Vigilar:** uso por encima del umbral sin deuda vencida, o sin límite y con riesgo alcanzado alto. Si el riesgo de un cliente es mucho mayor que su deuda vencida, comprueba con `get_pedidos_pendientes_servir` y `get_albaranes_pendientes_facturar` si se debe a documentos pendientes, y propón facturarlos.
   - **Sin incidencias:** el resto.

## Informe

Usa el formato de informe del perfil con estas secciones:

1. **Resumen ejecutivo:** clientes con límite configurado y sin él, sobreexpuestos, riesgo alcanzado total, deuda vencida total y DSO global.
2. **Clientes críticos y de riesgo alto:** tabla con cliente, riesgo máximo, riesgo alcanzado, uso, deuda vencida, recibo vencido más antiguo, DSO y facturación del año si se ha calculado.
3. **Clientes sin límite configurado:** tabla con cliente, riesgo alcanzado, deuda vencida y DSO.
4. **Clientes a vigilar:** tabla resumida.
5. **Antigüedad de la cartera:** tramos de `get_aging_cobros`.
6. **Recomendaciones:** por ejemplo, configurar un límite a los clientes sin él que acumulan deuda, bajar el límite o pedir pago anticipado a los críticos, revisar el límite de clientes con buen historial que lo superan por crecimiento o cambiar su forma de pago.
7. **Notas sobre los datos:** fecha de corte, umbral usado, base con impuestos y limitaciones.

## Cómo actuar en el ERP

- El riesgo máximo se configura en la ficha del cliente; el ERP calcula el riesgo alcanzado y bloquea las nuevas ventas al superarlo (`tu-primer-cliente-459`).
- Las formas de pago, que determinan los plazos de cobro, se configuran como se explica en `formas-de-pago-729`.
- Para reclamar la deuda vencida, usa [`clientes-morosos`](../clientes-morosos/SKILL.md); para la visión de caja, [`tesoreria`](../tesoreria/SKILL.md).

## Limitaciones

- `riesgoalcanzado` es el valor guardado en la ficha del cliente. El ERP lo recalcula al guardar sus documentos de venta y sus recibos, pero puede no estar al día si los datos se han importado o modificado fuera del ERP.
- `get_dso` no dice nada de los recibos que siguen pendientes; un cliente que no paga nunca no aparece con DSO alto, sino con deuda vencida.
- fs-mcp no tiene datos externos de solvencia (ficheros de morosidad, seguros de crédito): la evaluación se basa solo en el historial del ERP.
