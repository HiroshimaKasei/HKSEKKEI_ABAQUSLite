"""Clean a CAD surface triangulation so that a solid mesh can be built from it.

CAD exports often contain sliver faces and edges far shorter than the wanted
element. A mesher must honour every CAD border, so each sliver becomes a flat
element. Here the CAD borders are ignored: short edges are merged, triangles are
flipped and relaxed, and only real sharp edges and open borders are kept.
"""

import heapq
import math

import numpy as np


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    return uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx


def _quality(a, b, c, n2=None):
    """1 for an equilateral triangle, 0 for a flat one."""
    if n2 is None:
        n = _normal(a, b, c)
        n2 = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    total = sum((p[i] - q[i]) ** 2 for p, q in ((a, b), (b, c), (c, a)) for i in range(3))
    return 2 * math.sqrt(3) * n2 / total if total > 0 else 0.0


def triangle_quality(points, faces):
    v = points[faces]
    area = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
    total = ((v - np.roll(v, 1, axis=1)) ** 2).sum(axis=(1, 2))
    return np.divide(2 * math.sqrt(3) * area, total, out=np.zeros(len(faces)), where=total > 0)


def weld(points, faces, tolerance):
    """Merge coincident nodes and drop triangles that collapse."""
    if tolerance > 0:
        keys = np.round((points - points.min(axis=0)) / tolerance).astype(np.int64)
    else:
        keys = points
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    faces = inverse.reshape(-1)[faces]
    keep = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 2] != faces[:, 0])
    return compact(points[first], faces[keep])


def compact(points, faces):
    used, inverse = np.unique(faces, return_inverse=True)
    return points[used], inverse.reshape(-1, 3)


def edge_use(faces):
    """Unique undirected edges, the number of triangles on each and orientation balance."""
    directed = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    ordered = np.sort(directed, axis=1)
    edges, inverse, count = np.unique(ordered, axis=0, return_inverse=True, return_counts=True)
    sign = np.where(directed[:, 0] < directed[:, 1], 1, -1)
    return edges, count, np.bincount(inverse.reshape(-1), weights=sign, minlength=len(edges))


def components(faces, count):
    """Connected pieces as one label per triangle."""
    parent = np.arange(count)
    while True:
        low = parent[faces].min(axis=1)
        new = parent.copy()
        for k in range(3):
            np.minimum.at(new, faces[:, k], low)
        new = new[new]
        if np.array_equal(new, parent):
            break
        parent = new
    return np.unique(parent[faces[:, 0]], return_inverse=True)[1]


def volume(points, faces):
    v = points[faces] - points.mean(axis=0)
    return float(np.einsum("ij,ij->", v[:, 0], np.cross(v[:, 1], v[:, 2])) / 6)


def _pairs(points, faces):
    """Candidate triangle pairs whose boxes overlap, from a uniform grid."""
    v = points[faces]
    low, high = v.min(axis=1), v.max(axis=1)
    cell = max(float(np.percentile((high - low).max(axis=1), 90)), 1e-9)
    origin = low.min(axis=0)
    a = np.floor((low - origin) / cell).astype(np.int64)
    b = np.floor((high - origin) / cell).astype(np.int64)
    shape = b.max(axis=0) + 1
    span = b - a + 1
    total = span.prod(axis=1)
    owner = np.repeat(np.arange(len(faces)), total)
    local = np.arange(len(owner)) - np.repeat(np.cumsum(total) - total, total)
    sx, sy = span[owner, 0], span[owner, 1]
    cells = a[owner] + np.stack([local % sx, local // sx % sy, local // (sx * sy)], axis=1)
    key = cells[:, 0] + shape[0] * (cells[:, 1] + shape[1] * cells[:, 2])
    order = np.argsort(key, kind="stable")
    key, owner = key[order], owner[order]
    found = []
    for shift in range(1, len(key)):
        same = key[shift:] == key[:-shift]
        if not same.any():
            break
        i, j = owner[:-shift][same], owner[shift:][same]
        near = ((low[i] <= high[j]) & (low[j] <= high[i])).all(axis=1)
        found.append(np.stack([i[near], j[near]], axis=1))
    if not found:
        return np.empty((0, 2), np.int64)
    return np.unique(np.sort(np.concatenate(found), axis=1), axis=0)


def crossings(points, faces):
    """Triangles that cut through, or fold back onto, another triangle."""
    pairs = _pairs(points, faces)
    bad = []
    for first, second in (pairs.T, pairs[:, ::-1].T):
        for k in range(3):
            # Edge k of the first triangle against the second triangle.
            a, b = faces[first, k], faces[first, (k + 1) % 3]
            other = faces[second]
            free = ((other != a[:, None]) & (other != b[:, None])).all(axis=1)
            f, g, a, b = first[free], second[free], points[a[free]], points[b[free]]
            q = points[faces[g]]
            e1, e2, d = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], b - a
            h = np.cross(d, e2)
            det = np.einsum("ij,ij->i", e1, h)
            scale = np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.linalg.norm(d, axis=1)
            ok = np.abs(det) > 1e-9 * scale
            inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
            s = a - q[:, 0]
            u = np.einsum("ij,ij->i", s, h) * inv
            r = np.cross(s, e1)
            w = np.einsum("ij,ij->i", d, r) * inv
            t = np.einsum("ij,ij->i", e2, r) * inv
            hit = ok & (u >= 0) & (w >= 0) & (u + w <= 1) & (t >= 0) & (t <= 1)
            bad.extend((f[hit], g[hit]))
    # Neighbours folded flat onto each other share an edge, so no edge crosses.
    v = points[faces]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    common = (faces[pairs[:, 0]][:, :, None] == faces[pairs[:, 1]][:, None, :]).sum(axis=(1, 2))
    fold = (common == 2) & (np.einsum("ij,ij->i", n[pairs[:, 0]], n[pairs[:, 1]]) < -0.9995)
    bad.append(pairs[fold].ravel())
    return np.unique(np.concatenate(bad))


def split_pinches(points, faces):
    """Give walls that share an edge their own nodes there.

    Where two walls touch along an edge, four triangles meet on it. Each wall
    keeps its own copy of the edge, so both stay ordinary surfaces.
    """
    edges, count, _ = edge_use(faces)
    shared = edges[count > 2]
    if not len(shared):
        return points, faces
    points, faces = points.tolist(), faces.copy()
    pinched = {tuple(edge) for edge in shared.tolist()}
    for v in np.unique(shared).tolist():
        ring = np.flatnonzero((faces == v).any(axis=1)).tolist()
        # Triangles belong to one wall when an unshared edge at v joins them.
        spokes = {}
        for i in ring:
            for w in faces[i].tolist():
                if w != v and (min(v, w), max(v, w)) not in pinched:
                    spokes.setdefault(w, []).append(i)
        links = {i: [] for i in ring}
        for group in spokes.values():
            for i in group:
                links[i].extend(group)
        left, first = set(ring), True
        while left:
            wall, stack = set(), [min(left)]
            while stack:
                i = stack.pop()
                if i not in wall:
                    wall.add(i)
                    stack.extend(links[i])
            left -= wall
            if not first:
                points.append(points[v])
                for i in wall:
                    faces[i][faces[i] == v] = len(points) - 1
            first = False
    return np.array(points), faces


def fill_slits(points, faces, width):
    """Close open loops narrower than ``width``; wider openings stay open.

    A sliver face that cannot be meshed leaves such a slit between its neighbours.
    Cutting the shortest chord first zips the two sides together, with no new nodes.
    """
    edges, count, _ = edge_use(faces)
    ring = {}
    for a, b in edges[count == 1].tolist():
        ring.setdefault(a, []).append(b)
        ring.setdefault(b, []).append(a)
    known = {tuple(e) for e in edges.tolist()}
    added = []
    for start in sorted(ring):
        while ring[start]:
            # Walk along unused open edges; a node met again closes one simple loop.
            path = [start]
            while ring[path[-1]]:
                here = path[-1]
                following = ring[here].pop()
                ring[following].remove(here)
                if following in path:
                    loop = path[path.index(following):]
                    path = path[:path.index(following) + 1]
                    added.extend(_zip(points, loop, width, known))
                else:
                    path.append(following)
            if len(path) > 1:
                break  # A dead end: not a closed loop.
    return np.concatenate([faces, np.array(added, faces.dtype)]) if added else faces


def _zip(points, loop, width, known):
    """Triangles of one loop, or none when it is a real opening."""
    loop, triangles = list(loop), []
    if len(loop) < 3:
        return []
    at = points[loop]
    around = np.linalg.norm(at - np.roll(at, 1, 0), axis=1).sum()
    while len(loop) > 3:
        before, after = [loop[-1], *loop[:-1]], [*loop[1:], loop[0]]
        chord = np.linalg.norm(points[before] - points[after], axis=1)
        order = np.argsort(chord, kind="stable").tolist()
        # A chord that is an edge already would join three or more triangles there.
        cut = next((i for i in order if tuple(sorted((before[i], after[i]))) not in known), order[0])
        triangles.append((before[cut], loop[cut], after[cut]))
        known.add(tuple(sorted((before[cut], after[cut]))))
        del loop[cut]
    triangles.append(tuple(loop))
    v = points[np.array(triangles)]
    area = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum() / 2
    return triangles if 2 * area <= width * around else []


def orient(faces):
    """Give every connected piece one consistent direction across shared edges."""
    faces = faces.copy()
    owners = {}
    for i, face in enumerate(faces.tolist()):
        for k in range(3):
            a, b = face[k], face[(k + 1) % 3]
            owners.setdefault((min(a, b), max(a, b)), []).append((i, a < b))
    links = [[] for _ in range(len(faces))]
    for pair in owners.values():
        if len(pair) == 2:
            (i, x), (j, y) = pair
            links[i].append((j, x == y))
            links[j].append((i, x == y))
    turn = [None] * len(faces)
    for start in range(len(faces)):
        if turn[start] is not None:
            continue
        turn[start] = False
        stack = [start]
        while stack:
            i = stack.pop()
            for j, differs in links[i]:
                if turn[j] is None:
                    turn[j] = turn[i] != differs
                    stack.append(j)
    turned = np.array(turn, dtype=bool)
    faces[turned] = faces[turned][:, ::-1]
    return faces


class Skin:
    """An editable triangulation; all edits keep it a closed (or open) manifold."""

    def __init__(self, points, faces, size, shortest, angle):
        self.p = [tuple(x) for x in points.tolist()]
        self.t = [tuple(x) for x in faces.tolist()]
        self.size, self.shortest = size, shortest
        self.cos = math.cos(math.radians(angle))
        self.ring = [set() for _ in self.p]
        for i, face in enumerate(self.t):
            for v in face:
                self.ring[v].add(i)
        self.sharp = {}

    def shared(self, a, b):
        return self.ring[a] & self.ring[b]

    def length(self, a, b):
        return math.dist(self.p[a], self.p[b])

    def neighbours(self, v):
        return {w for i in self.ring[v] for w in self.t[i]} - {v}

    def unit(self, i):
        a, b, c = (self.p[v] for v in self.t[i])
        n = _normal(a, b, c)
        size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        return (tuple(x / size for x in n) if size else (0, 0, 0)), _quality(a, b, c, size)

    def find_sharp(self):
        """Vertex → its sharp or open edges. Flat slivers have no usable normal."""
        self.sharp = {}
        facts = {i: self.unit(i) for i, face in enumerate(self.t) if face}
        for i, face in enumerate(self.t):
            if not face:
                continue
            for k in range(3):
                a, b = face[k], face[(k + 1) % 3]
                both = self.shared(a, b)
                if len(both) == 2:
                    j = next(x for x in both if x != i)
                    if j < i:
                        continue
                    (n, q), (m, r) = facts[i], facts[j]
                    if q < 0.02 or r < 0.02 or n[0] * m[0] + n[1] * m[1] + n[2] * m[2] > self.cos:
                        continue
                self.sharp.setdefault(a, set()).add(b)
                self.sharp.setdefault(b, set()).add(a)

    def can_merge(self, u, v, length):
        """Whether vertex ``u`` may move onto ``v`` and disappear."""
        both = self.shared(u, v)
        if not both or len(both) > 2:
            return False
        opposite = {w for i in both for w in self.t[i]} - {u, v}
        if self.neighbours(u) & self.neighbours(v) != opposite or len(opposite) != len(both):
            return False
        tiny = length < 0.3 * self.shortest
        lines = self.sharp.get(u)
        if lines:
            if v not in lines and not (tiny and v in self.sharp):
                return False
            if len(lines) != 2:
                if not tiny:
                    return False
            elif not tiny:
                # Follow a sharp line only where it stays nearly straight.
                w = next(x for x in lines if x != v) if v in lines else None
                if w is None:
                    return False
                a, b, c = self.p[w], self.p[u], self.p[v]
                d1 = [b[i] - a[i] for i in range(3)]
                d2 = [c[i] - b[i] for i in range(3)]
                size = math.hypot(*d1) * math.hypot(*d2)
                if not size or sum(x * y for x, y in zip(d1, d2)) / size < 0.8:
                    return False
        target = self.p[v]
        worst_old = worst_new = 1.0
        turned = {}
        for i in self.ring[u]:
            (n, q) = self.unit(i)
            worst_old = min(worst_old, q)
            if i in both:
                continue
            corners = [target if w == u else self.p[w] for w in self.t[i]]
            m = _normal(*corners)
            size = math.sqrt(m[0] ** 2 + m[1] ** 2 + m[2] ** 2)
            if not size:
                return False
            worst_new = min(worst_new, _quality(*corners, size))
            turned[i] = tuple(x / size for x in m)
            if q > 0.05 and (n[0] * m[0] + n[1] * m[1] + n[2] * m[2]) / size < (0.5 if tiny else 0.9):
                return False
            if any(math.dist(target, self.p[w]) > 1.5 * self.size for w in self.t[i] if w not in (u, v)):
                if not tiny:
                    return False
        return worst_new > min(0.15, worst_old) and not self.folds(u, v, both, turned)

    def folds(self, u, v, both, turned):
        """Whether the merge would lay a triangle flat against its neighbour."""
        for i, n in turned.items():
            face = self.t[i]
            for k in range(3):
                a, b = face[k], face[(k + 1) % 3]
                others = self.shared(a, b) - {i}
                if others & both:
                    # The triangle between them disappears; look across it.
                    w = a if b == u else b
                    others = self.shared(v, w) - both
                for j in others:
                    m = turned.get(j) or self.unit(j)[0]
                    if n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < -0.94:
                        return True
        return False

    def merge(self, u, v):
        both = self.shared(u, v)
        for i in both:
            for w in self.t[i]:
                self.ring[w].discard(i)
            self.t[i] = None
        for i in list(self.ring[u]):
            self.t[i] = tuple(v if w == u else w for w in self.t[i])
            self.ring[v].add(i)
        self.ring[u].clear()
        for w in self.sharp.pop(u, ()):
            self.sharp.get(w, set()).discard(u)
            if w != v:
                self.sharp.setdefault(w, set()).add(v)
                self.sharp.setdefault(v, set()).add(w)

    def merge_short(self, limit):
        heap = []
        for i, face in enumerate(self.t):
            if face:
                for k in range(3):
                    a, b = face[k], face[(k + 1) % 3]
                    if a < b or len(self.shared(a, b)) == 1:
                        size = self.length(a, b)
                        if size < limit:
                            heap.append((size, a, b))
        heapq.heapify(heap)
        done = 0
        while heap:
            size, a, b = heapq.heappop(heap)
            if not self.ring[a] or not self.ring[b] or not self.shared(a, b):
                continue
            # Keep the vertex that carries more of the shape.
            order = ((a, b), (b, a)) if len(self.sharp.get(a, ())) <= len(self.sharp.get(b, ())) else ((b, a), (a, b))
            for u, v in order:
                if self.can_merge(u, v, size):
                    self.merge(u, v)
                    done += 1
                    for w in self.neighbours(v):
                        size = self.length(v, w)
                        if size < limit:
                            heapq.heappush(heap, (size, v, w))
                    break
        return done

    def flip(self):
        """Swap diagonals where that improves the worse of the two triangles."""
        done = 0
        for i in range(len(self.t)):
            for k in range(3):
                face = self.t[i]
                if not face:
                    break
                a, b, c = face[k], face[(k + 1) % 3], face[(k + 2) % 3]
                crease = b in self.sharp.get(a, ())
                both = self.shared(a, b)
                if len(both) != 2:
                    continue
                j = next(x for x in both if x != i)
                d = next(w for w in self.t[j] if w not in (a, b))
                if d == c or self.shared(c, d):
                    continue
                (n, q), (m, r) = self.unit(i), self.unit(j)
                if min(q, r) > 0.8:
                    continue
                if crease:
                    # Only a flat cap lying along the sharp edge may move it.
                    long = self.length(a, b)
                    if q > 0.2 or q > r or long < max(self.length(b, c), self.length(c, a)):
                        continue
                pa, pb, pc, pd = self.p[a], self.p[b], self.p[c], self.p[d]
                n1, n2 = _normal(pa, pd, pc), _normal(pd, pb, pc)
                s1, s2 = math.hypot(*n1), math.hypot(*n2)
                if not s1 or not s2:
                    continue
                if min(_quality(pa, pd, pc, s1), _quality(pd, pb, pc, s2)) <= min(q, r) * 1.05:
                    continue
                if sum(x * y for x, y in zip(n1, n2)) / (s1 * s2) < (0.8 if crease else 0.95):
                    continue
                reference = n if q >= r else m
                if max(q, r) > 0.02 and min(
                    sum(x * y for x, y in zip(n1, reference)) / s1,
                    sum(x * y for x, y in zip(n2, reference)) / s2,
                ) < (0.8 if crease else 0.9):
                    continue
                if crease:
                    self.sharp[a].discard(b)
                    self.sharp[b].discard(a)
                    for w in (a, b):
                        self.sharp.setdefault(c, set()).add(w)
                        self.sharp[w].add(c)
                self.t[i], self.t[j] = (a, d, c), (d, b, c)
                self.ring[b].discard(i)
                self.ring[a].discard(j)
                self.ring[d].add(i)
                self.ring[c].add(j)
                done += 1
                break
        return done

    def relax(self):
        """Slide smooth vertices within their tangent plane when shapes improve."""
        for v, ring in enumerate(self.ring):
            if not ring or v in self.sharp:
                continue
            facts = [self.unit(i) for i in ring]
            worst = min(q for _, q in facts)
            if worst > 0.7:
                continue
            near = [self.p[w] for w in self.neighbours(v)]
            n = [sum(f[0][k] * (f[1] + 1e-3) for f in facts) for k in range(3)]
            size = math.hypot(*n)
            if not size:
                continue
            n = [x / size for x in n]
            here = self.p[v]
            move = [sum(x[k] for x in near) / len(near) - here[k] for k in range(3)]
            out = sum(x * y for x, y in zip(move, n))
            for step in (0.6, 0.3):
                self.p[v] = tuple(here[k] + step * (move[k] - out * n[k]) for k in range(3))
                after = [self.unit(i) for i in ring]
                if min(q for _, q in after) > worst and all(
                    q < 0.05 or x[0] * y[0] + x[1] * y[1] + x[2] * y[2] > 0.95
                    for (x, q), (y, _) in zip(facts, after)
                ):
                    break
                self.p[v] = here

    def arrays(self):
        return compact(np.array(self.p), np.array([f for f in self.t if f], dtype=np.int64))


def clean(points, faces, size, shortest, angle=35.0):
    """Remove slivers from a triangulation, keeping edges sharper than ``angle``."""
    skin = Skin(points, faces, size, shortest, angle)
    skin.find_sharp()
    for share in (0.1, 0.3):
        skin.merge_short(share * shortest)
        skin.find_sharp()
    for _ in range(4):
        skin.flip()
        skin.merge_short(0.8 * shortest)
        skin.relax()
        skin.find_sharp()
    for _ in range(2):
        skin.flip()
        skin.relax()
    return skin.arrays()


def _vertex_normals(points, faces):
    v = points[faces]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    total = np.zeros_like(points)
    for k in range(3):
        np.add.at(total, faces[:, k], n)
    return total / np.maximum(np.linalg.norm(total, axis=1), 1e-30)[:, None]


def separate(points, faces, size):
    """Move touching walls apart until no triangles cross.

    Grooves that close to nothing and walls that touch cannot be filled with
    elements. Each crossing spot is moved a little along its own normal: into
    the material first (opens a groove), otherwise out of it (thickens a wall).
    Returns the points and how many triangles still cross.
    """
    points = points.copy()
    bad = crossings(points, faces)
    for _ in range(6):
        if not len(bad):
            break
        marked = np.zeros(len(points), bool)
        marked[faces[bad]] = True
        # One cluster per spot: crossing triangles closer than one element.
        centre = points[faces[bad]].mean(axis=1)
        label = np.arange(len(bad))
        close = np.linalg.norm(centre[:, None] - centre[None], axis=2) < 1.5 * size if len(bad) <= 4000 else None
        if close is None:
            break
        while True:
            new = np.array([label[row].min() for row in close])
            if np.array_equal(new, label):
                break
            label = new
        low, high = points[faces].min(axis=1), points[faces].max(axis=1)
        for spot in np.unique(label):
            mine = bad[label == spot]
            box0, box1 = low[mine].min(axis=0) - size, high[mine].max(axis=0) + size
            local = faces[((low <= box1) & (high >= box0)).all(axis=1)]
            core = np.unique(faces[mine])
            before = len(crossings(points, local))
            start, best = points[core].copy(), (before, None)
            normals = _vertex_normals(points, local)[core]
            for sign in (-1, 1):
                for share in (0.01, 0.02, 0.04, 0.08, 0.15):
                    points[core] = start + sign * share * size * normals
                    left = len(crossings(points, local))
                    if left < best[0]:
                        best = (left, points[core].copy())
                    if not left:
                        break
                if not best[0]:
                    break
            points[core] = start if best[1] is None else best[1]
        left = crossings(points, faces)
        if len(left) >= len(bad) and np.array_equal(left, bad):
            break
        bad = left
    return points, len(bad)
