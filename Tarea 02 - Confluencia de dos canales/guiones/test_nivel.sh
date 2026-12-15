#!/usr/bin/env bash
# Trabajo 2 - experimento de unicidad de la solucion
#
# Prepara copias de un caso que solo se diferencian en el nivel de agua inicial
# del setFields. La velocidad inicial se ajusta en cada una para que el caudal
# de partida sea el mismo, 12 m3/s, de modo que lo unico que cambia es el
# volumen de agua con que arranca la simulacion.
#
#   Si todas terminan en el mismo calado   -> la solucion es unica y la
#                                             condicion de salida basta.
#   Si terminan en calados distintos       -> el vertido libre no impone
#                                             control en regimen lento y el
#                                             problema esta mal planteado.
#
# Ya tenemos las tres mallas arrancadas desde 1.60 m, asi que esos casos no hay
# que repetirlos.
#
# Uso:
#   bash test_nivel.sh ~/openfoam_casos/G1_gruesa_20cm 1.00 2.20
#   bash test_nivel.sh ~/simulacion/T2_v3/G2_media_14cm 2.20
#
# Tercera forma, con el tiempo final distinto del de por defecto:
#   FIN=300 bash test_nivel.sh ~/ruta/al/caso 2.20

set -u
ORIG="${1:-}"
shift || true
NIVELES=("$@")
[ ${#NIVELES[@]} -eq 0 ] && NIVELES=("1.00" "2.20")
FIN="${FIN:-350}"

if [ -z "$ORIG" ] || [ ! -d "$ORIG/system" ]; then
    echo "Pase la ruta del caso como primer argumento. Por ejemplo:"
    echo "   bash test_nivel.sh ~/openfoam_casos/G1_gruesa_20cm 1.00 2.20"
    exit 1
fi
DEST="$(dirname "$ORIG")"
echo "origen      : $ORIG"
echo "destino     : $DEST"
echo "niveles     : ${NIVELES[*]}"
echo "endTime     : $FIN s"

CREADOS=()
for h in "${NIVELES[@]}"; do
    # caudal inicial igual en todas: U = 12 / (4 m de ancho * calado)
    u=$(awk -v h="$h" 'BEGIN{printf "%.4f", 3.0/h}')
    etiqueta=$(awk -v h="$h" 'BEGIN{printf "%03d", h*100}')
    nombre="N_h$etiqueta"
    dst="$DEST/$nombre"

    echo ""
    echo "--- $nombre   nivel inicial $h m, velocidad inicial $u m/s"
    rm -rf "$dst"
    cp -a "$ORIG" "$dst"

    rm -rf "$dst/constant/polyMesh" "$dst/postProcessing" "$dst/processor"*
    rm -f "$dst"/log.* "$dst"/*.foam "$dst"/*.OpenFOAM
    for d in "$dst"/[0-9]*; do
        [ -d "$d" ] || continue
        case "$(basename "$d")" in 0|0.orig) ;; *) rm -rf "$d" ;; esac
    done

    sed -i "s|(1e5 1e5 [0-9.]*)|(1e5 1e5 $h)|"             "$dst/system/setFieldsDict"
    sed -i "s|U  *([0-9.]* 0 0)|U               ($u 0 0)|" "$dst/system/setFieldsDict"
    sed -i "s|^\( *endTime  *\).*|\1$FIN;|"                "$dst/system/controlDict"
    sed -i "s|^\( *startFrom  *\).*|\1startTime;|"         "$dst/system/controlDict"

    echo "    comprobacion:"
    grep -E "box|U  " "$dst/system/setFieldsDict" | sed 's/^/      /'
    grep -E "^ *(startFrom|endTime|maxDeltaT|maxCo)" "$dst/system/controlDict" | sed 's/^/      /'
    chmod +x "$dst/Allrun" "$dst/Allclean" 2>/dev/null
    [ -f "$dst/Allrun" ] || echo "    OJO: no hay Allrun en esta copia"
    CREADOS+=("$nombre")
done

cadena=""
for n in "${CREADOS[@]}"; do
    [ -n "$cadena" ] && cadena="$cadena; cd \"$DEST\""
    cadena="$cadena; cd $n && ./Allrun"
done
cadena="${cadena#; }"

echo ""
echo "=============================================================="
echo "Lanzar, en una sola linea:"
echo ""
echo "  cd \"$DEST\" && nohup bash -c '$cadena' > ~/log.test_nivel 2>&1 &"
echo ""
echo "Ver por donde va:"
for n in "${CREADOS[@]}"; do
    echo "  grep '^Time =' \"$DEST/$n/log.foamRun\" | tail -1"
done
echo ""
echo "Al terminar, devolver esto:"
for n in "${CREADOS[@]}"; do
    echo "  cd \"$DEST/$n\" && tar czf ~/serie_$n.tar.gz postProcessing"
done
echo "=============================================================="
