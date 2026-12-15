# -*- coding: utf-8 -*-
# Trabajo 2 - medida de la zona de separacion, version corregida.
#
# El umbral sobre Ux solo vale en el ramal recto. En el ramal lateral el flujo
# avanza en +y, asi que alli el retorno se mide sobre Uy. Este guion mide las
# dos zonas por separado, en el plano z = 0.8 y en todo el volumen de agua,
# y dice cual de las dos existe realmente.
#
# Uso: ParaView > View > Python Shell > Run Script, despues de figuras_t2.py

from paraview.simple import *

T = 250.0        # instante
B2 = 2.0         # ancho del ramal lateral, para adimensionalizar
UMBRAL = -0.01   # m/s; por debajo de esto es ruido numerico, no retorno
MARGEN = 0.05    # m; el corte se aleja media celda de la pared para no
                 # generar celdas degeneradas sobre el propio plano

corte = FindSource('F2_corte')
Zsrc = FindSource('Z')
if corte is None or Zsrc is None:
    raise RuntimeError("Faltan F2_corte o Z. Ejecute antes figuras_t2.py")

print("=" * 64)
print("Zona de separacion - medida por ramal")
print("=" * 64)


def medir(etiqueta, fuente, expr, origen, normal, a_lo_largo):
    calc = Calculator(registrationName='sep_c_' + etiqueta, Input=fuente)
    calc.AttributeType = 'Point Data'
    calc.ResultArrayName = 'w'
    calc.Function = expr

    rec = Clip(registrationName='sep_k_' + etiqueta, Input=calc)
    rec.ClipType = 'Plane'
    rec.ClipType.Origin = origen
    rec.ClipType.Normal = normal
    rec.Invert = 0                      # se queda con el lado positivo

    # solo agua: fuera del liquido Uy y Ux no significan nada
    agua = Threshold(registrationName='sep_a_' + etiqueta, Input=rec)
    agua.Scalars = ['POINTS', 'alpha.water']
    agua.LowerThreshold = 0.5
    agua.UpperThreshold = 1.5

    th = Threshold(registrationName='sep_' + etiqueta, Input=agua)
    th.Scalars = ['POINTS', 'w']
    th.LowerThreshold = -10.0
    th.UpperThreshold = UMBRAL
    th.UpdatePipeline(T)

    n = th.GetDataInformation().GetNumberOfCells()
    print("")
    print("--- %s" % etiqueta)
    print("    celdas con retorno : %d" % n)
    if n == 0:
        print("    NO hay flujo de retorno medible en este tramo.")
        return
    b = th.GetDataInformation().GetBounds()
    print("    x : %8.4f a %8.4f   (%6.4f m)" % (b[0], b[1], b[1] - b[0]))
    print("    y : %8.4f a %8.4f   (%6.4f m)" % (b[2], b[3], b[3] - b[2]))
    print("    z : %8.4f a %8.4f   (%6.4f m)" % (b[4], b[5], b[5] - b[4]))
    L = (b[3] - b[2]) if a_lo_largo == 'y' else (b[1] - b[0])
    print("    Ls      : %8.4f m" % L)
    print("    Ls / b2 : %8.4f" % (L / B2))


# ---- ramal 1, el recto: avanza en +x, el retorno es Ux < 0, solo en x > 2
medir('ramal1_plano', corte, 'U_X', [2.0 + MARGEN, 0.0, 0.0], [1.0, 0.0, 0.0], 'x')
medir('ramal1_volumen', Zsrc, 'U_X', [2.0 + MARGEN, 0.0, 0.0], [1.0, 0.0, 0.0], 'x')

# ---- ramal 2, el lateral: avanza en +y, el retorno es Uy < 0, solo en y > 2
medir('ramal2_plano', corte, 'U_Y', [0.0, 2.0 + MARGEN, 0.0], [0.0, 1.0, 0.0], 'y')
medir('ramal2_volumen', Zsrc, 'U_Y', [0.0, 2.0 + MARGEN, 0.0], [0.0, 1.0, 0.0], 'y')

print("")
print("=" * 64)
print("Mande estas lineas tal cual.")
print("=" * 64)
