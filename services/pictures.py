"""PNG pictures of a model, a mesh, a result or a STEP part.

The browser draws with VTK. An assistant connected through MCP has no browser, so
the server draws a plain picture of the same data: numbered parts, a millimetre
scale, fixed nodes, motion arrows and field colours. NumPy only, no image library.
"""

import math
import struct
import zlib

import numpy as np

WIDTH, HEIGHT = 1100, 800
LEFT, RIGHT, TOP, BOTTOM = 64, 24, 24, 40
PALETTE = np.array([
    (127, 168, 191), (214, 160, 92), (134, 176, 128), (184, 134, 170),
    (140, 148, 190), (196, 140, 124), (120, 178, 172), (176, 168, 112),
], float)
INK, GREY, GRID = (28, 45, 56), (110, 124, 134), (228, 233, 237)
RED, GREEN = (200, 40, 40), (20, 120, 70)
VIEWS = {
    "iso": (-1.0, -0.8, -1.2), "front": (0, 0, -1), "back": (0, 0, 1), "right": (-1, 0, 0),
    "left": (1, 0, 0), "top": (0, -1, 0), "bottom": (0, 1, 0),
}
TETRA = ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3))
# Classic 5x7 characters, one byte per column, lowest bit at the top.
FONT = {
    " ": "0000000000", "%": "2313086462", "(": "001c224100", ")": "0041221c00", "+": "08083e0808",
    ",": "0050300000", "-": "0808080808", ".": "0060600000", "/": "2010080402", ":": "0036360000",
    "=": "1414141414", "_": "4040404040", "#": "147f147f14", "|": "00007f0000",
    "0": "3e5149453e", "1": "00427f4000", "2": "4261514946", "3": "2141454b31", "4": "1814127f10",
    "5": "2745454539", "6": "3c4a494930", "7": "0171090503", "8": "3649494936", "9": "064949291e",
    "A": "7e1111117e", "B": "7f49494936", "C": "3e41414122", "D": "7f4141221c", "E": "7f49494941",
    "F": "7f09090901", "G": "3e4149497a", "H": "7f0808087f", "I": "00417f4100", "J": "2040413f01",
    "K": "7f08142241", "L": "7f40404040", "M": "7f020c027f", "N": "7f0408107f", "O": "3e4141413e",
    "P": "7f09090906", "Q": "3e4151215e", "R": "7f09192946", "S": "4649494931", "T": "01017f0101",
    "U": "3f4040403f", "V": "1f2040201f", "W": "3f4038403f", "X": "6314081463", "Y": "0708700807",
    "Z": "6151494543",
}


def encode(image):
    height, width, _ = image.shape
    rows = b"".join(b"\0" + image[y].tobytes() for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def nice(value):
    """A round step (1, 2 or 5 times a power of ten) not above ``value``."""
    power = 10 ** math.floor(math.log10(value))
    return next(m * power for m in (5, 2, 1) if m * power <= value * (1 + 1e-9))


def rainbow(t):
    """Blue, cyan, green, yellow, red."""
    stops = np.array([(40, 70, 190), (40, 180, 220), (80, 190, 90), (245, 215, 60), (205, 40, 35)], float)
    t = np.clip(np.nan_to_num(t), 0, 1) * 4
    low = np.minimum(t.astype(int), 3)
    return stops[low] + (stops[low + 1] - stops[low]) * (t - low)[..., None]


class Canvas:
    """A z-buffered drawing area seen along one direction."""

    def __init__(self, low, high, view=None, scale=2, right=RIGHT):
        self.flat, self.right = view is None, right
        d = np.array((0, 0, -1) if self.flat else view, float)
        d /= np.linalg.norm(d)
        up = np.array([0, 1.0, 0]) if abs(d[1]) < 0.95 else np.array([0, 0, -1.0])
        x = np.cross(d, up)
        x /= np.linalg.norm(x)
        self.axes = np.c_[x, np.cross(x, d), d]
        corners = np.array([[(low, high)[i][0], (low, high)[j][1], (low, high)[k][2]]
                            for i in (0, 1) for j in (0, 1) for k in (0, 1)], float) @ self.axes
        self.low, self.high = corners.min(0)[:2], corners.max(0)[:2]
        span = np.maximum(self.high - self.low, 1e-6)
        self.s = scale
        self.w, self.h = WIDTH * scale, HEIGHT * scale
        room = np.array([WIDTH - LEFT - right, HEIGHT - TOP - BOTTOM]) * scale
        self.k = float((room / (span * 1.08)).min())
        self.middle = (self.low + self.high) / 2
        self.centre = np.array([LEFT * scale + room[0] / 2, TOP * scale + room[1] / 2])
        self.image = np.full((self.h * self.w, 3), 255.0, np.float32)
        self.depth = np.full(self.h * self.w, np.inf)

    def pixels(self, points):
        q = np.atleast_2d(np.asarray(points, float)) @ self.axes
        return np.c_[(q[:, 0] - self.middle[0]) * self.k + self.centre[0],
                     self.centre[1] - (q[:, 1] - self.middle[1]) * self.k], q[:, 2]

    def _put(self, xy, z, colour, test=True):
        p = np.floor(xy).astype(int)
        ok = ((p >= 0) & (p < (self.w, self.h))).all(1)
        self._write(p[ok, 1] * self.w + p[ok, 0], z[ok], colour[ok], test)

    def _write(self, at, z, colour, test=True):
        if test and len(at):
            near = z < self.depth[at]
            at, z, colour = at[near], z[near], colour[near]
            # With repeated pixels the last write stays, so write the nearest last.
            order = np.argsort(-z, kind="stable")
            at, colour = at[order], colour[order]
            self.depth[at] = z[order]
        self.image[at] = colour

    def triangles(self, points, faces, colours, edges=None):
        """``colours``: one per triangle, or one per corner (n, 3, 3). ``edges``: which sides to draw."""
        if not len(faces):
            return
        xy, z = self.pixels(points)
        v = np.concatenate([xy[faces], z[faces][..., None]], axis=2)
        colours = np.asarray(colours, float)
        if colours.ndim == 2:
            colours = np.repeat(colours[:, None], 3, axis=1)
        if self.flat:
            shade = np.ones(len(faces))
        else:
            model = np.asarray(points, float)[faces]
            normal = np.cross(model[:, 1] - model[:, 0], model[:, 2] - model[:, 0])
            normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-30)[:, None]
            shade = 0.45 + 0.55 * np.abs(normal @ self.axes[:, 2])
        inside = ((v[..., 0].max(1) >= 0) & (v[..., 0].min(1) < self.w)
                  & (v[..., 1].max(1) >= 0) & (v[..., 1].min(1) < self.h))
        self._fill(v[inside], colours[inside] * shade[inside, None, None])
        if edges is not None:
            pull = 1e-3 * max(float(np.ptp(z)), 1e-9)
            sides = np.concatenate([v[inside][:, (i, (i + 1) % 3)][edges[inside][:, i]] for i in range(3)])
            if len(sides):
                self._segments(sides[:, 0] - (0, 0, pull), sides[:, 1] - (0, 0, pull), (60, 78, 90), 1)

    def _fill(self, v, colours):
        """Scan-line fill: every covered pixel centre once, with linear depth and colour."""
        a, b, c = v[:, 0], v[:, 1], v[:, 2]
        area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        top = np.maximum(np.ceil(v[..., 1].min(1) - 0.5), 0).astype(int)
        end = np.minimum(np.floor(v[..., 1].max(1) - 0.5), self.h - 1).astype(int)
        keep = (np.abs(area) > 1e-9) & (end >= top)
        v, colours, area, top, rows = v[keep], colours[keep], area[keep], top[keep], (end - top + 1)[keep]
        for part in np.array_split(np.arange(len(v)), max(1, int(rows.sum()) // 400_000)):
            if not len(part):
                continue
            count = rows[part]
            which = np.repeat(part, count)
            y = np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count) + top[which]
            middle = y + 0.5
            left, right = np.full(len(y), np.inf), np.full(len(y), -np.inf)
            for i in range(3):
                p, q = v[which, i], v[which, (i + 1) % 3]
                rise = q[:, 1] - p[:, 1]
                with np.errstate(divide="ignore", invalid="ignore"):
                    t = (middle - p[:, 1]) / rise
                    x = p[:, 0] + t * (q[:, 0] - p[:, 0])
                hit = (rise != 0) & (t >= 0) & (t <= 1)
                left[hit] = np.minimum(left[hit], x[hit])
                right[hit] = np.maximum(right[hit], x[hit])
            good = np.isfinite(left)
            which, y, left, right = which[good], y[good], left[good], right[good]
            first = np.maximum(np.ceil(left - 0.5), 0).astype(int)
            wide = np.maximum(np.minimum(np.floor(right - 0.5), self.w - 1).astype(int) - first + 1, 0)
            for rows_part in np.array_split(np.arange(len(y)), max(1, int(wide.sum()) // 4_000_000)):
                n = wide[rows_part]
                row = np.repeat(rows_part, n)
                x = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + first[row]
                tri, line = which[row], y[row]
                p, q, r = v[tri, 0], v[tri, 1], v[tri, 2]
                cx, cy = x + 0.5 - p[:, 0], line + 0.5 - p[:, 1]
                w1 = (cx * (r[:, 1] - p[:, 1]) - (r[:, 0] - p[:, 0]) * cy) / area[tri]
                w2 = ((q[:, 0] - p[:, 0]) * cy - cx * (q[:, 1] - p[:, 1])) / area[tri]
                z = p[:, 2] + w1 * (q[:, 2] - p[:, 2]) + w2 * (r[:, 2] - p[:, 2])
                base = colours[tri, 0]
                tint = base + w1[:, None] * (colours[tri, 1] - base) + w2[:, None] * (colours[tri, 2] - base)
                self._write(line * self.w + x, z, tint)

    def _segments(self, a, b, colour, width, test=True):
        count = np.maximum(np.ceil(np.linalg.norm((b - a)[:, :2], axis=1)).astype(int), 1) + 1
        count = np.minimum(count, 20000)
        which = np.repeat(np.arange(len(a)), count)
        step = np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)
        t = step / np.repeat(np.maximum(count - 1, 1), count)
        x = a[which] + (b - a)[which] * t[:, None]
        colours = np.broadcast_to(np.asarray(colour, float), (len(x), 3))
        reach = range(-(width // 2), width - width // 2)
        for dx in reach:
            for dy in reach:
                self._put(x[:, :2] + (dx, dy), x[:, 2], colours, test)

    def line(self, points, colour=INK, width=3, over=False):
        xy, z = self.pixels(points)
        if len(xy) > 1:
            v = np.c_[xy, z - (1e-3 * max(1e-9, abs(float(np.ptp(self.high)))) + 1e-6)]
            self._segments(v[:-1], v[1:], colour, width, not over)

    def arrow(self, start, end, colour=RED, width=5):
        (a, b), _ = self.pixels([start, end])
        size = math.dist(a, b)
        if size < 4 * self.s:
            return
        d = (b - a) / size
        n = np.array([-d[1], d[0]])
        head = min(size * 0.5, 14 * self.s)
        tips = [a, b, b, b - d * head + n * head * 0.5, b, b - d * head - n * head * 0.5]
        v = np.c_[np.array(tips), np.zeros(6)]
        self._segments(v[::2], v[1::2], colour, width, test=False)

    def dots(self, points, colour=RED, size=7):
        xy, z = self.pixels(points)
        r = np.arange(-size, size + 1)
        gx, gy = np.meshgrid(r, r)
        m = gx ** 2 + gy ** 2 <= size ** 2
        for dx, dy in zip(gx[m], gy[m]):
            self._put(xy + (dx, dy), z - 1e6 if self.flat else z - 1e-2 * float(np.ptp(self.high)),
                      np.broadcast_to(np.asarray(colour, float), (len(xy), 3)))

    def text(self, x, y, text, colour=INK, size=2, box=None, anchor="left"):
        """Draw at final-image pixels (before the 2x reduction)."""
        size *= self.s
        x, y = int(x * self.s), int(y * self.s)
        wide = len(text) * 6 * size - size
        x -= {"left": 0, "middle": wide // 2, "right": wide}[anchor]
        image = self.image.reshape(self.h, self.w, 3)
        if box is not None:
            pad = 3 * self.s
            image[max(0, y - pad):y + 7 * size + pad, max(0, x - pad):x + wide + pad] = box
        for character in text.upper():
            for column, byte in enumerate(bytes.fromhex(FONT.get(character, FONT["#"]))):
                for row in range(7):
                    if byte >> row & 1:
                        left, top = x + column * size, y + row * size
                        if left >= 0 and top >= 0:
                            image[top:top + size, left:left + size] = colour
            x += 6 * size

    def label(self, point, text):
        (xy,), _ = self.pixels([point])
        x = min(max(xy[0] / self.s, LEFT + 10), WIDTH - 20)
        y = min(max(xy[1] / self.s - 7, TOP), HEIGHT - BOTTOM - 16)
        self.text(x, y, text, size=2, box=(255, 255, 225), anchor="middle")

    def grid(self):
        """Millimetre lines and numbers for a flat view."""
        reach = np.array([self.w, self.h]) / self.k / 2
        step = nice(float(min(reach) * 2 / 5))
        image = self.image.reshape(self.h, self.w, 3)
        for axis in (0, 1):
            lowest = self.middle[axis] - 2 * reach[axis]
            ticks = np.arange(math.ceil(lowest / step), math.floor((self.middle[axis] + 2 * reach[axis]) / step) + 1) * step
            for value in ticks:
                point = [0.0, 0.0, 0.0]
                point[axis] = value
                point[1 - axis] = self.middle[1 - axis]
                (xy,), _ = self.pixels([point])
                at, text = int(xy[axis]), f"{value:g}" if abs(value) > step * 1e-6 else "0"
                if axis == 0 and LEFT * self.s <= at < self.w - self.right * self.s:
                    image[TOP * self.s:self.h - BOTTOM * self.s, at:at + self.s] = GRID
                    self.text(at / self.s, HEIGHT - BOTTOM + 8, text, GREY, anchor="middle")
                if axis == 1 and TOP * self.s <= at < self.h - BOTTOM * self.s:
                    image[at:at + self.s, LEFT * self.s:self.w - self.right * self.s] = GRID
                    self.text(LEFT - 6, at / self.s - 7, text, GREY, anchor="right")
        self.text(WIDTH - self.right, HEIGHT - 16, "X MM", GREY, anchor="right")
        self.text(6, 6, "Y MM", GREY)

    def axes3d(self):
        origin = np.array([46.0, HEIGHT - 60.0])
        for name, colour, axis in (("X", RED, 0), ("Y", GREEN, 1), ("Z", (40, 80, 190), 2)):
            d = np.array([self.axes[axis, 0], -self.axes[axis, 1]])
            if np.linalg.norm(d) < 0.1:
                continue
            end = origin + d * 34
            a, b = np.r_[origin * self.s, 0][None], np.r_[end * self.s, 0][None]
            self._segments(a, b, colour, 3, test=False)
            self.text(*(origin + d * 46 - (5, 7)), name, colour)
        length = nice((self.w / self.k) / 5)
        right, y = WIDTH - 40, HEIGHT - 24
        start = np.array([[(right - length * self.k / self.s) * self.s, y * self.s, 0.0]])
        self._segments(start, np.array([[right * self.s, y * self.s, 0.0]]), INK, 4, test=False)
        self.text(right, y - 20, f"{length:g} MM", anchor="right")

    def bar(self, low, high, name):
        image = self.image.reshape(self.h, self.w, 3)
        x, y, w, h = WIDTH - 150, 46, 18, 240
        image[(y - 36) * self.s:(y + h + 12) * self.s, (x - 10) * self.s:(WIDTH - 4) * self.s] = 255
        image[y * self.s:(y + h) * self.s, x * self.s:(x + w) * self.s] = rainbow(np.linspace(1, 0, h * self.s))[:, None]
        self.text(x, y - 32, name)
        for i in range(5):
            value = high - (high - low) * i / 4
            self.text(x + w + 8, y + h * i / 4 - 7, f"{value:.3g}")

    def png(self):
        s = self.s
        small = self.image.reshape(HEIGHT, s, WIDTH, s, 3).mean(axis=(1, 3))
        return encode(np.clip(small + 0.5, 0, 255).astype(np.uint8))


def fan(cells):
    """Triangles of polygon cells and which of their sides are real cell sides."""
    faces, edges = [], []
    for cell in cells:
        last = len(cell) - 2
        for i in range(1, len(cell) - 1):
            faces.append((cell[0], cell[i], cell[i + 1]))
            edges.append((i == 1, True, i == last))
    return np.array(faces, int).reshape(-1, 3), np.array(edges, bool).reshape(-1, 3)


def canvas(points, flat, view, region, right=RIGHT):
    points = np.asarray(points, float).reshape(-1, 3)
    if not len(points):
        raise ValueError("There is no geometry to draw yet.")
    low, high = points.min(0), points.max(0)
    if region is not None:
        if not flat:
            raise ValueError("A region can be chosen only for a 2D picture. Use a view direction for 3D.")
        x0, y0, x1, y1 = region
        if not (x1 > x0 and y1 > y0):
            raise ValueError("Give the region as x0, y0, x1, y1 with x1 > x0 and y1 > y0.")
        low, high = np.array([x0, y0, 0.0]), np.array([x1, y1, 0.0])
    if view not in VIEWS:
        raise ValueError("Choose a view: " + ", ".join(VIEWS) + ".")
    result = Canvas(low, high, None if flat else VIEWS[view], right=right)
    if flat:
        result.grid()
    return result


def model(setup, display, *, view="iso", region=None):
    """The section or 3D model with numbered parts and prescribed motions."""
    from packages.engineering import motion

    flat = setup.dimension == "2D"
    items = display["primitives"]
    pic = canvas([p for item in items for p in item["points"]], flat, view, region)
    number = {c.id: i for i, c in enumerate(setup.components)}
    disabled = {c.id for c in setup.components if c.disabled}
    centres = {}
    for item in items:
        index = number.get(item["component"], 0)
        colour = PALETTE[index % len(PALETTE)]
        ink = INK
        if item["component"] in disabled:
            colour = ink = np.array((206, 210, 212.0))
        points = np.asarray(item["points"], float)
        if item["component"] not in centres or item["kind"] == "face":
            centres.setdefault(item["component"], []).append(points.mean(0))
        if item["kind"] == "face":
            if item["entity"].startswith(("clip-panel", "otr-", "panel")):
                colour = np.array((188, 196, 202.0))
            faces, _ = fan(item["cells"])
            pic.triangles(points, faces, np.repeat(colour[None], len(faces), 0))
        else:
            filled = any(f.component == item["component"] and not f.cavity for f in setup.faces)
            for cell in item["cells"]:
                pic.line(points[cell], ink if filled else colour * (1 if item["component"] in disabled else 0.7), 3 if filled else 6)
    if flat:
        boxes = {}
        for item in items:
            boxes.setdefault(item["component"], []).extend(item["points"])
        moves = {"moving_panel": motion.resolve(setup.motion, setup.schema_version)}
        if setup.analysis.mode == "body_then_door":
            moves["vehicle_body"] = motion.resolve(setup.motion.body, setup.schema_version, body=True)
        for component in setup.components:
            if component.id not in boxes:
                continue
            box = np.asarray(boxes[component.id], float)
            middle = (box.min(0) + box.max(0)) / 2
            move = moves.get(component.role)
            if move and not component.disabled:
                pic.arrow(middle, middle + (*move["delta"][:2], 0))
            pic.label(middle, str(number[component.id] + 1))
    else:
        pic.axes3d()
    return pic.png()


def _sides(kind):
    """Corner positions of the outside faces of a solid element type."""
    from services.welt_exports import BRICK, WEDGE

    for name, sides in (("C3D8", BRICK), ("C3D20", BRICK), ("C3D6", WEDGE), ("C3D15", WEDGE),
                        ("C3D4", TETRA), ("C3D10", TETRA)):
        if kind.startswith(name):
            return sides
    return None


def _mesh_cells(elements, key):
    skin, shells, lines = {}, [], []
    for element in elements:
        nodes = element[key]
        corners = _sides(element["type"])
        if corners:
            for corner in corners:
                face = tuple(nodes[k] for k in corner)
                name = tuple(sorted(face))
                if name in skin:
                    del skin[name]
                else:
                    skin[name] = (face, element)
        elif len(nodes) == 2:
            lines.append((tuple(nodes), element))
        elif element["type"].startswith(("R2", "B2", "T2")):
            continue
        else:
            count = 3 if len(nodes) in (3, 6) else 4
            shells.append((tuple(nodes[:count]), element))
    return [*skin.values(), *shells], lines


def mesh(data, fixed=(), *, view="iso", region=None):
    """Elements by part, with the fixed nodes in red."""
    labels = {n["id"]: i for i, n in enumerate(data["nodes"])}
    points = np.array([(*n["xyz"], 0.0)[:3] for n in data["nodes"]], float)
    flat = not any(e["type"].startswith(("C3D", "R3D")) for e in data["elements"])
    pic = canvas(points, flat, view, region)
    parts = {name: i for i, name in enumerate(dict.fromkeys(e.get("component") or "" for e in data["elements"]))}
    cells, lines = _mesh_cells(data["elements"], "nodes")
    faces, edges, colours = [], [], []
    for face, element in cells:
        index = parts[element.get("component") or ""]
        triangles, sides = fan([[labels[n] for n in face]])
        faces.extend(triangles)
        edges.extend(sides)
        colours.extend([PALETTE[index % len(PALETTE)]] * len(triangles))
    if faces:
        pic.triangles(points, np.array(faces), np.array(colours), np.array(edges, bool))
    for (a, b), element in lines:
        pic.line(points[[labels[a], labels[b]]], PALETTE[parts[element.get("component") or ""] % len(PALETTE)] * 0.7, 6)
    chosen = [labels[n] for n in fixed if n in labels]
    if chosen:
        pic.dots(points[chosen])
    if not flat:
        pic.axes3d()
    return pic.png()


def result(index, frame, field, values, *, unit="", scale=1.0, view="iso", region=None, limits=None):
    """The deformed shape coloured by one field. ``values``: (instance, node or element) -> number."""
    flat = index["dimension"] == "2D"
    all_points, drawings = [], []
    for instance in index["instances"]:
        shifts = {row[0]: row[1:] for row in (frame.get("displacements") or {}).get(instance["name"], [])}
        labels, points = {}, []
        for n, *xyz in instance["nodes"]:
            u = [*shifts.get(n, ()), 0.0, 0.0, 0.0][:3]
            labels[n] = len(points)
            points.append([a + b * scale for a, b in zip([*xyz, 0.0][:3], u)])
        drawings.append((instance, labels, np.array(points, float).reshape(-1, 3)))
        all_points.extend(points)
    pic = canvas(all_points, flat, view, region, right=170)  # The colour bar stands beside the shape.
    numbers = list(values["values"].values())
    low, high = limits or ((min(numbers), max(numbers)) if numbers else (0.0, 1.0))
    if high - low < 1e-30:
        high = low + (abs(low) or 1.0) * 1e-6
    for instance, labels, points in drawings:
        cells, lines = _mesh_cells(instance["elements"], "connectivity")
        faces, edges, colours = [], [], []
        for face, element in cells:
            triangles, sides = fan([[labels[n] for n in face]])
            by_triangle = []
            for i in range(1, len(face) - 1):
                corner = (face[0], face[i], face[i + 1])
                keys = [(instance["name"], n if values["nodal"] else element["label"]) for n in corner]
                found = [values["values"].get(k) for k in keys]
                by_triangle.append([
                    (200, 206, 211) if v is None else tuple(rainbow(np.array((v - low) / (high - low))))
                    for v in found])
            faces.extend(triangles)
            edges.extend(sides)
            colours.extend(by_triangle)
        if faces:
            many = len(faces) > 60000
            pic.triangles(points, np.array(faces), np.array(colours, float), None if many else np.array(edges, bool))
        for (a, b), _ in lines:
            pic.line(points[[labels[a], labels[b]]], INK, 5)
    if not flat:
        pic.axes3d()
    pic.bar(low, high, field.upper() + (f" {unit}" if unit else ""))
    return pic.png()


def surface(bodies, *, view="iso", edges=True):
    """Triangles of a STEP part: the CAD shape, or the outside of its mesh."""
    points = [p for body in bodies for p in body["points"]]
    pic = canvas(points, False, view, None)
    for i, body in enumerate(bodies):
        faces = np.asarray(body["faces"], int).reshape(-1, 3)
        pic.triangles(np.asarray(body["points"], float), faces,
                      np.repeat(PALETTE[i % len(PALETTE)][None], len(faces), 0),
                      np.ones((len(faces), 3), bool) if edges else None)
    pic.axes3d()
    return pic.png()
