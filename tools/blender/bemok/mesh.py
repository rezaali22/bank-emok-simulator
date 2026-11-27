"""MeshBuilder: kumpulkan banyak primitif ke satu mesh.

Tiap primitif punya:
- color : nama warna palet (UV diarahkan ke sel palet)
- group : nama vertex group / tulang (rigid skinning), opsional
- smooth: shading halus atau flat
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import palette


def _vec(v):
    return Vector(v) if not isinstance(v, Vector) else v


BEVEL_ANGLE = math.radians(35)  # tepi dengan sudut antar-face > ini yang di-bevel
GLASS_SLOT = 1  # slot material kaca jendela (slot 0 = palet)


def glass_material():
    """Material Blender M_Glass (diganti assets/materials/m_glass.tres saat import Godot)."""
    mat = bpy.data.materials.get("M_Glass") or bpy.data.materials.new("M_Glass")
    mat.diffuse_color = (0.12, 0.16, 0.19, 1.0)
    return mat


class MeshBuilder:
    def __init__(self, bevel=0.0, bevel_segments=2, swatch=None):
        """bevel: lebar bevel tepi (m) untuk box/silinder/slab. 0 = tepi tajam.

        Bevel dipasang sebagai modifier (diterapkan saat export) dengan *harden normals*:
        face datar tetap datar, tepinya membulat dan menangkap cahaya.
        Lebar per primitif dibatasi 30% sisi terpendeknya (benda tipis tidak rusak).

        swatch: fn(color) -> (u, v, slot) untuk aset dengan atlas warna & material sendiri (mis. motor).
        None = palet global, slot 0.
        """
        self.swatch = swatch
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.verify()
        self.deform = self.bm.verts.layers.deform.verify()
        self.groups = []  # urutan index vertex group
        self.bevel = bevel
        self.bevel_segments = bevel_segments
        self._bw = self.bm.edges.layers.float.new("bevel_weight_edge") if bevel > 0 else None
        self._beveled = False
        self._glass = False

    def mark_bevel(self, faces, width=None, angle=BEVEL_ANGLE):
        """Tandai tepi tajam di antara `faces` untuk di-bevel (lebar default self.bevel)."""
        if self._bw is None or not faces:
            return faces
        faces = set(faces)
        for f in faces:
            f.normal_update()
        edges = {e for f in faces for e in f.edges}
        shortest = min(e.calc_length() for e in edges)
        w = min(width or self.bevel, 0.3 * shortest)
        if w < 0.012:  # benda < 4 cm (jeruji, kabel): tidak perlu, hemat vertex
            return faces
        weight = min(1.0, w / self.bevel)
        for e in edges:
            lf = [f for f in e.link_faces if f in faces]
            if len(lf) == 2 and lf[0].normal.angle(lf[1].normal, 0.0) > angle:
                e[self._bw] = weight
                self._beveled = True
        for f in faces:  # harden normals butuh shading smooth; face datar tetap datar
            f.smooth = True
        return faces

    # ------------------------------------------------------------------ util
    def _group_index(self, name):
        if name is None:
            return None
        if name not in self.groups:
            self.groups.append(name)
        return self.groups.index(name)

    def _finish(self, verts, color, group, smooth):
        verts = list(verts)
        faces = set()
        for v in verts:
            faces.update(v.link_faces)
        if self.swatch:
            u, v_, slot = self.swatch(color)
        else:
            (u, v_), slot = palette.uv(color), 0
        for f in faces:
            f.smooth = smooth
            if slot:
                f.material_index = slot
            for loop in f.loops:
                loop[self.uv_layer].uv = (u, v_)
        gi = self._group_index(group)
        if gi is not None:
            for v in verts:
                v[self.deform][gi] = 1.0
        return faces

    # ------------------------------------------------------------ primitives
    def box(self, center, size, color, group=None, rot=(0, 0, 0), smooth=False, bevel=True):
        """Kotak. size = (x, y, z) penuh, rot = euler derajat."""
        m = (Matrix.Translation(_vec(center))
             @ _euler(rot)
             @ Matrix.Diagonal((*size, 1.0)))
        ret = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        faces = self._finish(ret["verts"], color, group, smooth)
        return self.mark_bevel(faces) if bevel else faces

    def box_minmax(self, mn, mx, color, group=None):
        mn, mx = _vec(mn), _vec(mx)
        return self.box((mn + mx) / 2, tuple(mx - mn), color, group)

    def sphere(self, center, radius, color, group=None, segments=12, rings=8,
               smooth=True, rot=(0, 0, 0)):
        """Bola / ellipsoid. radius bisa float atau (rx, ry, rz)."""
        if isinstance(radius, (int, float)):
            radius = (radius, radius, radius)
        m = (Matrix.Translation(_vec(center)) @ _euler(rot)
             @ Matrix.Diagonal((*radius, 1.0)))
        ret = bmesh.ops.create_uvsphere(self.bm, u_segments=segments, v_segments=rings,
                                        radius=1.0, matrix=m)
        return self._finish(ret["verts"], color, group, smooth)

    def cylinder(self, center, radius, depth, color, group=None, segments=12,
                 radius_top=None, rot=(0, 0, 0), smooth=False, caps=True):
        """Silinder / kerucut berdiri di sumbu Z (center = tengah)."""
        r2 = radius if radius_top is None else radius_top
        m = Matrix.Translation(_vec(center)) @ _euler(rot)
        ret = bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=segments,
                                    radius1=radius, radius2=r2, depth=depth, matrix=m)
        faces = self._finish(ret["verts"], color, group, smooth)
        if caps and self._bw is not None and segments >= 8:
            # silinder ber-bevel: sisi halus, tepi tutup membulat (harden normals menjaga tutup datar)
            return self.mark_bevel(faces, angle=math.radians(60))
        if caps and smooth:
            for f in faces:  # tutup tetap flat
                if abs(f.normal.z) > 0.99:
                    f.smooth = False
        return faces

    def loft(self, rings, color, group=None, segments=12, cap_bottom=True, cap_top=True,
             smooth=True, group_fn=None):
        """Loft vertikal dari daftar ring (z, rx, ry[, y_off[, x_off]]), urut dari bawah.

        group_fn(z) -> nama group, untuk rigid skin per ketinggian (mis. torso).
        """
        all_verts, ring_verts = [], []
        for ring in rings:
            z, rx, ry = ring[0], ring[1], ring[2]
            yo = ring[3] if len(ring) > 3 else 0.0
            xo = ring[4] if len(ring) > 4 else 0.0
            vs = []
            for i in range(segments):
                a = 2 * math.pi * i / segments - math.pi / 2  # vertex pertama di depan (-Y)
                vs.append(self.bm.verts.new((xo + rx * math.cos(a), yo + ry * math.sin(a), z)))
            ring_verts.append(vs)
            all_verts += vs
        for a, b in zip(ring_verts, ring_verts[1:]):
            for i in range(segments):
                j = (i + 1) % segments
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        flat = []
        if cap_bottom:
            flat.append(self.bm.faces.new(list(reversed(ring_verts[0]))))
        if cap_top:
            flat.append(self.bm.faces.new(ring_verts[-1]))
        faces = self._finish(all_verts, color, None if group_fn else group, smooth)
        for f in flat:
            f.smooth = False
        if group_fn:
            for v in all_verts:
                v[self.deform][self._group_index(group_fn(v.co.z))] = 1.0
        return faces

    def limb(self, p0, p1, r0, r1, color, group=None, segments=10, smooth=True, caps=True):
        """Silinder meruncing dari p0 ke p1 (lengan, kaki, tali)."""
        p0, p1 = _vec(p0), _vec(p1)
        d = p1 - p0
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        m = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
        ret = bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=segments,
                                    radius1=r0, radius2=r1, depth=d.length, matrix=m)
        return self._finish(ret["verts"], color, group, smooth)

    def poly(self, verts, faces, color, group=None, smooth=False, bevel=False):
        """Mesh bebas. faces = list index vertex, urutan CCW dilihat dari luar (normal keluar)."""
        bv = [self.bm.verts.new(_vec(v)) for v in verts]
        new = [self.bm.faces.new([bv[i] for i in f]) for f in faces]
        self._finish(bv, color, group, smooth)
        return self.mark_bevel(new) if bevel else set(new)

    def glass(self, verts):
        """Kaca jendela: quad datar (kiri-bawah, kanan-bawah, kanan-atas, kiri-atas; CCW dilihat dari luar)
        di slot material GLASS_SLOT (M_Glass -> assets/shaders/window_glass.gdshader). UV = posisi lokal
        0..1 di bidang kaca (bukan palet): shader menggambar pantulan + ruangan di baliknya."""
        bv = [self.bm.verts.new(_vec(v)) for v in verts]
        f = self.bm.faces.new(bv)
        f.material_index = GLASS_SLOT
        for loop, st in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[self.uv_layer].uv = st
        self._glass = True
        return {f}

    def text(self, body, center, size, color, rot=(90, 0, 0), extrude=0.015):
        """Teks 3D (font bawaan Blender). Default menghadap -Y; rot seperti box()."""
        cu = bpy.data.curves.new("_txt", "FONT")
        cu.body = body
        cu.size = size
        cu.extrude = extrude
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        ob = bpy.data.objects.new("_txt", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(Matrix.Translation(_vec(center)) @ _euler(rot))
        # buang UV bawaan teks: kalau tidak, bmesh mendapat UV layer kedua dan UV palet jadi kacau
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        n0 = len(self.bm.verts)
        self.bm.from_mesh(me)
        self.uv_layer = self.bm.loops.layers.uv.verify()
        self.deform = self.bm.verts.layers.deform.verify()
        self.bm.verts.ensure_lookup_table()
        new = [self.bm.verts[i] for i in range(n0, len(self.bm.verts))]
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        bpy.data.meshes.remove(me)
        return self._finish(new, color, None, False)

    @property
    def vert_count(self):
        return len(self.bm.verts)

    def delete_faces(self, faces, predicate):
        """Hapus face (dari hasil primitif) yang memenuhi predicate(face_center)."""
        kill = [f for f in faces if predicate(f.calc_center_median())]
        bmesh.ops.delete(self.bm, geom=kill, context="FACES")

    # ---------------------------------------------------------------- output
    def to_object(self, name, material, collection=None, origin=None):
        """origin: titik pivot objek (koordinat dunia). Default (0,0,0).
        material: satu material (slot 0) atau list material per slot (untuk builder ber-swatch)."""
        if origin is not None:
            bmesh.ops.translate(self.bm, vec=-_vec(origin), verts=self.bm.verts)
        self.bm.normal_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        obj = bpy.data.objects.new(name, me)
        (collection or bpy.context.scene.collection).objects.link(obj)
        if self._beveled:
            m = obj.modifiers.new("Bevel", "BEVEL")
            m.limit_method = "WEIGHT"
            m.width = self.bevel
            m.segments = self.bevel_segments
            m.harden_normals = True
            m.use_clamp_overlap = True
            m.miter_outer = "MITER_ARC"
        for g in self.groups:
            obj.vertex_groups.new(name=g)
        for m in (material if isinstance(material, (list, tuple)) else (material,)):
            me.materials.append(m)
        if self._glass:
            assert len(me.materials) == GLASS_SLOT, "kaca butuh slot 1 bebas"
            me.materials.append(glass_material())
        if origin is not None:
            obj.location = _vec(origin)
        return obj


def _euler(rot):
    from mathutils import Euler
    return Euler(tuple(math.radians(a) for a in rot), "XYZ").to_matrix().to_4x4()
