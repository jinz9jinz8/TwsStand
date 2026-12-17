"""CB3-6 用の開放型カップワッシャー。ゴム座金との接触面を Z=0 として造形する。"""
from math import isclose

import cadquery as cq

from build_runs import start_part
from design import export_mesh
from dimensions import DESK_Z, OUTER_BORE_R, RAIL_Z
from verify import check_mesh

RADIUS = 4.5
EDGE_R = 0.6
TPR_THICKNESS = 0.8  # EA949ZB-33、圧縮前
SEAT = 1.4
DEPTH = 3.3
POCKET_R = 3.1
BORE_R = 1.7


def washer():
    blank = cq.Workplane("XY").circle(RADIUS).extrude(SEAT + DEPTH)
    blank = blank.edges(">Z").fillet(EDGE_R)
    cup = blank.faces(">Z").workplane().hole(2 * POCKET_R, DEPTH)
    return cup.faces("<Z").workplane().hole(2 * BORE_R)


def main():
    start_part()
    from build_paths import ASSEMBLY, PRINT

    cup = washer()
    # CB3-6 の頭と軸、二面幅2.5の六角レンチの進入経路を公称寸法で確認。
    head = cq.Workplane("XY", origin=(0, 0, SEAT)).circle(2.75).extrude(3)
    stem = cq.Workplane("XY", origin=(0, 0, SEAT)).circle(1.5).extrude(-6)
    tool = cq.Workplane("XY", origin=(0, 0, SEAT+3)).polygon(6, 2.5, circumscribed=True).extrude(20)
    assert cup.val().isValid() and len(cup.solids().vals()) == 1
    for part in (head, stem, tool):
        assert cup.val().intersect(part.val()).Volume() < 1e-6
    assert isclose(cup.val().BoundingBox().zmax, SEAT + DEPTH, abs_tol=1e-5)
    gap = RAIL_Z - DESK_Z - RADIUS
    rubber = cq.Workplane("XY").circle(4.5).circle(1.6).extrude(-TPR_THICKNESS)
    assert rubber.val().intersect(stem.val()).Volume() < 1e-6
    assert isclose(cup.val().BoundingBox().xlen, rubber.val().BoundingBox().xlen, abs_tol=1e-5)
    thread = 6 - SEAT - TPR_THICKNESS
    assert gap > 0 and RADIUS > OUTER_BORE_R and DEPTH > 3 and 0 < thread < 6
    print(f"Cup washer: desk {gap:.2f}, overlap {RADIUS-OUTER_BORE_R:.2f}, thread {thread:.2f} mm")
    path = PRINT / "CupWasherPrint.stl"
    export_mesh(cup, path)
    check_mesh(path)
    cq.exporters.export(cup, str(ASSEMBLY / "CupWasher.step"))


if __name__ == "__main__":
    main()
