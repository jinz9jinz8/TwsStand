# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "gmsh==4.15.2", "scikit-fem==12.0.2", "cvxopt==1.3.3",
#   "numpy==2.5.5", "scipy==1.18.1", "matplotlib==3.10.8",
# ]
# ///
"""四隅M2ナット式のケース・ケーブル挿抜の比較計算。python build.py 後に uv run strength.py。"""
import argparse
from pathlib import Path

from build_paths import ANALYSIS, ASSEMBLY
from dimensions import (LOWER_Z, SHELF_Z, SOCKET_Z, SCREW_X, SCREW_YS,
                        SLOT_Z, NUT_FLATS, LID_INNER_Y)
from skfem import BilinearForm

import gmsh
import numpy as np
from cvxopt import cholmod, matrix, spmatrix
from skfem import Basis, ElementTetP2, ElementVector, FacetBasis, MeshTet, asm
from skfem.helpers import sym_grad
from skfem.models.elasticity import lame_parameters, linear_elasticity, linear_stress


def discretize(path, size, *, half=False):
    """STEPの曲面を三角形で近似し、変位に二次四面体要素を用いる。"""
    gmsh.initialize([])
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("General.NumThreads", 1)
        gmsh.option.setNumber("Mesh.MeshSizeMax", size)
        # 小さな外周Rの細分を本体内部まで伝播させない。
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        gmsh.option.setNumber("Mesh.MeshSizeMin", min(.48, size))
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 20)
        model = gmsh.model
        solids = model.occ.importShapes(str(path))
        if half:
            box = model.occ.addBox(0, -50, -10, 50, 100, 60)
            volumes, _ = model.occ.intersect(solids, [(3, box)])
            if len(volumes) != 1:
                raise ValueError("X正側の半モデルが単一ソリッドではありません")
        model.occ.synchronize()
        # 前縁の荷重面は幅0.8 mm。周囲だけ細分化する。
        if path.stem == "Cover":
            field = model.mesh.field
            box = field.add("Box")
            for key, value in dict(XMin=-1, XMax=1, YMin=5.5, YMax=6.5,
                                   ZMin=22, ZMax=24, VIn=size/8, VOut=size,
                                   Thickness=1.5).items():
                field.setNumber(box, key, value)
            field.setAsBackgroundMesh(box)
            gmsh.option.setNumber("Mesh.MeshSizeMin", min(.48, size/8))
        model.mesh.generate(3)
        tags, xyz, _ = model.mesh.getNodes()
        lookup = np.empty(tags.max() + 1, dtype=int)
        lookup[tags] = np.arange(len(tags))
        tet = lookup[model.mesh.getElementsByType(4)[1]].reshape(-1, 4)
        mesh = MeshTet(xyz.reshape(-1, 3).T.copy(), tet.T.copy())
    finally:
        gmsh.finalize()
    return mesh



def surface(basis, condition):
    mesh = basis.mesh
    faces = mesh.boundary_facets()
    xyz = mesh.p[:, mesh.facets[:, faces]]
    chosen = faces[np.all(condition(*xyz), axis=0)]
    if not chosen.size:
        raise ValueError("対象面を検出できません")
    return chosen


def shell_load(basis, case, force):
    # 左右側壁を手で挟む部分を完全固定した近似。
    sides = surface(basis, lambda x,y,z: np.isclose(abs(x), 10))
    fixed = basis.get_dofs(facets=sides).all()
    x, y, z = basis.doflocs[:, fixed]
    fixed = fixed[(abs(y) <= 8) & (z >= 6) & (z <= 18)]
    assert fixed.size and np.any(x < 0) and np.any(x > 0)
    return distributed_load(basis, case, force, fixed, -6.6)


def m2_support(basis, cover):
    """半モデルの対称面はXのみ拘束。座面または机との接地面は完全固定。"""
    symmetry = surface(basis, lambda x, y, z: np.isclose(x, 0))
    fixed = basis.get_dofs(facets=symmetry).all(["u^1"])
    if not cover:
        desk = surface(basis, lambda x, y, z: np.isclose(z, LOWER_Z))
        return np.union1d(fixed, basis.get_dofs(facets=desk).all())

    floor = surface(basis, lambda x, y, z: np.isclose(z, SLOT_Z))
    # 正六角形はX方向が二面幅。重心が座面内の三角形を面単位で固定する。
    x, y, _ = basis.mesh.p[:, basis.mesh.facets[:, floor]].mean(axis=1)
    dx = abs(x - SCREW_X)
    for cy in SCREW_YS:
        seat = floor[(dx <= NUT_FLATS/2 + 1e-6) &
                    (dx + np.sqrt(3)*abs(y-cy) <= NUT_FLATS + 1e-6)]
        if not seat.size:
            raise ValueError(f"ナット座面がありません Y={cy}")
        fixed = np.union1d(fixed, basis.get_dofs(facets=seat).all())
    return fixed


def distributed_load(basis, case, force, fixed, wall):
    if case == "case-in":
        faces = surface(basis, lambda x,y,z: np.isclose(x*x+(z-56)**2, 1600))
        axis, sign = 2, -1
    elif case == "case-out":
        faces = surface(basis, lambda x,y,z: np.isclose(x*x+(z+17.7)**2, 1600))
        axis, sign = 2, 1
    elif case == "cable-in":
        faces = surface(basis, lambda x,y,z: np.isclose(y, wall))
        axis, sign = 1, -1
    else:
        # 前側の開口の直線部。台座幅4.8、角R2なので平坦部は0.8。
        faces = surface(basis, lambda x,y,z: np.isclose(y, 5.7) & (z > 22))
        axis, sign = 1, 1
    fb = FacetBasis(basis.mesh, basis.elem, facets=faces, intorder=6)
    x, y, z = fb.global_coordinates()
    if case in ("case-in", "case-out"):
        mask = (abs(x) <= 5.28) & (abs(y) <= 6.5)
    elif case == "cable-in":
        mask = (abs(x) <= 5.28) & (z >= 56-np.sqrt(1600-x*x)) & (z <= np.sqrt(1600-x*x)-17.7)
    else:
        mask = (abs(x) <= .4) & (z <= 23.6) & (z >= 22.3)
    area = (mask*fb.dx).sum()
    if area <= 0:
        raise ValueError(f"{case}: 荷重面積がゼロです")
    f = asm(lambda v,w: v[axis]*w.pressure, fb, pressure=mask*(sign*force/area))
    assert np.isclose(f[axis::3].sum(), sign*force)
    height = (mask*z*fb.dx).sum()/area
    print(case, "area mm²", round(area,3), "height mm", round(height,3),
          "mean MPa", round(force/area,3), "offset moment N mm",
          round(abs(height-SOCKET_Z)*force if axis == 1 else 0.,3), flush=True)
    return f, fixed, axis, sign


def lower_load(basis, force):
    mesh = basis.mesh
    faces = mesh.boundary_facets()
    x, y, z = mesh.p[:, mesh.facets[:, faces]]
    # STEPの球面上に3頂点が載る外面だけを選ぶ。接触の偏りは考慮しない。
    dots = np.zeros(len(faces), dtype=bool)
    for row in range(-2, 3):
        xc = row*np.sqrt(3)
        zc = 56 - np.sqrt(40.75**2 - xc**2)
        for i in range(13 - abs(row) % 2):
            yc = -5.5 + 2*i + abs(row) % 2
            on_dot = np.isclose((x-xc)**2 + (y-yc)**2 + (z-zc)**2, .75**2)
            chosen = np.all(on_dot, axis=0)
            if not chosen.any():
                raise ValueError(f"接触ドットを認識できません（{xc}, {yc}）")
            dots |= chosen
    fb = FacetBasis(mesh, basis.elem, facets=faces[dots], intorder=4)
    # 抜去計算と同じ端子近傍の範囲を使用。ドットが非対称でも
    # 一次分布で合力とX、Y両軸回りのモーメントを合わせる。
    fx, fy, _ = fb.global_coordinates()
    moments = np.stack((np.ones_like(fx), fx, fy)) * (np.abs(fy) <= 6.5)
    gram = np.einsum("ijk,ljk,jk->il", moments, moments, fb.dx)
    weights = np.linalg.solve(gram, [force, 0., 0.])
    pressure = np.einsum("i,ijk->jk", weights, moments)
    assert pressure.min() >= 0
    f = asm(lambda v, w: -v[2] * w.pressure, fb, pressure=pressure)
    assert np.isclose(f.sum(), -force)
    assert np.allclose(basis.doflocs[:2] @ f, 0., atol=1e-7)
    seat = surface(basis, lambda x,y,z: np.isclose(z, SHELF_Z) & (y <= -6.6+1e-6))
    return f, basis.get_dofs(facets=seat).all(), 2, -1


@BilinearForm
def foundation(u, v, w):
    return u[2]*v[2]*w.active


def solve(basis, stiffness, load, modulus=0., gap=0.):
    f, fixed, axis, sign = load
    free = basis.complement_dofs(fixed)
    u = np.zeros(basis.N)
    if modulus:
        faces = surface(basis, lambda x,y,z: np.isclose(z, LOWER_Z))
        fb = FacetBasis(basis.mesh, basis.elem, facets=faces, intorder=6)
        active = np.ones_like(fb.dx, dtype=bool)
        print("desk stiffness N/mm³", modulus, "gap mm", gap, "area mm²", round(fb.dx.sum(), 2))
    for _ in range(12):
        system, rhs = stiffness, f
        if modulus:
            # 机を片効き分布ばねで近似。負の変位で圧縮、隙間分は無荷重。
            k = active * modulus
            system = stiffness + asm(foundation, fb, active=k)
            rhs = f - asm(lambda v,w: v[2]*w.offset, fb, offset=k*gap)
        a = system[free][:, free].tocoo()
        b = matrix(rhs[free])
        cholmod.linsolve(spmatrix(a.data, a.row, a.col, a.shape), b)
        u[free] = np.asarray(b).ravel()
        if not modulus:
            break
        updated = fb.interpolate(u)[2] < -gap
        if np.array_equal(updated, active):
            break
        active = updated
    else:
        raise RuntimeError("机との接触が収束しません")
    reaction = system @ u - rhs
    assert np.max(abs(reaction[free])) < 1e-7
    support = -sign * reaction[axis::3].sum()
    foot = (-k*(fb.interpolate(u)[2]+gap)*fb.dx).sum() if modulus else 0.
    assert np.isclose(support+foot, abs(f.sum()))
    print("support / desk N", round(support,4), round(foot,4),
          "max displacement along load mm", round((sign*u[axis::3]).max(),6), flush=True)
    return u


def report_stress(basis, material, u, case, *, half=False):
    stress = linear_stress(*material)(sym_grad(basis.interpolate(u)))
    vm = np.sqrt(np.maximum(0, 1.5 * (stress**2).sum(axis=(0, 1)) - .5 * np.trace(stress)**2))
    x, y, z = basis.global_coordinates()
    if half:
        regions = [("whole", np.ones_like(vm, dtype=bool))]
        if case != "case-in":
            slots = (abs(x-SCREW_X) < 3) & (z >= 14) & (z <= 20)
            slots &= np.logical_or.reduce([abs(y-cy) < 3 for cy in SCREW_YS])
            regions.extend([("opening", (x < 4) & (abs(y) < 7) & (z > 21.7)),
                            ("nut slots", slots)])
    elif case == "case-in":
        regions = [("lower", z < 14), ("dots", z > 15.7)]
    else:
        regions = [("roof", z >= 21.7), ("slot wall", (y < -6.6) & (y > -15.7) &
                   (abs(x) < 6.35) & (z > 14) & (z < 22.3)),
                   ("opening", (abs(x) < 2.6) & (y >= 5.7) & (y <= 7.7) & (z > 22))]
    for name, region in regions:
        q99 = np.quantile(vm[region], .99, method="inverted_cdf", weights=basis.dx[region])
        loc = np.unravel_index(np.where(region, vm, -1).argmax(), vm.shape)
        print(name, "von Mises [MPa] volume p99 / peak", round(float(q99), 3),
              round(vm[loc], 3), "at", np.round([x[loc], y[loc], z[loc]], 2))
    return vm


def plot_stress(mesh, vm, args):
    """組立座標の天板上面と側壁内面を、隣接要素の平均応力で着色。"""
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    font = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if font.exists():
        from matplotlib import font_manager
        font_manager.fontManager.addfont(font)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    faces = mesh.boundary_facets()
    triangles = mesh.p.T[mesh.facets[:, faces].T]
    values = vm.mean(axis=1)[mesh.f2t[0, faces]]
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 6.3))
    fig.subplots_adjust(left=.05, right=.95, top=.82, bottom=.20, wspace=.1)
    fig.suptitle(f"固定具   /   抜去荷重 {args.force:g} N でのミーゼス応力",
                 y=.95, color="#152e40", fontsize=17)
    for ax, axis, plane, dims, title in [
        (axes[0], 2, 23.9, [0, 1], "天板上面   /   USB端子の開口部"),
        (axes[1], 0, -6.35, [1, 2], "側壁の内面   /   シャフト穴"),
    ]:
        on_plane = np.all(np.isclose(triangles[:, :, axis], plane), axis=1)
        poly = PolyCollection(triangles[on_plane][:, :, dims], array=values[on_plane],
                              cmap="magma", clim=(0, 4), edgecolors="face", linewidths=.3)
        ax.add_collection(poly)
        ax.set_aspect("equal")
        ax.autoscale()
        ax.axis("off")
        ax.set_title(title, fontsize=12, color="#213645")
    bar = fig.colorbar(poly, cax=fig.add_axes([.17, .14, .66, .024]),
                       orientation="horizontal", extend="max")
    bar.outline.set_visible(False)
    fig.text(.86, .14, "MPa")
    fig.text(.5, .032, f"変形前の形状に、表面に接する要素の積分点平均を表示。要素寸法の設定 {args.size:g} mm。",
             ha="center", color="#425367")
    fig.savefig(args.plot, dpi=150)
    plt.close(fig)


def legacy_m3(args, material):
    args.size = args.size or 1.25
    for name, cases in [("Cover", ["case-out", "cable-in", "cable-out"]), ("Sleeper", ["case-in"])]:
        mesh = discretize(ASSEMBLY / (name+".step"), args.size)
        basis = Basis(mesh, ElementVector(ElementTetP2()), intorder=2)
        print(name, args.size, args.force, mesh.nelements, basis.N, flush=True)
        stiffness = asm(linear_elasticity(*material), basis)
        for case in cases:
            if case == "case-in":
                load = lower_load(basis, args.force)
                supports = [(0.,0.), (1000.,0.)]
            else:
                load = shell_load(basis, case, args.force)
                supports = [(0.,0.)]
            for modulus, gap in supports:
                u = solve(basis, stiffness, load, modulus, gap)
                vm = report_stress(basis, material, u, case)
                if args.plot and case == "case-out":
                    plot_stress(mesh, vm, args)


def four_corners(args, material):
    for name, cases, default_size in [
        ("Sleeper", ["case-in"], 1.35),
        ("Cover", ["case-out", "cable-in", "cable-out"], .85),
    ]:
        if args.case != "all" and args.case not in cases:
            continue
        size = args.size or default_size
        mesh = discretize(ASSEMBLY / (name + ".step"), size, half=True)
        basis = Basis(mesh, ElementVector(ElementTetP2()), intorder=2)
        fixed = m2_support(basis, name == "Cover")
        print(name, "size mm", size, "elements", mesh.nelements, "DOFs", basis.N, flush=True)
        stiffness = asm(linear_elasticity(*material), basis)
        # 同一部品では拘束が共通。複数の右辺を一度の行列分解で解く。
        selected = cases if args.case == "all" else [args.case]
        loads = [distributed_load(basis, case, args.force/2, fixed, LID_INNER_Y)
                 for case in selected]
        free = basis.complement_dofs(fixed)
        a = stiffness[free][:, free].tocoo()
        b = matrix(np.column_stack([load[0][free] for load in loads]))
        cholmod.linsolve(spmatrix(a.data, a.row, a.col, a.shape), b)
        for case, (f, _, axis, sign), solution in zip(selected, loads, np.asarray(b).T):
            u = np.zeros(basis.N)
            u[free] = solution
            reaction = stiffness @ u - f
            support = -sign * reaction[axis::3].sum()
            if np.max(abs(reaction[free])) > 1e-7 or not np.isclose(support, args.force/2):
                raise RuntimeError(f"{case}: 荷重と反力が釣り合いません")
            print(case, "reaction N", round(support, 5), "max displacement mm",
                  round((sign*u[axis::3]).max(), 6), flush=True)
            report_stress(basis, material, u, case, half=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=float, help="要素寸法 mm（既定はカバー0.85、台1.35）")
    parser.add_argument("--force", type=float, default=20., help="全体の荷重 N（既定20）")
    parser.add_argument("--case", choices=["all", "case-in", "case-out", "cable-in", "cable-out"],
                        default="all")
    parser.add_argument("--legacy-m3", action="store_true", help="旧M3用STEPを解析")
    parser.add_argument("--plot", type=Path, nargs="?", const=ANALYSIS / "CoverStress.png",
                        help="旧M3専用")
    args = parser.parse_args()
    if any(not np.isfinite(v) or v <= 0 for v in (args.force, args.size) if v is not None):
        parser.error("荷重と要素寸法は正の有限値を指定してください")
    if args.plot and not args.legacy_m3:
        parser.error("--plot は旧M3専用です")
    if args.legacy_m3 and args.case != "all":
        parser.error("--case は四隅M2専用です")
    material = lame_parameters(2050., .35)
    print("STEP", ASSEMBLY, "total load N", args.force, flush=True)
    if args.legacy_m3:
        legacy_m3(args, material)
    else:
        print("X >= 0: area, load and reaction below refer to the half model", flush=True)
        four_corners(args, material)
