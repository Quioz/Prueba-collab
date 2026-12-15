# -*- coding: utf-8 -*-
# Trabajo 2 - Bifurcacion 90 grados - extraccion de figuras locales
# Construye el arbol completo de ParaView, exporta los cinco perfiles de
# presion a CSV e imprime las medidas que van en la tabla de la V2.
#
# Uso:  ParaView > View > Python Shell > boton "Run Script" > elegir este archivo.
#
# Para repetir en otra malla, cambie solo la linea CASO y vuelva a ejecutarlo
# despues de un Edit > Reset Session.

import os
from paraview.simple import *

# ---------------------------------------------------------------- rutas
CASO = r"\\wsl.localhost\Ubuntu\home\profesional\simulaciones\T2_v3b\G1_gruesa_20cm\caso.foam"
SALIDA = r"E:\02. H&H - CICLO II\TAREAS CICLO - II\2. FLUJO EN SUPERFICIE LIBRE\Tarea 02\figuras"

# etiqueta que se añade al nombre de los CSV, para no mezclar mallas
MALLA = "20cm"

os.makedirs(SALIDA, exist_ok=True)


def poner(p, **kv):
    """Fija propiedades y avisa de las que esta version de ParaView no tiene."""
    for k, v in kv.items():
        try:
            setattr(p, k, v)
        except Exception:
            print("   aviso: esta version no tiene la propiedad", k)


print("=" * 62)
print("Trabajo 2 - extraccion de campos locales")
print("=" * 62)

# ------------------------------------------------------------- 1. lector
caso = OpenFOAMReader(registrationName='caso.foam', FileName=CASO)
poner(caso,
      MeshRegions=['internalMesh'],
      CellArrays=['U', 'alpha.water', 'p', 'p_rgh'],
      SkipZeroTime=1,
      Createcelltopointfiltereddata=0)
caso.UpdatePipeline()

tiempos = caso.TimestepValues
if not tiempos:
    raise RuntimeError("El lector no encontro instantes guardados. Revise la ruta CASO.")
t = tiempos[-1]
print("instantes guardados : %d" % len(tiempos))
print("instante final      : %.4f s  (indice %d)" % (t, len(tiempos) - 1))

escena = GetAnimationScene()
escena.UpdateAnimationUsingDataTimeSteps()
escena.AnimationTime = t
vista = GetActiveViewOrCreate('RenderView')
vista.ViewTime = t

# --------------------------------------------------------------- 2. base
PD = CellDatatoPointData(registrationName='PD', Input=caso)
poner(PD, ProcessAllArrays=1)

Z = Calculator(registrationName='Z', Input=PD)
Z.AttributeType = 'Point Data'
Z.ResultArrayName = 'z'
Z.Function = 'coordsZ'
Z.UpdatePipeline(t)
print("base PD + Z         : ok")

# ---------------------------------------------------------- 3. figura 1
lamina = Contour(registrationName='F1_lamina', Input=Z)
lamina.ContourBy = ['POINTS', 'alpha.water']
lamina.Isosurfaces = [0.5]
lamina.UpdatePipeline(t)
nl = lamina.GetDataInformation().GetNumberOfPoints()
print("F1 lamina libre     : %d nodos en la isosuperficie" % nl)
if nl == 0:
    print("   ATENCION: isosuperficie vacia. No hay interfaz agua-aire en este instante.")

# ---------------------------------------------------------- 4. figura 2
corte = Slice(registrationName='F2_corte', Input=Z)
corte.SliceType = 'Plane'
corte.SliceType.Origin = [0.0, 0.0, 0.8]
corte.SliceType.Normal = [0.0, 0.0, 1.0]

ux = Calculator(registrationName='F2_Ux', Input=corte)
ux.AttributeType = 'Point Data'
ux.ResultArrayName = 'Ux'
ux.Function = 'U_X'

sep = Threshold(registrationName='F2_separacion', Input=ux)
sep.Scalars = ['POINTS', 'Ux']
# ParaView 5.10 en adelante usa Lower/UpperThreshold; las anteriores ThresholdRange.
# Se prueban los dos nombres: el aviso del que no exista es normal.
poner(sep, LowerThreshold=-10.0, UpperThreshold=0.0, ThresholdMethod='Between')
poner(sep, ThresholdRange=[-10.0, 0.0])
sep.UpdatePipeline(t)

ncel = sep.GetDataInformation().GetNumberOfCells()
print("")
print("--- FIGURA 2 : zona de separacion -----------------------------")
if ncel == 0:
    print("   region de retorno vacia: no hay recirculacion en z = 0.8")
    print("   pruebe el corte a z = 0.5 antes de darlo por bueno")
else:
    b = sep.GetDataInformation().GetBounds()
    Ls = b[1] - b[0]
    print("   celdas con Ux < 0 : %d" % ncel)
    print("   bounds x          : %8.4f  a %8.4f" % (b[0], b[1]))
    print("   bounds y          : %8.4f  a %8.4f" % (b[2], b[3]))
    print("   bounds z          : %8.4f  a %8.4f" % (b[4], b[5]))
    print("   Ls                : %8.4f m" % Ls)
    print("   Ls / b2           : %8.4f      <-- a la tabla de la V2" % (Ls / 2.0))

# ---------------------------------------------------------- 5. figura 3
PUNTOS = [('P1', -6.0, 0.0),
          ('P2', 0.0, 0.0),
          ('P3', 2.4, 0.6),
          ('P4', 1.0, 3.0),
          ('P5', 5.0, -0.5)]

print("")
print("--- FIGURA 3 : perfiles verticales de presion -----------------")
for nombre, x, y in PUNTOS:
    pl = PlotOverLine(registrationName='perfil_' + nombre, Input=Z)
    try:
        pl.Point1 = [x, y, 0.02]
        pl.Point2 = [x, y, 2.38]
        pl.Resolution = 120
    except Exception:
        pl.Source.Point1 = [x, y, 0.02]
        pl.Source.Point2 = [x, y, 2.38]
        pl.Source.Resolution = 120
    pl.UpdatePipeline(t)
    archivo = os.path.join(SALIDA, "perfil_%s_%s.csv" % (nombre, MALLA))
    SaveData(archivo, proxy=pl, Precision=8, FieldAssociation='Point Data')
    print("   %s (%6.2f, %6.2f) -> %s" % (nombre, x, y, os.path.basename(archivo)))

# ---------------------------------------------------------- 6. figura 4
print("")
print("--- FIGURA 4 : corrientes secundarias en el ramal 2 -----------")
for yy in (3, 5, 9):
    c = Slice(registrationName='F4_corte_y%d' % yy, Input=Z)
    c.SliceType = 'Plane'
    c.SliceType.Origin = [0.0, float(yy), 0.0]
    c.SliceType.Normal = [0.0, 1.0, 0.0]

    u = Calculator(registrationName='F4_Usec_y%d' % yy, Input=c)
    u.AttributeType = 'Point Data'
    u.ResultArrayName = 'Usec'
    u.Function = 'U_X*iHat + U_Z*kHat'
    u.UpdatePipeline(t)

    try:
        info = u.GetPointDataInformation()['Usec']
        print("   y = %d :  |Usec| max = %.4f m/s" % (yy, info.GetRange(-1)[1]))
    except Exception:
        print("   y = %d :  lea el rango de Usec en la pestana Information" % yy)

    g = Glyph(registrationName='F4_flechas_y%d' % yy, Input=u, GlyphType='Arrow')
    poner(g, OrientationArray=['POINTS', 'Usec'],
             ScaleArray=['POINTS', 'Usec'],
             GlyphMode='Every Nth Point',
             Stride=4)

# ---------------------------------------------------------- 7. figura 5
lin = StreamTracer(registrationName='F5_lineas', Input=Z, SeedType='Line')
lin.Vectors = ['POINTS', 'U']
try:
    lin.SeedType.Point1 = [-9.0, -1.9, 0.8]
    lin.SeedType.Point2 = [-9.0, 1.9, 0.8]
    lin.SeedType.Resolution = 60
except Exception:
    print("   aviso: ajuste a mano los extremos de la semilla de F5_lineas")
lin.IntegrationDirection = 'FORWARD'
lin.UpdatePipeline(t)
print("")
print("F5 lineas de corriente : %d puntos" % lin.GetDataInformation().GetNumberOfPoints())

# ------------------------------------------- 8. dejar la vista en figura 1
for p in GetSources().values():
    try:
        Hide(p, vista)
    except Exception:
        pass

d = Show(lamina, vista)
ColorBy(d, ('POINTS', 'z'))
d.RescaleTransferFunctionToDataRange(True, False)
d.SetScalarBarVisibility(vista, True)

dc = Show(caso, vista)
dc.Representation = 'Surface'
dc.Opacity = 0.15

vista.UseColorPaletteForBackground = 0
vista.Background = [1.0, 1.0, 1.0]
vista.Background2 = [1.0, 1.0, 1.0]

ResetCamera()
Render()

# ---------------------------------------------------------- 9. el estado
estado = os.path.join(SALIDA, "trabajo2_%s.pvsm" % MALLA)
try:
    SaveState(estado)
    print("estado guardado      : %s" % estado)
except Exception as e:
    print("no se pudo guardar el estado: %s" % e)

print("")
print("=" * 62)
print("LISTO. Los CSV y el estado estan en:")
print(SALIDA)
print("=" * 62)
