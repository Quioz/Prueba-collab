#!/bin/bash
# Recoge los datos de recursos de calculo y de calidad de malla que faltan
# para las tablas del Trabajo 2 (MIH-626).
#
# No modifica ningun caso: solo lee los log que ya existen. Escribe un unico
# archivo de texto en su carpeta personal, que es el que hay que devolver.
#
# Uso:
#     bash recursos.sh                       # busca los casos por su cuenta
#     bash recursos.sh CASO [CASO ...]       # o se le dan a mano
#
# Ejemplo:
#     bash recursos.sh ~/simulaciones/T2_v4/G1_gruesa_20cm
#
# Solo usa bash, grep y awk. No hace falta Python ni cargar OpenFOAM.

set -u

SALIDA="$HOME/recursos_$(hostname)_$(whoami).txt"

# ---------------------------------------------------------------- utilidades
linea() { printf '%s\n' "----------------------------------------------------------------"; }

# Primer valor que aparece tras un patron, en la ultima coincidencia del log
ultimo() { grep -a "$2" "$1" 2>/dev/null | tail -1; }

# Convierte segundos a h:mm:ss
hhmmss() {
    awk -v s="$1" 'BEGIN{
        if (s=="" || s+0<=0) {print "-"; exit}
        h=int(s/3600); m=int((s-h*3600)/60); g=int(s-h*3600-m*60);
        printf "%d:%02d:%02d", h, m, g}'
}

# ---------------------------------------------------------------- la maquina
maquina() {
    linea
    echo "MAQUINA"
    linea
    echo "equipo          : $(hostname)"
    echo "usuario         : $(whoami)"
    echo "fecha del informe: $(date '+%Y-%m-%d %H:%M')"

    if command -v lscpu > /dev/null 2>&1; then
        echo "procesador      : $(lscpu | awk -F: '/Model name/{gsub(/^[ \t]+/,"",$2); print $2; exit}')"
        echo "nucleos fisicos : $(lscpu | awk -F: '/^Core\(s\) per socket/{gsub(/ /,"",$2); print $2; exit}')"
        echo "hilos totales   : $(lscpu | awk -F: '/^CPU\(s\)/{gsub(/ /,"",$2); print $2; exit}')"
        echo "frecuencia max  : $(lscpu | awk -F: '/CPU max MHz/{gsub(/ /,"",$2); printf "%.0f MHz", $2; exit}')"
    else
        echo "procesador      : $(awk -F: '/model name/{gsub(/^[ \t]+/,"",$2); print $2; exit}' /proc/cpuinfo)"
        echo "hilos totales   : $(grep -c ^processor /proc/cpuinfo)"
    fi

    echo "memoria RAM     : $(awk '/MemTotal/{printf "%.1f GiB", $2/1048576}' /proc/meminfo)"
    echo "sistema         : $(uname -sr)"
    if [ -n "${WSL_DISTRO_NAME:-}" ]; then
        echo "entorno         : WSL, distribucion $WSL_DISTRO_NAME"
    fi
    if [ -d /opt/openfoam13 ]; then
        echo "OpenFOAM        : 13 (Foundation, /opt/openfoam13)"
    else
        echo "OpenFOAM        : $(ls -d /opt/openfoam* 2>/dev/null | tr '\n' ' ')"
    fi
    echo ""
    echo "NOTA: las simulaciones de este trabajo se ejecutaron en serie, en un"
    echo "unico nucleo. Los hilos totales son los de la maquina, no los usados."
    echo ""
}

# ------------------------------------------------------------ calidad de malla
calidad() {
    local caso="$1" log="$caso/log.checkMesh"
    if [ ! -f "$log" ]; then
        echo "   calidad de malla : no hay log.checkMesh"
        return
    fi
    local celdas noOrtMax noOrtMed oblic relasp volmin volmax veredicto
    celdas=$(grep -a -m1 "cells:" "$log" | awk '{print $2}')
    noOrtMax=$(grep -a "non-orthogonality" "$log" | tail -1 | awk '{for(i=1;i<=NF;i++) if($i=="Max:") print $(i+1)}')
    noOrtMed=$(grep -a "non-orthogonality" "$log" | tail -1 | awk '{for(i=1;i<=NF;i++) if($i=="average:") print $(i+1)}')
    oblic=$(grep -a "Max skewness" "$log" | tail -1 | awk '{print $4}')
    relasp=$(grep -a "Max aspect ratio" "$log" | tail -1 | awk '{print $5}')
    # El renglon es del tipo: "Min volume = 1.2e-05. Max volume = 2.7e-03. ..."
    # Hay que recortar solo el punto final, no todos: con tr -d '.' un
    # 1.2e-05 se convertiria en 12e-05.
    local vol
    vol=$(grep -a "Min volume" "$log" | tail -1 |
          sed -n 's/.*Min volume = \([^ ]*\)\.* *Max volume = \([^ ]*\)\.*.*/\1 \2/p')
    volmin=$(echo "$vol" | awk '{print $1}' | sed 's/\.$//')
    volmax=$(echo "$vol" | awk '{print $2}' | sed 's/\.$//')
    if grep -aq "^Mesh OK" "$log"; then
        veredicto="Mesh OK"
    else
        veredicto=$(grep -a "Failed" "$log" | tail -1)
        [ -z "$veredicto" ] && veredicto="sin veredicto en el log"
    fi
    echo "   celdas              : ${celdas:--}"
    echo "   no ortogonalidad max: ${noOrtMax:--}   media: ${noOrtMed:--}"
    echo "   oblicuidad max      : ${oblic:--}"
    echo "   relacion de aspecto : ${relasp:--}"
    echo "   volumen min / max   : ${volmin:--} / ${volmax:--}"
    echo "   veredicto checkMesh : $veredicto"
}

# ---------------------------------------------------------- tiempo de calculo
tiempos() {
    local caso="$1"
    local logs
    logs=$(ls -1t "$caso"/log.foamRun* 2>/dev/null)
    if [ -z "$logs" ]; then
        echo "   calculo          : no hay log.foamRun"
        return
    fi
    local total=0 pasos=0 t0="" t1="" n=0
    for L in $logs; do
        local ej
        ej=$(ultimo "$L" "^ExecutionTime" | awk '{print $3}')
        [ -n "$ej" ] && total=$(awk -v a="$total" -v b="$ej" 'BEGIN{print a+b}')
        local p
        p=$(grep -ac "^Time = " "$L")
        pasos=$((pasos + p))
        local primera ultima
        primera=$(grep -a -m1 "^Time = " "$L" | awk '{print $3}')
        ultima=$(ultimo "$L" "^Time = " | awk '{print $3}')
        [ -z "$t0" ] && t0="$primera"
        [ -n "$ultima" ] && t1="$ultima"
        n=$((n + 1))
    done
    # el mas antiguo da el instante inicial
    local viejo
    viejo=$(ls -1tr "$caso"/log.foamRun* 2>/dev/null | head -1)
    t0=$(grep -a -m1 "^Time = " "$viejo" 2>/dev/null | awk '{print $3}')
    # y el mas reciente el final
    local nuevo
    nuevo=$(ls -1t "$caso"/log.foamRun* 2>/dev/null | head -1)
    t1=$(ultimo "$nuevo" "^Time = " | awk '{print $3}')

    echo "   logs del solver  : $n  ($(echo $logs | xargs -n1 basename | tr '\n' ' '))"
    echo "   tiempo simulado  : ${t0:--} a ${t1:--} s"
    echo "   pasos de tiempo  : $pasos"
    echo "   ExecutionTime    : $(printf '%.0f' "$total" 2>/dev/null || echo "$total") s   = $(hhmmss "$total")"
    if [ -n "$t1" ] && [ -n "$t0" ]; then
        echo "   ritmo            : $(awk -v e="$total" -v a="$t0" -v b="$t1" \
            'BEGIN{d=b-a; if(d>0) printf "%.1f s de calculo por s simulado", e/d; else print "-"}')"
    fi
}

# ------------------------------------------------------------------ un caso
un_caso() {
    local caso="${1%/}"
    linea
    echo "CASO: $caso"
    linea
    if [ ! -d "$caso" ]; then
        echo "   no existe"
        echo ""
        return
    fi
    tiempos "$caso"
    calidad "$caso"
    echo ""
}

# ========================================================== programa principal
{
    echo "================================================================"
    echo " RECURSOS DE CALCULO Y CALIDAD DE MALLA - Trabajo 2 (MIH-626)"
    echo "================================================================"
    echo ""
    maquina

    if [ "$#" -gt 0 ]; then
        casos=("$@")
    else
        # busca cualquier carpeta que tenga un log del solver
        mapfile -t casos < <(find "$HOME" -maxdepth 5 -name "log.foamRun*" -printf '%h\n' 2>/dev/null | sort -u)
    fi

    if [ "${#casos[@]}" -eq 0 ]; then
        echo "No se encontro ningun caso con log.foamRun bajo $HOME."
        echo "Ejecutelo indicando las carpetas a mano, por ejemplo:"
        echo "   bash recursos.sh ~/simulaciones/T2_v4/G1_gruesa_20cm"
    else
        echo "Se encontraron ${#casos[@]} caso(s)."
        echo ""
        for c in "${casos[@]}"; do
            un_caso "$c"
        done
    fi

    linea
    echo "FIN DEL INFORME"
    linea
} | tee "$SALIDA"

echo ""
echo "================================================================"
echo "Listo. Devuelva este archivo:"
echo "   $SALIDA"
echo ""
echo "Para copiarlo a Windows, por ejemplo al Escritorio:"
echo "   cp \"$SALIDA\" /mnt/c/Users/\$USER/Desktop/"
echo "================================================================"
