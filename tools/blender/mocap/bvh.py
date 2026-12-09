"""Minimal BVH reader and forward kinematics (numpy). BVH files are untrusted data: parsed as text only.

Positions and rotations come out in Blender space (Z up, character facing -Y): the CMU/cgspeed files are
Y-up and face +Z, so (x, y, z)_bvh -> (x, -z, y)_blender."""
import numpy as np

C = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])


def _axis_rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    n = len(a)
    m = np.zeros((n, 3, 3))
    i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[axis]
    k = 3 - i - j
    m[:, k, k] = 1
    m[:, i, i] = c
    m[:, j, j] = c
    m[:, i, j] = -s
    m[:, j, i] = s
    return m


class Bvh:
    def __init__(self, path):
        with open(path, "r", encoding="ascii", errors="replace") as f:
            tok = f.read().split()
        self.names, self.parent, self.offset, self.chans, self.end = [], [], [], [], {}
        i, stack = 0, []
        last = -1
        while tok[i] != "MOTION":
            t = tok[i]
            if t in ("ROOT", "JOINT"):
                self.names.append(tok[i + 1])
                self.parent.append(stack[-1] if stack else -1)
                self.offset.append(None)
                self.chans.append([])
                last = len(self.names) - 1
                i += 2
            elif t == "End":
                last = ("end", stack[-1])
                i += 2
            elif t == "{":
                stack.append(last)
                i += 1
            elif t == "}":
                stack.pop()
                i += 1
            elif t == "OFFSET":
                v = [float(x) for x in tok[i + 1:i + 4]]
                if isinstance(stack[-1], tuple):
                    self.end[stack[-1][1]] = np.array(v)
                else:
                    self.offset[stack[-1]] = np.array(v)
                i += 4
            elif t == "CHANNELS":
                n = int(tok[i + 1])
                self.chans[stack[-1]] = tok[i + 2:i + 2 + n]
                i += 2 + n
            else:
                i += 1
        nf = int(tok[i + 2])
        self.dt = float(tok[i + 5])
        ncol = sum(len(c) for c in self.chans)
        data = np.array(tok[i + 6:i + 6 + nf * ncol], dtype=float).reshape(nf, ncol)
        self.idx = {n: k for k, n in enumerate(self.names)}
        self._fk(data)

    def _fk(self, data):
        nf, nj = len(data), len(self.names)
        G = np.zeros((nf, nj, 3, 3))
        P = np.zeros((nf, nj, 3))
        col = 0
        for j in range(nj):
            R = np.broadcast_to(np.eye(3), (nf, 3, 3)).copy()
            pos = np.zeros((nf, 3))
            for ch in self.chans[j]:
                v = data[:, col]
                col += 1
                if ch.endswith("position"):
                    pos[:, "XYZ".index(ch[0])] = v
                else:
                    R = R @ _axis_rot(ch[0], v)
            p = self.parent[j]
            if p < 0:
                G[:, j] = R
                P[:, j] = pos + self.offset[j]
            else:
                G[:, j] = G[:, p] @ R
                P[:, j] = P[:, p] + np.einsum("fij,j->fi", G[:, p], self.offset[j])
        # To Blender space.
        self.G = np.einsum("ij,fkjl,ml->fkim", C, G, C)
        self.P = np.einsum("ij,fkj->fki", C, P)
        self.off = {n: C @ self.offset[k] for n, k in self.idx.items()}
        self.end_off = {self.names[k]: C @ v for k, v in self.end.items()}

    def zero_pos(self, name):
        """Joint position in the zero (offset) pose, Blender space."""
        k = self.idx[name]
        p = np.zeros(3)
        while k >= 0:
            p = p + self.off[self.names[k]]
            k = self.parent[k]
        return p

    def zero_dir(self, name, child=None):
        """Unit zero-pose direction from `name` to `child` (or to its end site)."""
        d = self.end_off[name] if child is None else self.zero_pos(child) - self.zero_pos(name)
        return d / np.linalg.norm(d)
