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
#
# Nello stesso file ci sono anche i vestiti, figli delle parti che devono seguire:
#   pelliccia_*   cappotto lungo, collo, maniche e colbacco
#   eschimese_*   parka con bordo ricamato e orlo di pelo, cappuccio con la gorgiera di pelo,
#                 maniche con polsino, muffole col pollice, stivali (mukluk) col risvolto
#   anni80_*      pelliccia anni '80: lunga a metà polpaccio, larga, spalline, maniche a campana, collo enorme
#   giacca_*      giacca di pelliccia corta, finisce in vita: sedere e gambe scoperti
#   scarpa_*      scarpa di pelliccia alla caviglia, tipo doposci (una per piede: il sito può tenerne una sola)
#   sciarpa_*     sciarpa di pelliccia attorno al collo con un capo che scende sul petto, e cappello tondo di pelliccia
# Il sito tiene solo la tenuta di ciascun omino, ci mette i colori e il pelo vero.
# I vestiti hanno le coordinate uv (giro attorno, scorrere lungo) per le texture del sito.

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


def superficie(nome, f, nu, nv, chiusa_v=False):
    """Griglia chiusa attorno: f(a, b) dà il punto (x, y, z) del sito, a gira da 0 a 1, b scorre da 0 a 1
    (con chiusa_v torna anche b, come in una ciambella). Le uv sono (a, b), con la cucitura doppia."""
    righe = nv if chiusa_v else nv + 1
    verts = [P(*f(i / nu, j / nv)) for j in range(righe) for i in range(nu)]
    v = lambda i, j: (j % righe) * nu + i % nu
    facce, uvs = [], []
    for j in range(nv):
        for i in range(nu):
            facce.append((v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j + 1)))
            uvs.append(((i / nu, j / nv), ((i + 1) / nu, j / nv), ((i + 1) / nu, (j + 1) / nv), (i / nu, (j + 1) / nv)))
    me = bpy.data.meshes.new(nome + '_mesh')
    me.from_pydata(verts, [], facce)
    uv = me.uv_layers.new(name='UVMap')
    for poly, quad in zip(me.polygons, uvs):
        for li, c in zip(poly.loop_indices, quad):
            uv.data[li].uv = c
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    bm = bmesh.new()  # facce verso fuori: il sito fa crescere il pelo lungo le normali
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


def giro(nome, profilo, seg=32, rz=1.0, avanti=None, cx=0.0, cz=0.0):
    """Come revolve, ma con le uv: profilo [(raggio, y)] dal basso in alto."""
    n = len(profilo) - 1

    def f(a, b):
        r, y = profilo[int(round(b * n))]
        t = 2 * math.pi * a
        return (cx + r * math.sin(t), y, cz + (avanti(y) if avanti else 0.0) + r * rz * math.cos(t))
    return superficie(nome, f, seg, n)


def palla(nome, c, r, seg=24, anelli=12):
    """Ellissoide di centro c e raggi r (x, y, z)."""
    return giro(nome, [(max(.002, a) * r[0], c[1] + b * r[1]) for a, b in ellisse(anelli)], seg, r[2] / r[0], cx=c[0], cz=c[2])


def anello(nome, R, r, c=(0, 0, 0), asse='y', s1=1.0, s2=1.0, avanti=None, seg=32, segr=10):
    """Ciambella: R raggio dell'anello, r del tubo. Con asse 'y' sta in piano (orli, polsini; s2 schiaccia
    davanti e dietro), con asse 'z' guarda avanti (la gorgiera del cappuccio; s2 allunga in alto)."""
    def f(a, b):
        t, u = 2 * math.pi * a, 2 * math.pi * b
        rho, h = R + r * math.cos(u), r * math.sin(u)
        if asse == 'y':
            return (c[0] + rho * s1 * math.sin(t), c[1] + h, c[2] + (avanti(c[1]) if avanti else 0.0) + rho * s2 * math.cos(t))
        return (c[0] + rho * s1 * math.sin(t), c[1] + rho * s2 * math.cos(t), c[2] + h)
    return superficie(nome, f, seg, segr, chiusa_v=True)


def guscio(nome, c, r, apertura, seg=32, anelli=14):
    """Calotta ellissoidale attorno alla testa, aperta davanti: apertura è l'angolo dal davanti (asse z)."""
    def f(a, b):
        th, t = apertura + (math.pi - .03 - apertura) * b, 2 * math.pi * a
        return (c[0] + r[0] * math.sin(th) * math.sin(t), c[1] + r[1] * math.sin(th) * math.cos(t), c[2] + r[2] * math.cos(th))
    return superficie(nome, f, seg, anelli)


def tubo(nome, punti, rx, rz, seg=14, passi=6):
    """Tubo schiacciato lungo una linea di punti (x, y, z) che scende: rx di larghezza, rz di spessore.
    In fondo si chiude arrotondato."""
    n = len(punti) - 1

    def f(a, b):
        k = min(n - 1e-9, b * n)
        i, t = int(k), k - int(k)
        x, y, z = [punti[i][j] + (punti[i + 1][j] - punti[i][j]) * t for j in range(3)]
        chiudi = math.sqrt(max(0.0, 1 - ((b - .88) / .12) ** 2)) if b > .88 else 1.0
        u = 2 * math.pi * a
        return (x + rx * chiudi * math.sin(u), y, z + rz * chiudi * math.cos(u))
    return superficie(nome, f, seg, n * passi)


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


def tinta(nome, colore, ruvido=0.65):
    """Materiale semplice; colore in sRGB (0..1 o '#rrggbb')."""
    if isinstance(colore, str):
        colore = tuple(int(colore[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = (*[c ** 2.2 for c in colore], 1)
    m = bpy.data.materials.new(nome)
    if m.node_tree is None:  # prima di Blender 5 i nodi vanno accesi
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF') if m.node_tree else None
    if bsdf:
        bsdf.inputs['Base Color'].default_value = lin
        bsdf.inputs['Roughness'].default_value = ruvido
    m.diffuse_color = lin
    m.roughness = ruvido
    return m


def materiali():
    """I colori qui servono a Blender e all'anteprima: nel sito ogni omino ha i suoi."""
    return {'pelle': tinta('pelle', COLORE), 'pelliccia': tinta('pelliccia', '#4a2c1a', 1),
            'caribu': tinta('caribu', '#a27a52', .9), 'bordo': tinta('bordo', '#2b1d14', .8),
            'foca': tinta('foca', '#4b3a2c', .7), 'pelo': tinta('pelo', '#cfc6b6', 1),
            'pelliccia80': tinta('pelliccia80', '#b5652a', 1)}


TENUTE = ('pelliccia', 'eschimese', 'anni80', 'giacca', 'scarpa', 'sciarpa')
PANCIA = lambda y: .03 * math.exp(-((y - .72) / .25) ** 2)  # come la pancia del busto, appena più larga
# manica dalla punta (sopra il gomito) alla spalla, chiusa da una cupola centrata sul perno:
# così quando il braccio gira la spalla resta coperta
MANICA = [(.1, -.3), (.104, -.22), (.112, -.12), (.12, -.04), (.122, 0)] + \
         [(.122 * math.cos(math.radians(g)), .122 * math.sin(math.radians(g))) for g in range(15, 90, 15)] + [(.004, .122)]
# manica anni '80: a campana, copre metà mano; la cupola grande sulla spalla fa da spallina
MANICA80 = [(.138, -.37), (.14, -.3), (.142, -.2), (.142, -.1), (.15, 0)] + \
           [(.15 * math.cos(math.radians(g)), .15 * math.sin(math.radians(g))) for g in range(15, 90, 15)] + [(.004, .15)]


def omino(M, nome='corpo', tenute=TENUTE, colbacco=True):
    mat = M['pelle']
    corpo = oggetto(nome, None)
    corpo.empty_display_size = 0.2
    p = {'corpo': corpo}

    # busto a uovo, paffuto, appena schiacciato davanti e dietro, con la pancia un po' in avanti
    uovo = catmull([(0, 0), (.2, .02), (.3, .15), (.345, .38), (.33, .64), (.27, .87), (.15, 1), (0, 1.03)], 4)
    oggetto('busto', revolve('busto', uovo, seg=40, rz=.92, cy=.42,
                             avanti=lambda y: .025 * math.exp(-((y - .3) / .22) ** 2)), corpo, mat=mat)

    # testa: un uovo appena più alto che largo; il perno è sul collo, così annuisce davvero
    p['testa'] = oggetto('testa', revolve('testa', [(r * .19, y * .215) for r, y in ellisse(18)], seg=32, rz=.195 / .19, cy=.18),
                         corpo, (0, 1.42, 0), mat)

    for i, s in enumerate((-1, 1)):
        # gamba dall'anca al ginocchio, piede allungato in avanti che poggia a terra
        g = p['gamba%d' % i] = oggetto('gamba%d' % i, revolve('gamba%d' % i, capsula(.36, .11, .095), seg=24), corpo, (s * .13, .55, 0), mat)
        p['piede%d' % i] = oggetto('piede%d' % i, revolve('piede%d' % i, [(r * .112, y * .078) for r, y in ellisse(12)], seg=24,
                                                          rz=.165 / .112, cy=-.112, avanti=lambda y: .035), g, (0, -.36, 0), mat)
        # braccio dalla spalla al gomito, mano a manopola, stretta verso il corpo
        b = p['braccio%d' % i] = oggetto('braccio%d' % i, revolve('braccio%d' % i, capsula(.3024, .085, .072), seg=24), corpo, (s * .3, 1.2, 0), mat)
        p['mano%d' % i] = oggetto('mano%d' % i, revolve('mano%d' % i, [(r * .07, y * .1) for r, y in ellisse(12)], seg=24,
                                                        rz=.085 / .07, cy=-.105), b, (0, -.3024, 0), mat)
    vestiti(p, M, tenute, colbacco)
    return corpo


def vestiti(p, M, tenute, colbacco):
    """I vestiti sono figli delle parti che devono seguire: le pose del sito li muovono con l'omino."""
    corpo, testa = p['corpo'], p['testa']
    if 'pelliccia' in tenute:
        # cappotto lungo fin sotto il sedere, un po' svasato in fondo, chiuso sotto il collo di pelliccia
        cappotto = catmull([(.375, .3), (.372, .4), (.38, .56), (.39, .78), (.38, 1.0), (.345, 1.18), (.3, 1.3), (.235, 1.39), (.185, 1.43)], 3)
        oggetto('pelliccia_cappotto', giro('pelliccia_cappotto', cappotto, seg=36, rz=.92, avanti=PANCIA), corpo, mat=M['pelliccia'])
        oggetto('pelliccia_collo', anello('pelliccia_collo', .2, .08, (0, 1.41, 0), s2=.95), corpo, mat=M['pelliccia'])
        for i in (0, 1):
            oggetto('pelliccia_manica%d' % i, giro('pelliccia_manica%d' % i, MANICA, seg=20), p['braccio%d' % i], mat=M['pelliccia'])
        if colbacco:  # colbacco alto da cosacco, poggiato sulla testa
            cb = catmull([(.17, .25), (.2, .255), (.21, .3), (.21, .42), (.19, .465), (.1, .48), (.004, .482)], 3)
            oggetto('pelliccia_colbacco', giro('pelliccia_colbacco', cb, seg=28, rz=1.03), testa, mat=M['pelliccia'])

    if 'eschimese' in tenute:
        # parka a metà coscia, con una fascia ricamata e l'orlo di pelo
        parka = catmull([(.385, .33), (.38, .42), (.385, .58), (.395, .78), (.385, 1.0), (.35, 1.18), (.305, 1.3), (.24, 1.39), (.19, 1.44)], 3)
        oggetto('eschimese_parka', giro('eschimese_parka', parka, seg=36, rz=.92, avanti=PANCIA), corpo, mat=M['caribu'])
        oggetto('eschimese_bordo', giro('eschimese_bordo', [(.39, .375), (.396, .39), (.397, .43), (.392, .445)], seg=36, rz=.92, avanti=PANCIA),
                corpo, mat=M['bordo'])
        oggetto('eschimese_orlo', anello('eschimese_orlo', .385, .035, (0, .335, 0), s2=.92, avanti=PANCIA, segr=8), corpo, mat=M['pelo'])
        # cappuccio attorno alla testa, aperto davanti, con la gorgiera di pelo attorno al viso
        oggetto('eschimese_cappuccio', guscio('eschimese_cappuccio', (0, .17, -.015), (.255, .275, .265), math.radians(50)), testa, mat=M['caribu'])
        oggetto('eschimese_gorgiera', anello('eschimese_gorgiera', .2, .065, (0, .17, .16), asse='z', s2=1.08), testa, mat=M['pelo'])
        for i, s in enumerate((-1, 1)):
            b, m, g, pd = p['braccio%d' % i], p['mano%d' % i], p['gamba%d' % i], p['piede%d' % i]
            oggetto('eschimese_manica%d' % i, giro('eschimese_manica%d' % i, MANICA, seg=20), b, mat=M['caribu'])
            oggetto('eschimese_polsino%d' % i, anello('eschimese_polsino%d' % i, .1, .035, (0, -.29, 0), seg=20, segr=8), b, mat=M['pelo'])
            # muffola più grande della mano, col pollice in avanti verso il corpo
            oggetto('eschimese_muffola%d' % i, palla('eschimese_muffola%d' % i, (0, -.11, 0), (.088, .118, .1)), m, mat=M['foca'])
            oggetto('eschimese_pollice%d' % i, palla('eschimese_pollice%d' % i, (-s * .03, -.075, .075), (.034, .05, .034), 12, 8), m, mat=M['foca'])
            # mukluk: gambale fino a sotto il parka col risvolto di pelo, e la scarpa morbida sopra il piede
            oggetto('eschimese_stivale%d' % i, giro('eschimese_stivale%d' % i, [(.118, -.45), (.122, -.36), (.127, -.24), (.132, -.12), (.133, -.1)], seg=22),
                    g, mat=M['foca'])
            oggetto('eschimese_risvolto%d' % i, anello('eschimese_risvolto%d' % i, .133, .035, (0, -.1, 0), seg=22, segr=8), g, mat=M['pelo'])
            oggetto('eschimese_piede%d' % i, palla('eschimese_piede%d' % i, (0, -.1, .045), (.135, .1, .19)), pd, mat=M['foca'])

    if 'anni80' in tenute:
        # pelliccia anni '80: dritta e larga dalle spalle fino a metà polpaccio, appena svasata in fondo
        cappotto = catmull([(.45, .17), (.44, .3), (.43, .5), (.43, .75), (.43, .95), (.43, 1.1), (.41, 1.22), (.36, 1.32), (.27, 1.4), (.2, 1.44)], 3)
        oggetto('anni80_cappotto', giro('anni80_cappotto', cappotto, seg=40, rz=.92, avanti=PANCIA), corpo, mat=M['pelliccia80'])
        oggetto('anni80_collo', anello('anni80_collo', .22, .11, (0, 1.39, 0), s2=.95, segr=12), corpo, mat=M['pelliccia80'])
        for i in (0, 1):
            oggetto('anni80_manica%d' % i, giro('anni80_manica%d' % i, MANICA80, seg=22), p['braccio%d' % i], mat=M['pelliccia80'])

    if 'giacca' in tenute:
        # giacca corta: segue il busto dalla vita in su, collo piccolo, maniche intere
        giacca = catmull([(.37, .72), (.385, .82), (.38, 1.0), (.345, 1.18), (.3, 1.3), (.235, 1.39), (.185, 1.43)], 3)
        oggetto('giacca_busto', giro('giacca_busto', giacca, seg=36, rz=.92, avanti=PANCIA), corpo, mat=M['pelliccia'])
        oggetto('giacca_collo', anello('giacca_collo', .19, .065, (0, 1.41, 0), s2=.95), corpo, mat=M['pelliccia'])
        for i in (0, 1):
            oggetto('giacca_manica%d' % i, giro('giacca_manica%d' % i, MANICA, seg=20), p['braccio%d' % i], mat=M['pelliccia'])

    if 'sciarpa' in tenute:
        # sciarpa: un giro attorno al collo e un capo che scende sul petto, appena staccato dalla pancia
        oggetto('sciarpa_collo', anello('sciarpa_collo', .175, .06, (0, 1.4, 0), s2=.95), corpo, mat=M['pelliccia'])
        oggetto('sciarpa_coda', tubo('sciarpa_coda', [(-.09, 1.39, .2), (-.1, 1.25, .305), (-.11, 1.1, .33), (-.11, .95, .355), (-.1, .82, .37)], .065, .025),
                corpo, mat=M['pelliccia'])
        # cappello tondo: un rotolo morbido attorno alla testa e una cupola sopra
        cp = catmull([(.165, .25), (.205, .27), (.215, .31), (.2, .35), (.175, .38), (.13, .43), (.06, .455), (.004, .46)], 3)
        oggetto('sciarpa_cappello', giro('sciarpa_cappello', cp, seg=28, rz=1.03), testa, mat=M['pelliccia'])

    if 'scarpa' in tenute:
        # gambaletto attorno alla caviglia (figlio della gamba) e scarpa tonda sopra il piede (figlia del piede)
        for i in (0, 1):
            oggetto('scarpa_gambale%d' % i, giro('scarpa_gambale%d' % i, [(.12, -.46), (.125, -.38), (.13, -.3), (.132, -.27)], seg=22),
                    p['gamba%d' % i], mat=M['pelo'])
            oggetto('scarpa_piede%d' % i, palla('scarpa_piede%d' % i, (0, -.1, .045), (.14, .105, .2)), p['piede%d' % i], mat=M['pelo'])


def esporta():
    os.makedirs(os.path.dirname(GLB), exist_ok=True)
    op = bpy.ops.export_scene.gltf
    noti = {p.identifier for p in op.get_rna_type().properties}
    voglio = dict(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, export_normals=True,
                  export_texcoord=True, export_tangents=False, export_materials='EXPORT', export_cameras=False,
                  export_lights=False, export_animations=False, export_extras=False, use_selection=False)
    op(**{k: v for k, v in voglio.items() if k in noti})


def posa(corpo, d):
    """Mette in posa una copia per l'anteprima, con le stesse rotazioni che usa il sito.
    La rotazione z del sito è attorno all'asse -y di Blender; l'ordine ZYX dà Rx·Ry come nel sito."""
    for nome, (rx, rz) in d.items():
        ob = next(o for o in corpo.children_recursive if o.name.split('.')[0] == nome)
        ob.rotation_mode = 'ZYX'
        ob.rotation_euler = (rx, -rz, 0)


def anteprima(M, file):
    import mathutils
    sc = bpy.context.scene
    for o in [bpy.data.objects['corpo'], *bpy.data.objects['corpo'].children_recursive]:
        o.hide_render = True  # l'omino esportato resta in posa di riposo: nell'anteprima ci sono solo le copie
    pose = [
        ((-1.65, 0, 0.5), ('giacca',), {'braccio0': (0, -.38), 'braccio1': (0, .38)}),
        ((-.55, 0, 0.2), ('sciarpa',), {'braccio0': (0, -.38), 'braccio1': (0, .38), 'gamba0': (.4, 0), 'gamba1': (-.4, 0)}),
        ((.55, 0, -0.2), ('anni80',), {'braccio0': (-2.6, -.38), 'braccio1': (-2.6, .38), 'testa': (.15, 0)}),
        ((1.65, 0, -0.5), ('eschimese',), {'braccio0': (-.75, -.38), 'braccio1': (-2.5, -.25), 'testa': (-.35, 0),
                                           'gamba0': (.4, 0), 'gamba1': (-.4, 0)}),
    ]
    for i, ((x, y, ry), tenute, d) in enumerate(pose):
        c = omino(M, 'anteprima%d' % i, tenute, colbacco=i == 0)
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
    cam.lens = 45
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
M = materiali()
omino(M)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
esporta()
print('omino: scritto', GLB, 'e', BLEND)
if ANTEPRIMA:
    anteprima(M, ANTEPRIMA)
    print('omino: anteprima', ANTEPRIMA)
