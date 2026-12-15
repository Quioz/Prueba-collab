# -*- coding: utf-8 -*-
# Trabajo 2 (MIH-626) - las dos medidas que faltan en el apartado de resultados.
#
#   (A) Posicion de la superficie divisoria en la seccion de aproximacion.
#       No se traza ninguna linea de corriente: se integra el caudal de agua
#       acumulado a lo ancho de la seccion y se busca la ordenada y* en la que
#       ese acumulado iguala al caudal del ramal recto. Esa y* es, por
#       definicion, el punto por el que pasa la superficie que separa el agua
#       que sale por un ramal de la que sale por el otro. Es una medida de
#       flujo, no de dibujo, asi que no depende de donde se siembren las lineas.
#
#   (B) Velocidad transversal maxima en cada seccion del ramal lateral,
#       adimensionalizada con la velocidad media del propio ramal. Transversal
#       = la componente contenida en el plano de la seccion, es decir la
#       corriente secundaria: sqrt(Ux^2 + Uz^2) para una seccion y = cte.
#
# Uso:  ParaView > Edit > Reset Session
#       View > Python Shell > boton "Run Script" > elegir este archivo.
#
# No escribe ningun archivo: imprime en la consola. Tarda ~1 min.

import os
from paraview.simple import *
from paraview import servermanager as sm

CASO_DIR = r"\\wsl.localhost\Ubuntu\home\profesional\simulaciones\T2_v5\U_umbral_14cm"
T_OBJETIVO = 200.0
SECCIONES_Y = [3.0, 5.0, 9.0]
PHI = 0.3314          # reparto medido en esta corrida (Q2/Q0)

# ------------------------------------------------------------------ lectura
marcador = os.path.join(CASO_DIR, "caso.foam")
if not os.path.exists(marcador):
    open(marcador, "w").close()

r = OpenFOAMReader(FileName=marcador)
r.MeshRegions = ["internalMesh"]
r.CellArrays = ["alpha.water", "U", "p_rgh"]
r.UpdatePipeline()

tiempos = list(r.TimestepValues or [])
if not tiempos:
    raise RuntimeError("el lector no ve ningun instante guardado")
t = min(tiempos, key=lambda v: abs(v - T_OBJETIVO))
print("instante leido: %.3f s  (de %d guardados)" % (t, len(tiempos)))
r.UpdatePipeline(t)

c2p = CellDatatoPointData(Input=r)
c2p.UpdatePipeline(t)

xmin, xmax, ymin, ymax, zmin, zmax = c2p.GetDataInformation().GetBounds()
print("dominio: x [%.2f, %.2f]  y [%.2f, %.2f]  z [%.2f, %.2f]"
      % (xmin, xmax, ymin, ymax, zmin, zmax))


def integra(fuente, nombre):
    """Integral de superficie de un arreglo escalar de puntos."""
    iv = IntegrateVariables(Input=fuente)
    iv.DivideCellDataByVolume = 0
    iv.UpdatePipeline(t)
    d = sm.Fetch(iv)
    a = d.GetPointData().GetArray(nombre)
    v = a.GetValue(0) if a and a.GetNumberOfTuples() else 0.0
    Delete(iv)
    return v


# ============================================ (A) superficie divisoria
# Seccion de aproximacion, aguas arriba de la abertura lateral.
X_S = xmin + 0.5
print("")
print("=== (A) superficie divisoria en x = %.2f m" % X_S)

sx = Slice(Input=c2p)
sx.SliceType = "Plane"
sx.SliceType.Origin = [X_S, 0.0, 0.0]
sx.SliceType.Normal = [1.0, 0.0, 0.0]

qx = Calculator(Input=sx)
qx.ResultArrayName = "qx"
qx.Function = '"alpha.water"*U_X'
qx.UpdatePipeline(t)

Q0 = integra(qx, "qx")
Q1 = (1.0 - PHI) * Q0          # ramal recto
print("caudal de agua en la seccion: %.4f m3/s" % Q0)
print("objetivo (ramal recto, 1-phi): %.4f m3/s" % Q1)

# acumulado desde y = ymin, por biseccion sobre el corte
def acumulado(y0):
    cl = Clip(Input=qx)
    cl.ClipType = "Plane"
    cl.ClipType.Origin = [0.0, y0, 0.0]
    cl.ClipType.Normal = [0.0, 1.0, 0.0]
    cl.Invert = 1                      # conserva y < y0
    cl.UpdatePipeline(t)
    v = integra(cl, "qx")
    Delete(cl)
    return v

a, b = ymin, ymax
for _ in range(34):
    m = 0.5 * (a + b)
    if acumulado(m) < Q1:
        a = m
    else:
        b = m
y_div = 0.5 * (a + b)

ancho = ymax - ymin
print("y* (superficie divisoria) = %.4f m" % y_div)
print("   medida desde la pared y = %.2f : %.4f m" % (ymin, y_div - ymin))
print("   fraccion del ancho de aproximacion: %.4f" % ((y_div - ymin) / ancho))
print("   si el reparto fuera uniforme en la vertical seria: %.4f"
      % (1.0 - PHI))
print("   desvio: %+.4f del ancho  (= %+.3f m)"
      % ((y_div - ymin) / ancho - (1.0 - PHI),
         ((y_div - ymin) / ancho - (1.0 - PHI)) * ancho))
print("   esquina del nudo (Formulacion I): y = 1.00 m")

# perfil del acumulado, por si conviene llevarlo al texto
print("   acumulado(y)/Q0 :", end=" ")
for yy in [ymin + k * ancho / 8.0 for k in range(1, 8)]:
    print("%.2f:%.3f" % (yy, acumulado(yy) / Q0), end="  ")
print("")

# ============================================ (B) velocidad transversal
print("")
print("=== (B) velocidad transversal maxima por seccion del ramal lateral")
print("%-8s %10s %10s %10s %10s" % ("seccion", "A_agua", "V_media", "Ut_max", "Ut/V"))

for ys in SECCIONES_Y:
    sy = Slice(Input=c2p)
    sy.SliceType = "Plane"
    sy.SliceType.Origin = [0.0, ys, 0.0]
    sy.SliceType.Normal = [0.0, 1.0, 0.0]

    # solo fase liquida
    th = Threshold(Input=sy)
    th.Scalars = ["POINTS", "alpha.water"]
    th.LowerThreshold = 0.5
    th.UpperThreshold = 1.0
    th.ThresholdMethod = "Between"

    ca = Calculator(Input=th)
    ca.ResultArrayName = "Ut"
    ca.Function = "sqrt(U_X*U_X + U_Z*U_Z)"     # en el plano de la seccion
    ca.UpdatePipeline(t)

    # area mojada y caudal, sobre el corte completo ponderando por alpha
    aa = Calculator(Input=sy)
    aa.ResultArrayName = "aw"
    aa.Function = '"alpha.water"'
    ab = Calculator(Input=aa)
    ab.ResultArrayName = "qy"
    ab.Function = '"alpha.water"*U_Y'
    ab.UpdatePipeline(t)

    A = integra(aa, "aw")
    Q = integra(ab, "qy")
    V = Q / A if A else float("nan")

    arr = ca.PointData["Ut"]
    Utmax = arr.GetRange()[1] if arr else float("nan")

    print("y = %-4.1f %10.4f %10.4f %10.4f %10.3f"
          % (ys, A, V, Utmax, Utmax / V if V else float("nan")))

    for s in (ca, ab, aa, th, sy):
        Delete(s)

print("")
print("Listo. Copie todo lo impreso.")
