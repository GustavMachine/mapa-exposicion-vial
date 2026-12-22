# Mapa de exposición vial con imágenes satelitales

¿Qué tramos de una carretera conviene inspeccionar primero? Este piloto ordena 25 km de la PE-30C, junto a La Pampa (Madre de Dios, Perú), con datos satelitales gratuitos y Python.

![Mapa de los tramos y su índice](piloto/mapa_riesgo.png)

> **Piloto, sin validar en campo.** El índice compara unos tramos con otros. No mide el estado del pavimento ni reemplaza una inspección o un levantamiento topográfico.

## Resultado

La vía se divide en 250 tramos de 100 m. El 20 % con mayor índice (50 tramos) sale en rojo.

Los pesos del índice son una elección mía, así que probé cuánto cambia el resultado al moverlos:

| Prueba | Tramos rojos que se mantienen |
|---|---|
| Mirar 200 m alrededor de la vía, en lugar de 300 m | 46 de 50 |
| Mirar 500 m alrededor de la vía | 48 de 50 |
| Usar 2 000 combinaciones de pesos al azar | 31 de 50 siguen en rojo en al menos el 70 % |

La distancia elegida casi no influye. Los pesos sí: 19 de los 50 tramos rojos dependen bastante de ellos.

## Cómo se calcula

| Factor | Peso | Fuente |
|---|---|---|
| Hondonada: cuánto baja la vía respecto a su entorno | 25 % | Relieve Copernicus GLO-30 |
| Agua en superficie cerca de la vía | 25 % | Sentinel-2, 2026 |
| Cercanía a un cauce | 20 % | OpenStreetMap |
| Vegetación perdida entre 2017 y 2026 | 20 % | Sentinel-2, dos fechas |
| Pendiente | 10 % | Relieve Copernicus GLO-30 |

## Pruébalo

No necesitas cuenta: los datos ya están incluidos. Con Python 3.12:

```
pip install -r requirements.txt
python scripts/piloto_riesgo.py
```

Vuelve a generar el mapa, la tabla y el archivo para QGIS en la carpeta `piloto`.

Para volver a descargar las imágenes, crea una clave gratuita en [Copernicus Data Space](https://dataspace.copernicus.eu), copia `.env.example` como `.env`, complétalo y ejecuta `python scripts/piloto_descarga.py`.

## Archivos

- [`piloto/riesgo_PE30C.csv`](piloto/riesgo_PE30C.csv): índice, factores y coordenadas de cada tramo.
- [`piloto/riesgo_PE30C.geojson`](piloto/riesgo_PE30C.geojson): lo mismo para abrir en QGIS, con su estilo `.qml`.
- [`piloto/hoja_campo.csv`](piloto/hoja_campo.csv): 30 tramos al azar para comprobar en el lugar. No dice su color, para no influir en quien evalúa.

## Qué falta

1. Visitar los 30 tramos y comparar lo observado con el índice.
2. Ajustar los pesos con esos datos.
3. Mejorar el relieve: con 30 m de detalle no se distinguen cunetas ni alcantarillas.

## Créditos

Proyecto de Gustavo Espinoza Herrera, desarrollado con ayuda de IA.

- Contiene datos modificados de Copernicus Sentinel (2017 y 2026).
- Relieve Copernicus GLO-30: © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, suministrado en el marco de COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados.
- Vías y cauces: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), con licencia ODbL.
