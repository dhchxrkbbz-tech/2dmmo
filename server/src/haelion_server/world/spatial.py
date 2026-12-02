import math


class SpatialGrid:
    def __init__(self, cell: float) -> None:
        self.cell = cell
        self._cells: dict[tuple[int, int], set[int]] = {}
        self._where: dict[int, tuple[int, int]] = {}

    def _key(self, x: float, z: float) -> tuple[int, int]:
        return math.floor(x / self.cell), math.floor(z / self.cell)

    def update(self, eid: int, x: float, z: float) -> None:
        key = self._key(x, z)
        old = self._where.get(eid)
        if old == key:
            return
        if old is not None:
            self._drop(eid, old)
        self._cells.setdefault(key, set()).add(eid)
        self._where[eid] = key

    def remove(self, eid: int) -> None:
        old = self._where.pop(eid, None)
        if old is not None:
            self._drop(eid, old)

    def _drop(self, eid: int, key: tuple[int, int]) -> None:
        cell = self._cells[key]
        cell.discard(eid)
        if not cell:
            del self._cells[key]

    def candidates(self, x: float, z: float, r: float) -> list[int]:
        """Ids in every cell overlapping the square [x-r, x+r] x [z-r, z+r]."""
        x0, z0 = self._key(x - r, z - r)
        x1, z1 = self._key(x + r, z + r)
        out: list[int] = []
        for cx in range(x0, x1 + 1):
            for cz in range(z0, z1 + 1):
                cell = self._cells.get((cx, cz))
                if cell:
                    out.extend(cell)
        return out
