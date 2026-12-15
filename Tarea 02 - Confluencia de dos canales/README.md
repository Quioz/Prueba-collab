# Indeterminación del reparto en una bifurcación de canales a 90°

Repositorio de datos del **Trabajo 2** del curso *Flujo en superficie libre*
(MIH-626), Unidad de Posgrado, FIMGC — Universidad Nacional de San Cristóbal
de Huamanga.

**Autores:** Brigmar Prado Taquire, Giomar Rubenney Quispe Ozaita,
Luis Jhonatan Zamora Guillen
**Docente:** MSc. Ing. Iván Arturo Ayala Bizarro

Simulación tridimensional con OpenFOAM de una bifurcación de canales a 90°,
elemento puntual tomado de la estructura estudiada en el Trabajo 1. El trabajo
documenta que, con salida de vertido libre y fondo horizontal, el problema no
tiene control hidráulico definido y admite una familia de estados permanentes
parametrizada por el nivel de agua: tres resoluciones de malla convergen a
estados distintos y estables, de modo que el estudio de independencia resulta
no concluyente por razones de planteamiento y no de discretización. Al dotar a
las salidas de un umbral y de una condición de presión total, la dispersión
del reparto cae en un factor 18.8 y el error de continuidad baja del 5.25 % al
0.01 %.

## Software

| | |
|---|---|
| Solver | OpenFOAM 13 (OpenFOAM Foundation, openfoam.org) |
| Build | `13-18870c24d21c` |
| Aplicación | `foamRun` con el módulo `incompressibleVoF` |
| Turbulencia | RANS $k$–$\varepsilon$ estándar con funciones de pared |
| Postproceso | ParaView 6.1.0, Python 3 |

El caso se ejecutó en serie (`nProcs: 1`). No requiere descomposición.

## Estructura

```
caso/          Caso de OpenFOAM completo y ejecutable (0.orig/, constant/, system/).
               Sin directorios de tiempo ni malla generada: ambos se reconstruyen
               con los comandos de abajo.
geometria/     Geometría de partida: canal.stl y sus aristas características.
resultados/    Datos extraídos en texto: series temporales de los caudales y
               áreas mojadas por parche, perfiles de presión, informes de
               checkMesh y características de los equipos.
figuras/       Figuras del informe en su resolución original.
guiones/       Guiones de preparación de casos y de postproceso.
informe/       El informe en PDF, en sus dos versiones, y el enunciado del trabajo.
```

### Origen de la geometría

`geometria/canal.stl` se generó a partir de las dimensiones del dominio
reducido descritas en la Metodología del informe (Tabla 1): canal de llegada
de 4 m de ancho entre x = −10 y x = 0 m; ramal recto de 3 m de ancho entre
x = 2 y x = 9 m; ramal lateral de 2 m de ancho entre y = 2 e y = 10 m, con
la abertura entre x = 0 y x = 2 m. Altura del dominio 2.40 m sobre el fondo
horizontal en z = 0. El ángulo de bifurcación es de 90°. El archivo
`canal.eMesh` lo produce `surfaceFeatures` a partir del STL y se incluye por
comodidad; se regenera con el primer comando de la secuencia.

## Cómo reproducir el caso

Desde `caso/`, con el entorno de OpenFOAM 13 cargado:

```bash
surfaceFeatures                 # aristas características del STL
blockMesh                       # malla cartesiana de fondo
snappyHexMesh -overwrite        # recorte y ajuste a la geometría
checkMesh                       # control V1 (ver informe)
cp -r 0.orig 0                  # condiciones iniciales limpias
setFields                       # lámina de agua inicial
foamRun                         # integración temporal
```

`0.orig/` contiene las condiciones iniciales sin resolver. **No se incluye un
directorio `0/`**: sería un campo ligado a una malla distinta de la que
reconstruya quien ejecute el caso, y provocaría un error. El paso
`cp -r 0.orig 0` es parte de la secuencia, no un apaño.

El caso incluido es `U_umbral_14cm`: malla de 0.14 m, con umbral de salida a
cota 0.50 m y condiciones de contorno corregidas en las salidas. Es la corrida
sobre la que descansan los resultados del informe. Los demás casos difieren de
este únicamente en los valores recogidos en el Anexo del informe.

## Coste de cálculo

Tiempo de la corrida incluida: **2 h 33 min** en el equipo E1. El conjunto de
las diez corridas del trabajo suma **77.6 h**, de las cuales 66.0 h (85 %)
corresponden a la malla fina de 0.10 m con salida libre, que nunca alcanzó
régimen permanente.

| Equipo | Procesador | Núcleos | Memoria | Corridas |
|---|---|---|---|---|
| E1 | Intel Core i7-7500U @ 2.70 GHz | 2 (4 hilos) | 4.8 GiB | 9 |
| E2 | Intel Core i7-13650HX | 10 (20 hilos) | 5.6 GiB | 1 |
| E3 | Intel Core i5-5200U @ 2.20 GHz | 2 (4 hilos) | 3.8 GiB | 2 |

Todas en Ubuntu sobre WSL2.

## Datos de `resultados/`

`postProcessing/` contiene las salidas de los objetos de función
`surfaceFieldValue`, en texto plano con cabecera:

| Carpeta | Contenido |
|---|---|
| `Q_inlet`, `Q_outlet1`, `Q_outlet2` | Caudal por parche. La última columna es `alphaPhi.water`, el flujo de agua. |
| `A_inlet`, `A_outlet1`, `A_outlet2` | `areaIntegrate(alpha.water)`, es decir el área mojada del parche. |

El reparto es $\varphi = Q_{\text{outlet2}}/Q_{\text{inlet}}$. En las salidas
con umbral, el cociente entre el área mojada y el ancho del parche da
directamente la carga sobre la corona, porque el parche empieza en la cota de
la corona y no en el fondo.

Cada reanudación de una corrida crea una subcarpeta nueva con el instante de
arranque, de modo que una misma magnitud puede estar repartida en varias.

`perfil_P*.csv` son los perfiles verticales de presión en los cinco puntos de
control, extraídos con ParaView. `log.checkMesh_*.txt` son los informes de
calidad de malla íntegros. `recursos_*.txt` son las características de los
equipos y los tiempos de ejecución, recopilados con `guiones/recursos.sh`.

## Informe

El informe está en `informe/`. Se entrega
`T02_Prado_Quispe_Zamora_anexo_completo.pdf`, que incluye el volcado literal
de los diccionarios en el anexo. La fuente LaTeX no se versiona aquí: vive en
`Tarea 02/Informe Latex T2/`.
