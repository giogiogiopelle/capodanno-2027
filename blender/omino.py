# L'omino del sito, costruito in Blender.
#
# Uso (dalla cartella del progetto):
#   /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python blender/omino.py
#
# Scrive:
#   models/omino.glb   il modello che carica index.html
#   blender/omino.blend   lo stesso modello, da aprire e ritoccare in Blender
#
# Le misure qui sotto sono scritte come nel sito (x a destra, y in alto, z avanti,
# in metri su un omino alto 1,8) e poi ridotte con ALTEZZA. Blender ha la z in alto:
# la conversione la fa P().
#
# Nomi che il sito cerca: corpo > busto, testa (perno sul collo),
# gamba0/gamba1 (perno sull'anca) > piede0/piede1 (perno sul ginocchio),
# braccio0/braccio1 (perno sulla spalla) > mano0/mano1 (perno sul gomito).
# 0 è il lato con la x negativa. Tutto in posa di riposo, rotazioni a zero:
# le pose (ballare, bere, camminare) le fa il sito.

import bpy, bmesh, math, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(os.path.dirname(QUI), 'models', 'omino.glb')
BLEND = os.path.join(QUI, 'omino.blend')
ANTEPRIMA = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--anteprima=')), None)

ALTEZZA = 1.5
K = ALTEZZA / 1.8
COLORE = (0.871, 0.863, 0.847)  # #dedcd8, lo stesso del sito


def P(x, y, z):
    """Dal sistema del sito (y in alto, z avanti) a quello di Blender (z in alto, -y avanti)."""
    return (x * K, -z * K, y * K)


def revolve(nome, profilo, seg=32, rx=1.0, rz=1.0, cy=0.0, avanti=None):
    """Gira un profilo [(raggio, y)] attorno all'asse verticale. rx e rz schiacciano
    la sezione, avanti(y) sposta il centro della sezione in avanti."""
    verts, anelli = [], []
    for r, y in profilo:
        dz = avanti(y) if avanti else 0.0
        if r < 1e-6:
            anelli.append([len(verts)])
            verts.append(P(0, y + cy, dz))
            continue
        anello = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            anello.append(len(verts))
            verts.append(P(r * rx * math.sin(a), y + cy, dz + r * rz * math.cos(a)))
        anelli.append(anello)
    facce = []
    for A, B in zip(anelli, anelli[1:]):
        if len(A) == 1:
            facce += [(A[0], B[(i + 1) % seg], B[i]) for i in range(seg)]
        elif len(B) == 1:
            facce += [(A[i], A[(i + 1) % seg], B[0]) for i in range(seg)]
        else:
            facce += [(A[i], A[(i + 1) % seg], B[(i + 1) % seg], B[i]) for i in range(seg)]
    me = bpy.data.meshes.new(nome + '_mesh')
    me.from_pydata(verts, [], facce)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.validate()
    me.update()
    # tutte le facce rivolte verso fuori
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


def catmull(punti, passi=4):
    """Curva morbida che passa per i punti di controllo."""
    p = [punti[0]] + punti + [punti[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for s in range(passi):
            t = s / passi
            out.append(tuple(
                0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    out.append(punti[-1])
    return [(max(0.0, r), y) for r, y in out]


def ellisse(anelli=14):
    """Profilo di una sfera di raggio 1, dal polo sotto al polo sopra."""
    return [(math.sin(math.pi * i / anelli), -math.cos(math.pi * i / anelli)) for i in range(anelli + 1)]


def capsula(lung, r_su, r_giu, anelli=6):
    """Cilindro arrotondato che scende dal perno: sfera r_su in cima, r_giu in fondo."""
    giu = [(r_giu * math.sin(math.pi / 2 * i / anelli), -lung - r_giu * math.cos(math.pi / 2 * i / anelli)) for i in range(anelli + 1)]
    su = [(r_su * math.cos(math.pi / 2 * i / anelli), r_su * math.sin(math.pi / 2 * i / anelli)) for i in range(anelli + 1)]
    return giu + su


def scala(profilo, s):
    return [(r * s, y * s) for r, y in profilo]


def oggetto(nome, dati, padre=None, perno=(0, 0, 0), mat=None):
    ob = bpy.data.objects.new(nome, dati)
    bpy.context.scene.collection.objects.link(ob)
    if padre:
        ob.parent = padre
    ob.location = P(*perno)
    if dati is not None and mat:
        dati.materials.append(mat)
    return ob


def materiale():
    m = bpy.data.materials.new('pelle')
    if m.node_tree is None:  # prima di Blender 5 i nodi vanno accesi
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF') if m.node_tree else None
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (*[c ** 2.2 for c in COLORE], 1)
        bsdf.inputs['Roughness'].default_value = 0.65
    m.diffuse_color = (*[c ** 2.2 for c in COLORE], 1)
    m.roughness = 0.65
    return m


def omino(mat, nome='corpo'):
    corpo = oggetto(nome, None)
    corpo.empty_display_size = 0.2

    # busto a uovo, paffuto, appena schiacciato davanti e dietro, con la pancia un po' in avanti
    uovo = catmull([(0, 0), (.2, .02), (.3, .15), (.345, .38), (.33, .64), (.27, .87), (.15, 1), (0, 1.03)], 4)
    oggetto('busto', revolve('busto', uovo, seg=40, rz=.92, cy=.42,
                             avanti=lambda y: .025 * math.exp(-((y - .3) / .22) ** 2)), corpo, mat=mat)

    # testa: un uovo appena più alto che largo; il perno è sul collo, così annuisce davvero
    oggetto('testa', revolve('testa', [(r * .19, y * .215) for r, y in ellisse(18)], seg=32, rz=.195 / .19, cy=.18),
            corpo, (0, 1.42, 0), mat)

    for i, s in enumerate((-1, 1)):
        # gamba dall'anca al ginocchio, piede allungato in avanti che poggia a terra
        g = oggetto('gamba%d' % i, revolve('gamba%d' % i, capsula(.36, .11, .095), seg=24), corpo, (s * .13, .55, 0), mat)
        oggetto('piede%d' % i, revolve('piede%d' % i, [(r * .112, y * .078) for r, y in ellisse(12)], seg=24,
                                       rz=.165 / .112, cy=-.112, avanti=lambda y: .035), g, (0, -.36, 0), mat)
        # braccio dalla spalla al gomito, mano a manopola, stretta verso il corpo
        b = oggetto('braccio%d' % i, revolve('braccio%d' % i, capsula(.3024, .085, .072), seg=24), corpo, (s * .3, 1.2, 0), mat)
        oggetto('mano%d' % i, revolve('mano%d' % i, [(r * .07, y * .1) for r, y in ellisse(12)], seg=24,
                                      rz=.085 / .07, cy=-.105), b, (0, -.3024, 0), mat)
    return corpo


def esporta():
    os.makedirs(os.path.dirname(GLB), exist_ok=True)
    op = bpy.ops.export_scene.gltf
    noti = {p.identifier for p in op.get_rna_type().properties}
    voglio = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, export_normals=True,
                  export_texcoord=False, export_tangents=False, export_materials='EXPORT', export_cameras=False,
                  export_lights=False, export_animations=False, export_extras=False, use_selection=False)
    op(**{k: v for k, v in voglio.items() if k in noti})


def posa(corpo, d):
    """Mette in posa una copia per l'anteprima, con le stesse rotazioni che usa il sito.
    La rotazione z del sito è attorno all'asse -y di Blender; l'ordine ZYX dà Rx·Ry come nel sito."""
    for nome, (rx, rz) in d.items():
        ob = next(o for o in corpo.children_recursive if o.name.split('.')[0] == nome)
        ob.rotation_mode = 'ZYX'
        ob.rotation_euler = (rx, -rz, 0)


def anteprima(mat, file):
    import mathutils
    sc = bpy.context.scene
    for o in [bpy.data.objects['corpo'], *bpy.data.objects['corpo'].children_recursive]:
        o.hide_render = True  # l'omino esportato resta in posa di riposo: nell'anteprima ci sono solo le copie
    pose = [
        ((-1.1, 0, 0.5), {'braccio0': (0, -.38), 'braccio1': (0, .38)}),
        ((0, 0, 0), {'braccio0': (-2.6, -.38), 'braccio1': (-2.6, .38), 'testa': (.15, 0)}),
        ((1.1, 0, -0.4), {'braccio0': (-.75, -.38), 'braccio1': (-2.5, -.25), 'testa': (-.35, 0)}),
    ]
    for i, ((x, y, ry), d) in enumerate(pose):
        c = omino(mat, 'anteprima%d' % i)
        c.location = (x, 0, 0)
        c.rotation_euler = (0, 0, ry)
        posa(c, d)
    terra = bpy.data.meshes.new('terra')
    terra.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    tm = bpy.data.materials.new('terra')
    tm.diffuse_color = (0.02, 0.022, 0.03, 1)
    if tm.node_tree is None:
        tm.use_nodes = True
    if tm.node_tree and tm.node_tree.nodes.get('Principled BSDF'):
        tm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.02, 0.022, 0.03, 1)
    terra.materials.append(tm)
    oggetto('terra', terra)

    cam = bpy.data.cameras.new('cam')
    cam.lens = 60
    co = oggetto('cam', cam)
    co.location = (0.6, -6.2, 1.9)
    co.rotation_euler = (mathutils.Vector((0, 0, 0.75)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = co
    for nome, tipo, en, col, loc in [('chiave', 'AREA', 400, (1, .78, .55), (3, -3, 4)),
                                     ('contro', 'AREA', 300, (.55, .65, 1), (-3, 3, 3)),
                                     ('riempi', 'AREA', 80, (.7, .75, 1), (-4, -4, 2))]:
        l = bpy.data.lights.new(nome, tipo)
        l.energy, l.color, l.size = en, col, 2
        lo = oggetto(nome, l)
        lo.location = loc
        lo.rotation_euler = (mathutils.Vector((0, 0, 0.8)) - mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    w = bpy.data.worlds.new('notte')
    w.color = (0.004, 0.006, 0.012)
    sc.world = w
    motori = {e.identifier for e in sc.render.bl_rna.properties['engine'].enum_items}
    sc.render.engine = next(e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'CYCLES') if e in motori)
    if sc.render.engine == 'CYCLES':
        sc.cycles.samples = 64
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sc.render.filepath = file
    bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
pelle = materiale()
omino(pelle)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
esporta()
print('omino: scritto', GLB, 'e', BLEND)
if ANTEPRIMA:
    anteprima(pelle, ANTEPRIMA)
    print('omino: anteprima', ANTEPRIMA)
