# Resultados de la prueba de carga

- Fecha: 2026-11-29 19:26
- Entorno: Linux 6.18.44-fc-v880, Python 3.13.18, 2 CPU, 7.8 GB RAM
- Carga: 20 usuarios concurrentes, 20 s por escenario, todo en una maquina (localhost)
- Datos: catalogo de prueba de 15 productos, PostgreSQL (un esquema por servicio)
- Tipo: medicion (no proyeccion)

| Escenario | Usuarios | Solicitudes | Throughput (req/s) | p50 ms | p95 ms | p99 ms | Errores | Objetivo p95 ms | Cumple |
|---|---|---|---|---|---|---|---|---|---|
| catalogo | 20 | 4981 | 248.4 | 73.2 | 142.5 | 186.7 | 0.0% | 500 | si |
| mis_pedidos_graphql | 20 | 1364 | 67.7 | 277.6 | 431.4 | 599.5 | 0.0% | 800 | si |
| crear_y_cancelar_pedido | 20 | 848 | 41.8 | 465.6 | 606.0 | 745.4 | 0.0% | 1000 | si |

## CPU y memoria por proceso

| Proceso | CPU usada en la prueba (s) | Memoria RSS al final (MB) |
|---|---|---|
| vault | 0.02 | 19.6 |
| auth | 7.27 | 67.9 |
| inventory | 21.72 | 72.2 |
| clients | 0.07 | 63.4 |
| orders | 12.87 | 73.7 |
| payments | 5.22 | 70.6 |
| pasarela | 0.07 | 48.7 |
| graphql | 13.49 | 79.6 |
| gateway | 26.47 | 62.1 |

