"""Atlas daun foto (Texture2DArray RGBA) untuk assets/shaders/foliage.gdshader.

Sumber: daun foto Poly Haven `island_tree_02` (CC0; latar hitam -> alpha), diunduh ke tools/cache/textures/.
Daun disusun jadi kartu dengan numpy (tanpa render). Layer (urutan = foliage.LEAF_LAYER):
  0  ranting berdaun (pohon rindang, semak, tanaman pot): 2x2 varian 512 px
  1  pelepah kelapa: 3 lajur 340 px (ke-3 = pelepah kering)
  2  daun pisang (procedural): 2 lajur 512 px (ke-2 = sobek-sobek, tepi mengering)
  3  rumpun rumput: 4 strip 1024x256 dari helai foto Poly Haven `grass_medium_02` (CC0). Dipakai
     scripts/world/grass_field.gd (kartu rumpun, bukan mesh glb). Pangkal = sisi bawah strip.
  4  semak & bunga: 2x2 varian 512 px dari daun & bunga foto `periwinkle_plant` (tapak dara, CC0):
     pagar hidup (daun saja), tapak dara pink, tapak dara putih, soka (Ixora) merah-oranye
Kotak varian = CLUSTER/FROND/BANANA/FLOWER_RECTS di bemok/foliage.py. Warna di luar daun diisi warna daun
terdekat (push-pull) agar mipmap tidak bertepi hitam.

Output: assets/textures/foliage_albedo.png (+ .import Texture2DArray)
Jalankan: tools/blender/build.sh foliage_textures
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bemok import ROOT, foliage  # noqa: E402
from build_surface_textures import save_png, write_import  # noqa: E402  (juga menyiapkan fetch_polyhaven)

import fetch_polyhaven  # noqa: E402

OUT = ROOT / "assets" / "textures" / "foliage_albedo.png"
N = foliage.ATLAS
SEED = 77


# ------------------------------------------------------------------ util gambar
def load_rgb(path):
    """JPG -> float (h, w, 3) nilai sRGB mentah, baris atas dulu."""
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1, :, :3].copy()


def runs(mask, min_gap):
    """Rentang [a, b) bernilai True; celah lebih pendek dari min_gap digabung."""
    out = []
    for i in np.flatnonzero(mask):
        if out and i - out[-1][1] < min_gap:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return out


def grow(region, mask, steps=10**6):
    """Dilasi 4-tetangga `region` di dalam `mask` (mask=None: tanpa batas) sampai stabil / `steps` kali."""
    for _ in range(steps):
        g = region.copy()
        g[1:] |= region[:-1]
        g[:-1] |= region[1:]
        g[:, 1:] |= region[:, :-1]
        g[:, :-1] |= region[:, 1:]
        if mask is not None:
            g &= mask
        if np.array_equal(g, region):
            break
        region = g
    return region


def half(img):
    h, w = img.shape[0] // 2 * 2, img.shape[1] // 2 * 2
    img = img[:h, :w]
    return img.reshape(h // 2, 2, w // 2, 2, *img.shape[2:]).mean(axis=(1, 3))


def bleed(rgb, solid):
    """Isi warna piksel tidak-solid dengan rata-rata piksel solid terdekat (piramida push-pull)."""
    h, w = solid.shape
    n = 1 << int(math.ceil(math.log2(max(h, w))))
    c = np.zeros((n, n, 3), np.float32)
    wt = np.zeros((n, n), np.float32)
    c[:h, :w] = rgb * solid[..., None]
    wt[:h, :w] = solid
    pyr = [(c, wt)]
    while pyr[-1][1].shape[0] > 1:
        c, wt = pyr[-1]
        m = c.shape[0] // 2
        pyr.append((c.reshape(m, 2, m, 2, 3).sum(axis=(1, 3)), wt.reshape(m, 2, m, 2).sum(axis=(1, 3))))
    c, wt = pyr[-1]
    col = c / np.maximum(wt, 1e-6)[..., None]
    for c, wt in reversed(pyr[:-1]):
        up = np.repeat(np.repeat(col, 2, axis=0), 2, axis=1)
        col = np.where((wt > 0)[..., None], c / np.maximum(wt, 1e-6)[..., None], up)
    return np.where(solid[..., None], rgb, col[:h, :w])


def bilinear(img, u, v):
    """Sampel bilinear img (h, w[, c]) di kolom u / baris v (dijepit ke tepi)."""
    h, w = img.shape[:2]
    u = np.clip(u, 0, w - 1.001)
    v = np.clip(v, 0, h - 1.001)
    x0, y0 = u.astype(np.int32), v.astype(np.int32)
    fx, fy = u - x0, v - y0
    if img.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    top = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    bot = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bot * fy


def value_noise(h, w, cell, rng):
    """Noise nilai halus 0..1 (grid acak + interpolasi smoothstep)."""
    g = np.array([[rng.random() for _ in range(w // cell + 2)] for _ in range(h // cell + 2)], np.float32)
    ys, xs = np.arange(h) / cell, np.arange(w) / cell
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = ys - y0, xs - x0
    fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None, :]
    a, b = g[y0][:, x0], g[y0][:, x0 + 1]
    c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ------------------------------------------------------------------ daun sumber
def extract_leaves(src):
    """Daun lepas dari atlas sumber berlatar hitam -> sprite (warna bersih, alpha, pangkal, sudut sumbu)."""
    alpha = np.clip((src.max(axis=2) - 0.035) / 0.07, 0.0, 1.0)
    solid = alpha > 0.5
    leaves = []
    for r0, r1 in runs(solid.any(axis=1), 12):
        for c0, c1 in runs(solid[r0:r1].any(axis=0), 4):
            m = solid[r0:r1, c0:c1]
            if m.sum() < 4000:
                continue
            ys, xs = np.nonzero(m)
            k = np.argmin((ys - ys.mean()) ** 2 + (xs - xs.mean()) ** 2)
            seed = np.zeros_like(m)
            seed[ys[k], xs[k]] = True
            comp = grow(grow(seed, m), None, steps=2)          # komponen utama + tepi anti-alias
            a = alpha[r0:r1, c0:c1] * comp
            rr, cc = np.flatnonzero(a.max(axis=1) > 0.02), np.flatnonzero(a.max(axis=0) > 0.02)
            ya, yb, xa, xb = rr[0], rr[-1] + 1, cc[0], cc[-1] + 1
            a = a[ya:yb, xa:xb]
            rgb = bleed(src[r0 + ya:r0 + yb, c0 + xa:c0 + xb], a > 0.97)
            rgb, a = half(rgb), half(a)
            rgb = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
            a = np.pad(a, 1)
            ys, xs = np.nonzero(a > 0.5)
            bottom, top = ys.max(), ys.min()
            ax, tx = xs[ys >= bottom - 1].mean(), xs[ys <= top + 1].mean()
            leaves.append({"rgb": rgb, "a": a, "anchor": (ax, float(bottom)), "len": float(bottom - top),
                           "angle": math.atan2(tx - ax, bottom - top)})
    print(f"[daun] {len(leaves)} daun sumber")
    return leaves


def label(mask, min_px):
    """Komponen terhubung `mask` (berlabel di 1/4 resolusi agar cepat) -> daftar mask resolusi penuh."""
    h, w = mask.shape
    small = mask[:h // 4 * 4, :w // 4 * 4].reshape(h // 4, 4, w // 4, 4).any(axis=(1, 3))
    left, out = small.copy(), []
    while left.any():
        seed = np.zeros_like(left)
        seed.flat[np.flatnonzero(left)[0]] = True
        comp = grow(seed, left)
        left &= ~comp
        full = np.zeros_like(mask)
        full[:h // 4 * 4, :w // 4 * 4] = np.repeat(np.repeat(grow(comp, None, steps=1), 4, axis=0), 4, axis=1)
        full &= mask
        if full.sum() >= min_px:
            out.append(full)
    return out


def extract_sprites(src, min_px, upright=True):
    """Semua objek lepas di atas latar hitam -> sprite untuk Canvas.stamp.

    upright=True : pangkal = baris terbawah (helai rumput yang difoto tegak).
    upright=False: sumbu = sumbu utama (PCA), pangkal = ujung yang lebih ramping (daun bertangkai).
    Sprite juga membawa `w` (lebar rata-rata px) dan `col` (warna rata-rata) untuk memilah jenis."""
    alpha = np.clip((src.max(axis=2) - 0.035) / 0.07, 0.0, 1.0)
    out = []
    for comp in label(alpha > 0.5, min_px):
        rr, cc = np.flatnonzero(comp.any(axis=1)), np.flatnonzero(comp.any(axis=0))
        r0, r1, c0, c1 = max(rr[0] - 2, 0), rr[-1] + 3, max(cc[0] - 2, 0), cc[-1] + 3
        m = grow(comp[r0:r1, c0:c1], None, steps=2)
        a = alpha[r0:r1, c0:c1] * m
        rgb = bleed(src[r0:r1, c0:c1], a > 0.97)
        rgb, a = half(rgb), half(a)
        rgb = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
        a = np.pad(a, 1)
        ys, xs = np.nonzero(a > 0.5)
        if upright:
            bottom, top = ys.max(), ys.min()
            ax, tx = xs[ys >= bottom - 1].mean(), xs[ys <= top + 1].mean()
            anchor, tip = (ax, float(bottom)), (tx, float(top))
        else:
            pts = np.stack([xs, ys], axis=1).astype(np.float32)
            mean = pts.mean(axis=0)
            axis = np.linalg.eigh(np.cov((pts - mean).T))[1][:, -1]
            t = (pts - mean) @ axis
            lo, hi = t.min(), t.max()
            span = hi - lo
            if (t < lo + 0.25 * span).sum() > (t > hi - 0.25 * span).sum():  # pangkal = ujung ramping
                axis, t, lo, hi = -axis, -t, -hi, -lo
            anchor, tip = tuple(mean + axis * lo), tuple(mean + axis * hi)
        length = math.hypot(tip[0] - anchor[0], tip[1] - anchor[1])
        sel = a > 0.5
        out.append({"rgb": rgb, "a": a, "anchor": anchor, "len": length,
                    "angle": math.atan2(tip[0] - anchor[0], anchor[1] - tip[1]),
                    "w": float(sel.sum()) / max(length, 1.0), "col": rgb[sel].mean(axis=0)})
    return out


# ------------------------------------------------------------------ kanvas
class Canvas:
    """Kanvas warna premultiplied + alpha. Sudut: radian dari arah atas, searah jarum jam."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.p = np.zeros((h, w, 3), np.float32)
        self.a = np.zeros((h, w), np.float32)

    def _over(self, ys, xs, rgb, a):
        self.p[ys, xs] = rgb * a[..., None] + self.p[ys, xs] * (1 - a[..., None])
        self.a[ys, xs] = a + self.a[ys, xs] * (1 - a)

    def stamp(self, spr, anchor, angle, length, width_k=1.0, tint=(1.0, 1.0, 1.0)):
        """Tempel daun: pangkal di `anchor` (px), mengarah `angle`, panjang `length` px, lebar x width_k."""
        sy = length / spr["len"]
        sx = sy * width_k
        c, s = math.cos(angle), math.sin(angle)
        cs, ss = math.cos(spr["angle"]), math.sin(spr["angle"])
        sax, say = spr["anchor"]
        h, w = spr["a"].shape
        # kotak tujuan: sudut sprite -> tegak (putar -sudut sprite) -> skala -> putar ke angle
        pts = []
        for px, py in ((0, 0), (w, 0), (0, h), (w, h)):
            dx, dy = px - sax, py - say
            qx, qy = (cs * dx + ss * dy) * sx, (-ss * dx + cs * dy) * sy
            pts.append((anchor[0] + c * qx - s * qy, anchor[1] + s * qx + c * qy))
        x0 = max(0, int(min(p[0] for p in pts)) - 1)
        x1 = min(self.w, int(max(p[0] for p in pts)) + 2)
        y0 = max(0, int(min(p[1] for p in pts)) - 1)
        y1 = min(self.h, int(max(p[1] for p in pts)) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = xx - anchor[0], yy - anchor[1]
        qx, qy = (c * dx + s * dy) / sx, (-s * dx + c * dy) / sy
        u, v = sax + cs * qx - ss * qy, say + ss * qx + cs * qy
        a = bilinear(spr["a"], u, v)
        rgb = bilinear(spr["rgb"], u, v) * np.array(tint, np.float32)
        self._over(slice(y0, y1), slice(x0, x1), np.clip(rgb, 0, 1), a)

    def stroke(self, pts, widths, color):
        """Garis tebal meruncing (ranting, tulang pelepah) dengan bayangan silinder."""
        color = np.array(color, np.float32)
        for (p0, p1), (w0, w1) in zip(zip(pts, pts[1:]), zip(widths, widths[1:])):
            r = max(w0, w1) / 2 + 2
            x0, x1 = max(0, int(min(p0[0], p1[0]) - r)), min(self.w, int(max(p0[0], p1[0]) + r) + 1)
            y0, y1 = max(0, int(min(p0[1], p1[1]) - r)), min(self.h, int(max(p0[1], p1[1]) + r) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            sx, sy = p1[0] - p0[0], p1[1] - p0[1]
            t = np.clip(((xx - p0[0]) * sx + (yy - p0[1]) * sy) / max(sx * sx + sy * sy, 1e-6), 0, 1)
            dist = np.hypot(xx - (p0[0] + t * sx), yy - (p0[1] + t * sy))
            hw = (w0 + (w1 - w0) * t) / 2
            cov = np.clip(hw - dist + 0.5, 0, 1)
            light = 0.7 + 0.4 * np.sqrt(np.clip(1 - (dist / np.maximum(hw, 0.5)) ** 2, 0, 1))
            self._over(slice(y0, y1), slice(x0, x1), color * light[..., None], cov)

    def rgba(self):
        rgb = self.p / np.maximum(self.a, 1e-4)[..., None]
        rgb = bleed(rgb, self.a > 0.9)
        return np.concatenate([np.clip(rgb, 0, 1), self.a[..., None]], axis=2)


def _bezier2(p0, p1, p2, n):
    return [tuple(p0[i] * (1 - t) ** 2 + p1[i] * 2 * t * (1 - t) + p2[i] * t * t for i in range(2))
            for t in (k / (n - 1) for k in range(n))]


def _fit(anchor, angle, length, size, margin):
    """Perpendek daun agar ujungnya tetap di dalam kanvas."""
    for _ in range(12):
        tx, ty = anchor[0] + math.sin(angle) * length, anchor[1] - math.cos(angle) * length
        if margin <= tx <= size[0] - margin and margin <= ty <= size[1] - margin:
            break
        length *= 0.88
    return length


# ------------------------------------------------------------------ kartu
def cluster_card(rng, leaves, size=512):
    """Ranting berdaun (mangga/jambu): ranting dari tengah bawah, daun berselang-seling + roset di ujung."""
    cv = Canvas(size, size)
    base = (size / 2 + rng.uniform(-20, 20), size - 3.0)
    top = (size / 2 + rng.uniform(-50, 50), size * rng.uniform(0.38, 0.46))
    twig = _bezier2(base, (size / 2 + rng.uniform(-70, 70), size * 0.72), top, 12)
    plan = []
    n = rng.randint(16, 20)
    for k in range(n):
        i = min(len(twig) - 2, int((0.05 + 0.87 * k / (n - 1)) * (len(twig) - 1)))
        p, q = twig[i], twig[i + 1]
        dir_ = math.atan2(q[0] - p[0], p[1] - q[1])
        tk = i / (len(twig) - 1)
        side = 1 if k % 2 else -1
        ang = dir_ + side * math.radians(rng.uniform(50, 88) * (1 - 0.45 * tk))
        plan.append((p, ang, size * rng.uniform(0.32, 0.42) * (1 - 0.2 * tk)))
    end_dir = math.atan2(twig[-1][0] - twig[-2][0], twig[-2][1] - twig[-1][1])
    for _ in range(rng.randint(3, 5)):
        plan.append((top, end_dir + rng.uniform(-0.9, 0.9), size * rng.uniform(0.28, 0.36)))
    rng.shuffle(plan)
    cv.stroke(twig, [7 - 4.5 * k / (len(twig) - 1) for k in range(len(twig))], (0.36, 0.30, 0.22))
    for j, (p, ang, length) in enumerate(plan):
        length = _fit(p, ang, length, (size, size), 14)
        b = rng.uniform(0.62, 0.8) + 0.22 * j / len(plan)         # daun belakang lebih gelap
        tint = (b * rng.uniform(0.7, 0.84), b * rng.uniform(0.95, 1.02), b * rng.uniform(0.62, 0.78))  # hijau tua
        cv.stamp(rng.choice(leaves), p, ang, length, width_k=rng.uniform(0.9, 1.1), tint=tint)
    return cv.rgba()


def frond_card(rng, leaves, w=foliage.FROND_W, h=N, dry=False):
    """Pelepah kelapa: tulang dari bawah (pangkal) ke atas, anak daun panjang-sempit menyerong ke ujung."""
    cv = Canvas(w, h)
    bend = rng.uniform(-12, 12)
    rachis = [(w / 2 + bend * math.sin(math.pi * t), h - 2 - t * (h - 8)) for t in (k / 15 for k in range(16))]
    col_rachis = (0.50, 0.42, 0.27) if dry else (0.60, 0.60, 0.33)
    n = 74
    for i in range(n):
        t = 0.02 + 0.96 * i / (n - 1)
        x = w / 2 + bend * math.sin(math.pi * t)
        y = h - 2 - t * (h - 8)
        for side in (-1, 1):
            if rng.random() < (0.22 if dry else 0.05):
                continue
            a = math.radians(rng.uniform(46, 60) - 14 * t)
            prof = 0.35 + 0.65 * math.sin(math.pi * min(1.0, t * 1.08)) ** 0.7
            length = min((w / 2 - 6) / math.sin(a), h * 0.3) * prof * rng.uniform(0.9, 1.0)
            b = rng.uniform(0.85, 1.05)
            if dry:
                tint = (0.95 * b, 0.72 * b, 0.42 * b)
            else:
                tint = (0.92 * b, 1.04 * b, 0.68 * b)
            cv.stamp(rng.choice(leaves), (x, y), side * a, length, width_k=rng.uniform(0.15, 0.2), tint=tint)
    cv.stroke(rachis, [9 - 6.5 * k / (len(rachis) - 1) for k in range(len(rachis))], col_rachis)
    out = cv.rgba()
    if dry:  # pucat kecokelatan
        lum = out[..., :3].mean(axis=2, keepdims=True)
        out[..., :3] = lum * 0.55 + out[..., :3] * 0.45
    return out


def banana_card(rng, w=512, h=N, torn=False):
    """Daun pisang procedural: helai lonjong asimetris, tulang tengah, urat sejajar, sobek di sepanjang urat."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base_y, tip_y = h - 60.0, 12.0
    t = (base_y - yy) / (base_y - tip_y)
    tc = np.clip(t, 0, 1)
    mid = w / 2 + rng.uniform(-10, 10) * np.sin(np.pi * tc)
    dx = xx - mid
    ad = np.abs(dx)
    prof = (1 - np.abs(2 * tc - 1) ** 3.5) ** 0.45
    hw = w * 0.46 * prof * np.where(dx < 0, 1.0, 0.93) * (1 + 0.015 * np.sin(t * 23))
    blade = np.clip(hw - ad + 0.5, 0, 1) * ((t >= 0) & (t <= 1))
    petiole = np.clip(7 - ad + 0.5, 0, 1) * (t < 0)
    alpha = np.maximum(blade, petiole)

    vc = (base_y - yy) - ad * 0.27                     # koordinat urat (miring sedikit ke ujung)
    stripes_src = np.array([rng.random() for _ in range(int(h / 6) + 8)], np.float32)
    si = np.clip(vc / 6 + 2, 0, len(stripes_src) - 2)
    i0 = si.astype(int)
    stripes = stripes_src[i0] * (1 - (si - i0)) + stripes_src[i0 + 1] * (si - i0)
    big = value_noise(h, w, 96, rng)
    rel = ad / np.maximum(hw, 1)
    col = np.array((0.40, 0.58, 0.17), np.float32) * (
        (0.88 + 0.24 * big) * (0.92 + 0.12 * stripes) * (0.97 + 0.04 * np.cos(2 * np.pi * vc / 3.3))
        * (1.06 - 0.14 * rel))[..., None]
    rib = np.clip(2.5 + 6 * (1 - tc) - ad + 0.5, 0, 1)[..., None]
    col = col * (1 - rib) + np.array((0.66, 0.70, 0.36), np.float32) * rib
    col = np.where((t < 0)[..., None], np.array((0.58, 0.62, 0.32), np.float32), col)
    dry_col = np.array((0.55, 0.44, 0.22), np.float32)
    edge = np.clip(1 - (hw - ad) / (7.0 if torn else 3.0), 0, 1)[..., None] * (0.85 if torn else 0.45)
    col = col * (1 - edge) + dry_col * edge
    if torn:
        patch = np.clip((value_noise(h, w, 40, rng) - 0.6) * 6, 0, 1) * (rel > 0.5)
        col = col * (1 - patch[..., None] * 0.8) + dry_col * patch[..., None] * 0.8

    n_tears = rng.randint(24, 34) if torn else rng.randint(3, 7)
    for _ in range(n_tears):
        side = rng.choice((-1, 1))
        vk = rng.uniform(40, base_y - tip_y - 40)
        depth = rng.uniform(0.4, 0.97) if torn else rng.uniform(0.15, 0.5)
        inner = 1 - depth
        gap = 0.7 + 3.0 * np.clip((rel - inner) / depth, 0, 1)
        cut = (np.sign(dx) == side) & (np.abs(vc - vk) < gap) & (rel > inner) & (t > 0.02)
        alpha = np.where(cut, 0.0, alpha)
    cv_rgb = bleed(col, alpha > 0.9)
    return np.concatenate([np.clip(cv_rgb, 0, 1), alpha[..., None]], axis=2).astype(np.float32)


def grass_strip(rng, green, dry, w=N, h=foliage.GRASS_STRIP_H):
    """Rumpun rumput rapat selebar strip: helai foto dari sisi bawah, condong acak, belakang lebih gelap.
    Lebar helai dinormalkan (px) agar tidak ada helai gemuk dari sprite sumber yang lebar."""
    cv = Canvas(w, h)
    n = 300
    for j in range(n):
        is_dry = rng.random() < 0.04
        spr = rng.choice(dry if is_dry else green)
        x = rng.uniform(14, w - 14)
        ang = rng.gauss(0.0, 0.24)
        # 40% helai pendek: separuh bawah kartu tertutup rapat (hamparan, bukan helai lepas)
        k = rng.uniform(0.3, 0.6) if rng.random() < 0.4 else rng.uniform(0.6, 0.97)
        length = _fit((x, h - 1.0), ang, h * k, (w, h), 2)
        width_px = rng.uniform(3.2, 5.5)
        width_k = width_px / max(spr["w"] * length / spr["len"], 0.5) * rng.choice((-1, 1))
        b = (0.62 + 0.5 * j / n) * rng.uniform(0.88, 1.1)      # helai belakang lebih gelap
        if is_dry:
            tint = (1.0 * b, 0.95 * b, 0.75 * b)
        else:
            warm = rng.uniform(-0.08, 0.12)                    # sebagian kekuningan, sebagian hijau tua
            tint = ((0.66 + warm) * b, 0.98 * b, (0.36 - warm * 0.5) * b)
        cv.stamp(spr, (x, h - 1.0), ang, length, width_k=width_k, tint=tint)
    return cv.rgba()


def _recolor(spr, color, keep=0.0):
    """Sprite bunga diwarnai ulang (warna x luminansi relatif), `keep` = porsi warna asli."""
    lum = spr["rgb"].mean(axis=2, keepdims=True)
    rel = lum / max(float(lum[spr["a"] > 0.5].mean()), 1e-3)
    rgb = np.clip(rel ** 0.6 * np.array(color, np.float32), 0, 1) * (1 - keep) + spr["rgb"] * keep
    return dict(spr, rgb=rgb.astype(np.float32))


def flower_card(rng, leaves, flowers, kind, size=512):
    """Ranting semak berdaun rapat (tapak dara): 4-8 batang mengipas dari tengah bawah, daun berpasangan,
    roset di ujung. kind: "hedge" (daun saja, lebih rapat), "pink", "white", "ixora" (gugus kuntum kecil)."""
    cv = Canvas(size, size)
    hedge = kind == "hedge"
    base = (size / 2 + rng.uniform(-15, 15), size - 3.0)
    ns = rng.randint(6, 8) if hedge else rng.randint(4, 6)
    stems = []
    for i in range(ns):
        ang = (i / (ns - 1) - 0.5) * 1.6 + rng.uniform(-0.12, 0.12)
        L = size * rng.uniform(0.6, 0.8) * (1 - 0.25 * abs(ang))
        tip = (base[0] + math.sin(ang) * L, base[1] - math.cos(ang) * L)
        mid = (base[0] + math.sin(ang) * L * 0.4 + rng.uniform(-25, 25), base[1] - math.cos(ang) * L * 0.5)
        stems.append(_bezier2(base, mid, tip, 9))
    for st in stems:
        cv.stroke(st, [5 - 3 * k / (len(st) - 1) for k in range(len(st))], (0.32, 0.36, 0.2))
    plan = []
    leaf_k = (0.1, 0.15) if hedge else (0.13, 0.19)
    for st in stems:
        for k in range(2, len(st)):
            p, q = st[k - 1], st[k]
            d = math.atan2(q[0] - p[0], p[1] - q[1])
            tk = k / (len(st) - 1)
            for side in (-1, 1):
                if rng.random() < 0.12:
                    continue
                plan.append((q, d + side * math.radians(rng.uniform(35, 75)),
                             size * rng.uniform(*leaf_k) * (1 - 0.3 * tk)))
        for _ in range(rng.randint(2, 4)):
            plan.append((st[-1], d + rng.uniform(-0.7, 0.7), size * rng.uniform(*leaf_k) * 0.8))
    rng.shuffle(plan)
    for j, (p, ang, length) in enumerate(plan):
        length = _fit(p, ang, length, (size, size), 10)
        b = rng.uniform(0.5, 0.68) + 0.36 * j / len(plan)
        tint = (b * rng.uniform(0.72, 0.85), b * rng.uniform(0.92, 1.0), b * rng.uniform(0.62, 0.75))
        cv.stamp(rng.choice(leaves), p, ang, length, width_k=rng.uniform(0.85, 1.1), tint=tint)
    if hedge:
        return cv.rgba()

    def put(spr, c, diam):
        ang = rng.uniform(-math.pi, math.pi)
        c = (min(max(c[0], diam), size - diam), min(max(c[1], diam), size - diam))
        anchor = (c[0] - math.sin(ang) * diam / 2, c[1] + math.cos(ang) * diam / 2)
        cv.stamp(spr, anchor, ang, diam, width_k=rng.uniform(0.85, 1.05), tint=(rng.uniform(0.85, 1.05),) * 3)

    if kind == "ixora":  # soka: gugus bulat kuntum kecil 4 kelopak di ujung batang
        reds = [_recolor(f, (0.95, 0.26, 0.1)) for f in flowers]
        for st in stems:
            c = st[-1]
            for _ in range(rng.randint(14, 20)):
                r = size * 0.07 * math.sqrt(rng.random())
                a = rng.uniform(0, 2 * math.pi)
                put(rng.choice(reds), (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r * 0.8), size * rng.uniform(0.04, 0.055))
    else:
        cols = flowers if kind == "pink" else [_recolor(f, (0.97, 0.94, 0.95), keep=0.12) for f in flowers]
        spots = [st[-1] for st in stems] + [st[rng.randint(4, 7)] for st in stems for _ in range(2)]
        rng.shuffle(spots)
        for c in spots[:rng.randint(8, 11)]:
            jit = size * 0.04
            put(rng.choice(cols), (c[0] + rng.uniform(-jit, jit), c[1] + rng.uniform(-jit, jit)),
                size * rng.uniform(0.11, 0.15))
    return cv.rgba()


# ------------------------------------------------------------------ main
def main():
    src = load_rgb(fetch_polyhaven.fetch_model_map("island_tree_02", "leaves_diff"))
    leaves = extract_leaves(src)
    rng = random.Random(SEED)

    clusters = np.zeros((N, N, 4), np.float32)
    for k in range(4):
        iy, ix = divmod(k, 2)
        clusters[iy * 512:(iy + 1) * 512, ix * 512:(ix + 1) * 512] = cluster_card(rng, leaves)
    fronds = np.zeros((N, N, 4), np.float32)
    for k in range(3):
        fronds[:, k * foliage.FROND_W:(k + 1) * foliage.FROND_W] = frond_card(rng, leaves, dry=(k == 2))
    bananas = np.zeros((N, N, 4), np.float32)
    for k in range(2):
        bananas[:, k * 512:(k + 1) * 512] = banana_card(rng, torn=(k == 1))

    blades = [s for s in extract_sprites(load_rgb(fetch_polyhaven.fetch_model_map("grass_medium_02", "diff")), 3000)
              if s["len"] > 120]
    def is_green(s):  # helai hijau di foto pucat (g ~ r); helai kering lebih merah / terang
        return s["col"][1] >= s["col"][0] * 0.97 and s["col"].mean() < 0.6

    green = [s for s in blades if is_green(s)]
    dry = [s for s in blades if not is_green(s)] or green
    print(f"[rumput] {len(green)} helai hijau, {len(dry)} kering")
    grass = np.concatenate([grass_strip(rng, green, dry) for _ in range(N // foliage.GRASS_STRIP_H)], axis=0)

    peri = load_rgb(fetch_polyhaven.fetch_model_map("periwinkle_plant", "diff"))[:, 112:1012]  # buang pita batang
    parts = extract_sprites(peri, 2500, upright=False)
    def is_flower(s):
        return s["col"][0] > s["col"][1] * 1.25 and s["col"][2] > s["col"][1]

    flowers = [s for s in parts if is_flower(s)]
    pleaves = [s for s in parts if not is_flower(s) and s["w"] > 0.22 * s["len"]
               and s["col"][1] > s["col"][0] * 1.05]                 # tanpa ranting & daun menguning
    print(f"[bunga] {len(pleaves)} daun, {len(flowers)} bunga")
    blooms = np.zeros((N, N, 4), np.float32)
    for k, kind in enumerate(foliage.FLOWER_KINDS):
        iy, ix = divmod(k, 2)
        blooms[iy * 512:(iy + 1) * 512, ix * 512:(ix + 1) * 512] = flower_card(rng, pleaves, flowers, kind)

    layers = [clusters, fronds, bananas, grass, blooms]
    for lay in layers:  # sisa kolom tak tersentuh: warna rata-rata daun (bukan hitam) untuk mipmap
        empty = (lay[..., 3] <= 0.0) & (lay[..., :3].sum(axis=2) <= 0.0)
        lay[..., :3] = np.where(empty[..., None], lay[..., :3][~empty].mean(axis=0), lay[..., :3])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    save_png(np.concatenate(layers, axis=0), OUT)
    write_import(OUT, len(layers))
    print(f"[daun] {OUT} ({len(layers)} layer)")


if __name__ == "__main__":
    main()
