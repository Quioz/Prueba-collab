#!/bin/bash
# Monta y lanza una corrida con umbral de salida a partir de un caso cualquiera.
#
# Arma primero un caso limpio con lo unico que hace falta (campos iniciales,
# system y constant sin polyMesh), le pone el umbral, le abre las salidas a la
# atmosfera, lo malla de cero y lo lanza. Nunca copia carpetas de tiempo ni la
# malla vieja: arrastrarlas hace que setFields se encuentre el numero de celdas
# de otra malla y la corrida muera antes de empezar.
#
# Uso:   bash umbral_malla.sh CASO_ORIGEN ETIQUETA [FIN] [COTA]
#   CASO_ORIGEN  carpeta de un caso ya generado, corrido o no
#   ETIQUETA     nombre corto, por ejemplo 14cm
#   FIN          endTime en segundos (200 por defecto)
#   COTA         altura de la corona en m (0.50 por defecto)
#
# Ejemplos:
#   bash umbral_malla.sh ~/simulaciones/T2_v4/G2_media_14cm 14cm 200
#   bash umbral_malla.sh ~/simulaciones/T2_v4/G1_gruesa_20cm 20cm_c80 200 0.80
set -e

ORIGEN=${1:?Uso: bash umbral_malla.sh CASO_ORIGEN ETIQUETA [FIN]}
LIMPIO=$HOME/simulaciones/T2_v5/base_limpia_${2:?falta la etiqueta, por ejemplo 14cm}
CASO=$HOME/simulaciones/T2_v5/U_umbral_$2
FIN=${3:-200}      # con umbral se asienta en ~20 s; 200 da ventana de sobra
COTA=${4:-0.50}    # cota de la corona. 0.50 es la de la tanda principal: para
                   # comparar mallas entre si tiene que ser identica en todas.
                   # Otra cota solo para el segundo punto de operacion.

echo "================================================================"
echo "Umbral en $(basename $1)  ->  T2_v5/U_umbral_$2"
echo "================================================================"

[ -d "$ORIGEN" ] || { echo "No existe $ORIGEN"; exit 1; }
for f in ~/poner_umbral.py ~/arreglar_salidas.py ~/limpiar_campos.py; do
    [ -f "$f" ] || { echo "Falta $f en su home"; exit 1; }
done

# ---------------------------------------------------------------- caso limpio
echo ""
echo "1. caso limpio (sin carpetas de tiempo ni malla vieja)"
rm -rf "$LIMPIO"
mkdir -p "$LIMPIO/constant"
cp -r "$ORIGEN/system" "$LIMPIO"/
for d in "$ORIGEN"/constant/*; do
    [ "$(basename "$d")" = polyMesh ] || cp -r "$d" "$LIMPIO/constant"/
done

# El caso de 10 cm no tiene 0.orig: tiene 0, y dentro de 0 el campo
# alpha.water ya esta escrito celda a celda por setFields sobre la malla
# vieja (nonuniform List<scalar> con tantos valores como celdas tenia).
# El campo limpio es alpha.water.orig. Los demas (U, k, epsilon, nut, p_rgh)
# nunca se tocaron, porque el solver escribe en carpetas de tiempo nuevas.
if [ -d "$ORIGEN/0.orig" ]; then
    cp -r "$ORIGEN/0.orig" "$LIMPIO"/
else
    cp -r "$ORIGEN/0" "$LIMPIO/0.orig"
    [ -f "$LIMPIO/0.orig/alpha.water.orig" ] || {
        echo "   No hay 0.orig ni 0/alpha.water.orig; pare y avise"; exit 1; }
    cp "$LIMPIO/0.orig/alpha.water.orig" "$LIMPIO/0.orig/alpha.water"
    echo "   0.orig reconstruido desde 0 con alpha.water.orig"
fi

# Algun campo puede llevar un internalField con un valor por celda de la malla
# vieja: un campo ya resuelto que acabo escrito encima de la condicion inicial.
# Eso no se arregla, pero el archivo uniforme original es el mismo en todos los
# casos (misma geometria, mismos parches, mismo caudal), asi que se toma
# prestado del primer caso que lo tenga limpio.
DONANTES="$HOME/simulaciones/T2_v4/G1_gruesa_20cm
$HOME/simulaciones/T2_v4/G2_media_14cm
$HOME/simulaciones/T2_v3b/G1_gruesa_20cm
$HOME/simulaciones/T2_v3b/G2_media_14cm
$HOME/simulaciones/T2_v2/M1_gruesa_10cm"

echo ""
for campo in "$LIMPIO"/0.orig/*; do
    n=$(basename "$campo")
    grep -q "^internalField *nonuniform" "$campo" 2>/dev/null || continue
    echo "   $n tiene un internalField por celda; buscando uno limpio"
    hallado=""
    while read -r c; do
        [ -f "$c/0/$n" ] || continue
        grep -q "^internalField *uniform" "$c/0/$n" || continue
        cp "$c/0/$n" "$campo"
        hallado=$c
        echo "      tomado de $c"
        break
    done <<< "$DONANTES"
    [ -n "$hallado" ] || {
        echo "      ningun caso tiene un $n limpio. Pare y avise."; exit 1; }
done

# y ahora las listas por cara de los contornos, que si se devuelven a uniforme
echo ""
python3 ~/limpiar_campos.py "$LIMPIO/0.orig"
rm -f "$LIMPIO"/0.orig/*.bak

echo "   $(du -sh "$LIMPIO" | cut -f1)   $(ls "$LIMPIO/constant" | tr '\n' ' ')"
[ -f "$LIMPIO/constant/geometry/canal.stl" ] || {
    echo "   No esta constant/geometry/canal.stl; pare y avise"; exit 1; }

# -------------------------------------------------------------------- umbral
echo ""
echo "2. umbral a $COTA m"
rm -rf "$CASO"
python3 ~/poner_umbral.py "$LIMPIO" "$CASO" "$COTA"

# ------------------------------------------------- salidas a la atmosfera
echo ""
echo "3. salidas abiertas a la atmosfera"
python3 ~/arreglar_salidas.py "$CASO"

# -------------------------------------------------------------- controlDict
echo ""
echo "4. controlDict"
cd "$CASO"
foamDictionary system/controlDict -entry startFrom  -set startTime
foamDictionary system/controlDict -entry startTime  -set 0
foamDictionary system/controlDict -entry stopAt     -set endTime
foamDictionary system/controlDict -entry endTime    -set $FIN
foamDictionary system/controlDict -entry maxDeltaT  -set 0.01

# ------------------------------------------------------------------- mallado
echo ""
echo "5. mallado (unos minutos)"
[ -f system/surfaceFeaturesDict ] && surfaceFeatures > log.surfaceFeatures 2>&1
blockMesh                 > log.blockMesh 2>&1
snappyHexMesh -overwrite  > log.snappyHexMesh 2>&1
checkMesh                 > log.checkMesh 2>&1
echo "   celdas : $(grep -m1 'cells:' log.checkMesh)"
echo "   calidad: $(grep -m1 'Mesh OK\|Failed' log.checkMesh)"

echo ""
echo "6. areas de los parches (el umbral tiene que notarse)"
grep -A3 -E "^ *(inlet|outlet1|outlet2)" log.checkMesh | grep -E "inlet|outlet|Area" || true

# -------------------------------------------------------------- condiciones
echo ""
echo "7. campos iniciales"
rm -rf 0
cp -r 0.orig 0
setFields > log.setFields 2>&1
tail -2 log.setFields

# ------------------------------------------------------------------- lanzar
echo ""
echo "8. lanzando"
nohup foamRun > log.foamRun 2>&1 &
PID=$!
sleep 25
echo ""
if kill -0 $PID 2>/dev/null; then
    echo "================================================================"
    echo "EN MARCHA   PID $PID   caso $CASO"
    echo "================================================================"
    tail -3 log.foamRun
    echo ""
    echo "Para seguirla:   python3 ~/avance.py $CASO"
    echo "Para pararla:    cd $CASO && foamDictionary system/controlDict -entry stopAt -set writeNow"
else
    echo "================================================================"
    echo "NO ARRANCO. Las ultimas lineas del log:"
    echo "================================================================"
    tail -20 log.foamRun
    exit 1
fi
