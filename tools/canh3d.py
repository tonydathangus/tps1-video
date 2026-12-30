"""Dựng ảnh nền 3D tông đen–đỏ–cam cho kiểu Điện ảnh, bằng Blender (pip install bpy).

    python tools/canh3d.py noi vi_khuan dam_dong tu_lanh [--doc] [--mau 24] [--nhap]

Ảnh ra assets/dienanh/<tên>.jpg. Mỗi cảnh là một hàm; thêm cảnh mới thì thêm hàm vào CANH.
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

RA = Path(__file__).resolve().parent.parent / "assets" / "dienanh"
DO, CAM, VANG, XANH = (1, .03, .01), (1, .22, .03), (1, .55, .15), (.08, .45, 1)


def vat_lieu(mau, sang=0.0, nham=0.4, kim=0.0, trong=0.0):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*mau, 1)
    b["Roughness"].default_value = nham
    b["Metallic"].default_value = kim
    b["Transmission Weight"].default_value = trong
    if sang:
        b["Emission Color"].default_value = (*mau, 1)
        b["Emission Strength"].default_value = sang
    return m


def vien_sang(mau, sang=3.0):
    """Thân tối, viền phát sáng: chất liệu chủ đạo của kiểu phim này."""
    m = vat_lieu(tuple(c * .25 for c in mau), nham=.2)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = .35
    mu = nt.nodes.new("ShaderNodeMath")
    mu.operation, mu.inputs[1].default_value = "MULTIPLY_ADD", sang
    mu.inputs[2].default_value = .12
    nt.links.new(lw.outputs["Facing"], mu.inputs[0])
    nt.links.new(mu.outputs[0], b.inputs["Emission Strength"])
    b.inputs["Emission Color"].default_value = (*mau, 1)
    return m


def gan(m, muot=True):
    o = bpy.context.object
    o.data.materials.append(m)
    if muot:
        bpy.ops.object.shade_smooth()
    return o


def tru(xyz, r, h, m, canh=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=canh, radius=r, depth=h, location=xyz)
    o = gan(m, False)
    bv = o.modifiers.new("b", "BEVEL")
    bv.width, bv.segments = min(r, h) * .12, 3
    return o


def hop(xyz, kt, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    o = gan(m, False)
    o.scale = kt
    return o


def den(xyz, mau, w, co=1.0, nham_toi=(0, 0, 0)):
    d = bpy.data.lights.new("d", "AREA")
    d.color, d.energy, d.size = mau, w, co
    o = bpy.data.objects.new("d", d)
    o.location = xyz
    o.rotation_euler = (Vector(nham_toi) - Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def may_quay(xyz, toi, tieu_cu=40, net=None, khau=2.0):
    c = bpy.data.cameras.new("c")
    c.lens = tieu_cu
    c.dof.use_dof = True
    c.dof.focus_distance = net or (Vector(toi) - Vector(xyz)).length
    c.dof.aperture_fstop = khau
    o = bpy.data.objects.new("c", c)
    o.location = xyz
    o.rotation_euler = (Vector(toi) - Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o


def truc_khuan(xyz, m, dai=.5, r=.16, rng=random):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=r, location=xyz)
    o = gan(m)
    for v in o.data.vertices:
        v.co.z += math.copysign(dai / 2, v.co.z)
    o.rotation_euler = [rng.uniform(0, 6.28) for _ in range(3)]
    return o


# ---------- cảnh ----------

def noi():
    """Nồi thức ăn để quên trên bếp giữa đêm."""
    kim = vat_lieu((.10, .09, .09), nham=.28, kim=1)
    ban = vat_lieu((.03, .018, .012), nham=.3)
    hop((0, 0, -.1), (14, 7, .2), ban)
    hop((0, 3, 2.5), (14, .2, 6), vat_lieu((.05, .03, .025), nham=.75))
    tru((0, 0, .62), 1.15, 1.2, kim)
    tru((0, 0, 1.24), 1.22, .09, kim)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.17, location=(0, 0, 1.22), segments=64, ring_count=32)
    gan(kim).scale = (1, 1, .28)
    tru((0, 0, 1.64), .1, .16, kim)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.19, location=(0, 0, 1.78))
    gan(vat_lieu((.02, .02, .02), nham=.25))
    for s in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(location=(s * 1.25, 0, .95), major_radius=.24, minor_radius=.055)
        gan(kim)
    hop((-2.6, 1.6, .55), (.9, .5, 1.1), vat_lieu((.03, .03, .03), nham=.3))       # đồng hồ
    hop((-2.6, 1.34, .62), (.62, .02, .34), vat_lieu(DO, 1.6))
    tru((2.4, .7, .4), .3, .8, vat_lieu((1, .9, .85), nham=.03, trong=1))
    den((-3.2, .6, 1.6), DO, 330, 1.2, (0, 0, .8))
    den((3.8, 1.8, 2.8), CAM, 170, .8, (0, 0, .8))
    den((-2.5, -4, 3.2), DO, 120, 1.5, (0, 0, .8))
    den((3, -3, 2.2), CAM, 45, .6, (0, 0, .8))
    may_quay((.5, -6.2, 2.0), (0, 0, .95), 42)


def vi_khuan():
    """Vi khuẩn phóng đại, phát sáng cam trong khối tối."""
    rng = random.Random(5)
    ms = [vien_sang(c, s) for c, s in ((CAM, 1.6), (DO, 2.2), (VANG, 1.0))]
    for k in range(150):
        p = [rng.gauss(0, 1.9), rng.uniform(-1, 9), rng.gauss(0, 1.2)]
        truc_khuan(p, rng.choice(ms), rng.uniform(.4, .75), rng=rng)
    den((-4, -3, 4), (1, .6, .4), 90, 2)
    den((4, 3, -2), DO, 200, 2)
    may_quay((0, -6, .3), (0, 0, 0), 38, net=6.2, khau=.35)


def dam_dong():
    """Cánh đồng khuẩn lạc phủ kín tới chân trời."""
    rng = random.Random(9)
    ms = [vien_sang(c, s) for c, s in ((CAM, 1.5), (DO, 2.2), (VANG, 1.0))]
    hop((0, 20, -.3), (80, 80, .2), vat_lieu((.03, .008, .006), nham=.45))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=.3)
    goc = gan(ms[0])
    luoi = []
    for m in ms:
        me = goc.data.copy()
        me.materials[0] = m
        luoi.append(me)
    for i in range(-22, 23):
        for j in range(44):
            o = bpy.data.objects.new("k", rng.choice(luoi))
            o.location = (i * .85 + rng.uniform(-.28, .28), j * .85 - 2 + rng.uniform(-.28, .28), -.1)
            s = rng.uniform(.5, 1.25)
            o.scale = (s, s, s * .7)
            bpy.context.collection.objects.link(o)
    bpy.data.objects.remove(goc)
    den((0, 34, 12), CAM, 1500, 10, (0, 5, 0))
    may_quay((0, -6, 2.6), (0, 6, 0), 32, net=8, khau=1.2)


def tu_lanh():
    """Hộp nông trên kệ tủ lạnh, ánh xanh, món ăn còn sắc ấm: đoạn tháo gỡ."""
    vo = vat_lieu((.10, .17, .26), nham=.5)
    nap = vien_sang((.05, .35, 1), .6)
    mon = vat_lieu((1, .24, .04), .4, nham=.5)
    kinh = vat_lieu((.5, .75, 1), nham=.05, trong=.95)
    hop((0, 2.4, .5), (12, .2, 8), vo)
    for z in (-.05, 2.05):
        hop((0, .4, z), (12, 3.6, .07), vien_sang((.1, .5, 1), .35))
    for z in (0, 2.1):
        for x in (-3.9, -1.3, 1.3, 3.9):
            hop((x, 0, z + .3), (2.1, 1.8, .5), kinh)
            hop((x, 0, z + .22), (1.9, 1.6, .3), mon)
            hop((x, 0, z + .6), (2.2, 1.9, .1), nap)
    den((0, .8, 5), (.55, .8, 1), 90, 4, (0, 0, 0))
    den((0, -5, 2.5), XANH, 55, 3, (0, 0, .6))
    may_quay((1.6, -7.4, 1.9), (0, 0, .55), 42, khau=1.6)


CANH = {f.__name__: f for f in (noi, vi_khuan, dam_dong, tu_lanh)}


def dung(ten: str, doc: bool, mau: int, nhap: bool = False) -> Path:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (.004, .001, .001, 1)
    CANH[ten]()
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = mau
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.render.resolution_x, s.render.resolution_y = (1080, 1920) if doc else (1920, 1080)
    s.render.resolution_percentage = 50 if nhap else 100
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 90
    out = RA / f"{ten}{'_doc' if doc else ''}.jpg"
    s.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("canh", nargs="+", choices=list(CANH))
    ap.add_argument("--doc", action="store_true", help="khung dọc 9:16")
    ap.add_argument("--mau", type=int, default=24, help="số mẫu Cycles, cao hơn thì mịn và chậm hơn")
    ap.add_argument("--nhap", action="store_true", help="bản nháp nửa cỡ, để thử bố cục nhanh")
    a = ap.parse_args()
    RA.mkdir(parents=True, exist_ok=True)
    for c in a.canh:
        print("✅", dung(c, a.doc, a.mau, a.nhap))
