from collections import Counter
import struct


def check_mesh(path):
    edges = Counter()
    for triangle in struct.iter_unpack('<12fH', path.read_bytes()[84:]):
        a, b, c = triangle[3:6], triangle[6:9], triangle[9:12]
        edges.update([(a, b), (b, c), (c, a)])
    bad = sum(1 for a, b in edges if edges[b, a] != 1 or edges[a, b] != 1)
    print(path.name, 'triangles', len(edges)//3, 'bad edges', bad)
    assert edges and bad == 0


if __name__ == "__main__":
    from build_paths import PRINT_FILES, PRINT

    for name in PRINT_FILES:
        check_mesh(PRINT / name)
        check_mesh((PRINT / name).with_suffix(".Y-UP.stl"))
