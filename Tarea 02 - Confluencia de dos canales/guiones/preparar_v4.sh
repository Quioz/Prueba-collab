#!/usr/bin/env bash
# Trabajo 2 - preparacion de la tanda v4
#
# Corrige la unica diferencia real entre las tres corridas: el paso de tiempo.
# La malla de 14 cm corrio pegada a maxDeltaT = 0.1 y avanzo con un paso 25
# veces mayor que la de 10 cm, y por eso acabo en otro estado hidraulico.
# Aqui se baja maxDeltaT a 0.01 en las tres, para que mande el Courant, y se
# alarga endTime a 500 s para alcanzar el regimen permanente.
#
#   - 20 y 14 cm: copia limpia en ~/simulaciones/T2_v4, se rehacen desde cero
#   - 10 cm: se continua en su sitio desde el ultimo instante guardado
#
# Uso:  bash preparar_v4.sh

set -u

BASE="$HOME/simulaciones"
V4="$BASE/T2_v4"
DEST="/mnt/e/02. H&H - CICLO II/TAREAS CICLO - II/2. FLUJO EN SUPERFICIE LIBRE/Tarea 02"
ENDTIME=500
MAXDT=0.01

echo "=============================================================="
echo "Preparacion de la tanda v4   (endTime=$ENDTIME, maxDeltaT=$MAXDT)"
echo "=============================================================="

mkdir -p "$V4"

limpiar() {
    local c="$1"
    rm -rf "$c/constant/polyMesh" "$c/postProcessing" "$c/processor"*
    rm -f "$c"/log.* "$c"/*.foam
    local d
    for d in "$c"/[0-9]*; do
        [ -d "$d" ] || continue
        case "$(basename "$d")" in
            0|0.orig) ;;
            *) rm -rf "$d" ;;
        esac
    done
}

ajustar() {
    local f="$1/system/controlDict"
    [ -f "$f" ] || { echo "   NO existe $f"; return 1; }
    sed -i "s|^\( *startFrom  *\).*|\1$2;|"      "$f"
    sed -i "s|^\( *endTime  *\).*|\1$ENDTIME;|"  "$f"
    sed -i "s|^\( *maxDeltaT  *\).*|\1$MAXDT;|"  "$f"
    echo "   controlDict ahora:"
    grep -E "^ *(startFrom|endTime|deltaT|maxDeltaT|maxCo|maxAlphaCo|writeInterval)" "$f" \
        | sed 's/^/      /'
}

# ---------------------------------------------------- 20 y 14 cm, desde cero
for par in "G1_gruesa_20cm:$BASE/T2_v3b/G1_gruesa_20cm" \
           "G2_media_14cm:$BASE/T2_v3b/G2_media_14cm"; do
    n="${par%%:*}"
    s="${par#*:}"
    echo ""
    echo "--- $n"
    if [ ! -d "$s" ]; then
        echo "   origen no encontrado: $s"
        continue
    fi
    rm -rf "${V4:?}/$n"
    cp -a "$s" "$V4/$n"
    limpiar "$V4/$n"
    ajustar "$V4/$n" "startTime"
    if [ -f "$V4/$n/Allrun" ]; then
        chmod +x "$V4/$n/Allrun" "$V4/$n/Allclean" 2>/dev/null
        echo "   Allrun presente"
    else
        echo "   SIN Allrun: hay que mallar y lanzar a mano (ver el documento)"
    fi
    du -sh "$V4/$n" | sed 's/^/   tamano: /'
done

# ------------------------------------------------------- 10 cm, continuacion
M1="$BASE/T2_v3/M1_gruesa_10cm"
echo ""
echo "--- M1_gruesa_10cm  (continuacion en su sitio)"
if [ -d "$M1" ]; then
    cp -a "$M1/system/controlDict" "$M1/system/controlDict.bak" 2>/dev/null
    ajustar "$M1" "latestTime"
    echo "   ultimo instante guardado:"
    ls -d "$M1"/[0-9]* 2>/dev/null | xargs -n1 basename 2>/dev/null \
        | sort -g | tail -1 | sed 's/^/      /'
else
    echo "   no encontrado: $M1"
fi

# ----------------------------------------------------- empaquetar para envio
echo ""
echo "--- empaquetando para los companeros"
mkdir -p "$DEST"
cd "$V4" || exit 1
for n in G1_gruesa_20cm G2_media_14cm; do
    [ -d "$n" ] || continue
    if command -v zip >/dev/null 2>&1; then
        rm -f "$DEST/T2_v4_$n.zip"
        zip -rq "$DEST/T2_v4_$n.zip" "$n" && echo "   $DEST/T2_v4_$n.zip"
    else
        tar czf "$DEST/T2_v4_$n.tar.gz" "$n" && echo "   $DEST/T2_v4_$n.tar.gz"
    fi
done

echo ""
echo "=============================================================="
echo "LISTO. Para lanzar la continuacion de 10 cm en esta maquina:"
echo ""
echo "   cd $M1"
echo "   nohup foamRun > log.foamRun.3 2>&1 &"
echo "   tail -f log.foamRun.3"
echo ""
echo "Si la corrio en paralelo, en su lugar:"
echo ""
echo "   cd $M1"
echo "   nohup mpirun --use-hwthread-cpus -np 4 foamRun -parallel > log.foamRun.3 2>&1 &"
echo ""
echo "Para vigilar el avance sin parar nada:"
echo "   grep '^Time =' log.foamRun.3 | tail -3"
echo "=============================================================="
