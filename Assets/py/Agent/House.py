# House genome: a cube of voxels. A voxel is solid (True) or empty (False).
import math

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from scipy import ndimage
from scipy.spatial import ConvexHull

HOUSE_SIZE = 64
HOUSE_SIZE_M = 4.0                       # Side of the grid, in metres.
VOXEL_SIZE_M = HOUSE_SIZE_M / HOUSE_SIZE

# Wind model, as in the Unity WindSettings.
AIR_DENSITY = 1.225     # kg/m³.
GROUND_FRICTION = 0.6   # Static friction coefficient between the house and the ground.
GRAVITY = 9.81          # m/s².
WINDWARD_CP = 0.8       # Pressure coefficient on an exposed face that points into the wind.
CROSSWIND_CP = -0.7     # Pressure coefficient on a face parallel to the wind (side walls, flat roofs).
LEEWARD_CP = -0.3       # Pressure coefficient on a face that points away from the wind, or that is shadowed.

# Mass of the house for each m³ of its volume, in kg/m³, when plot gets no mass.
MASS_PER_VOLUME = 150.0
# Mass of 1 unit of wood in a house, in kg.
MASS_PER_WOOD = 150.0
# Range of the wood in a house, as parts of wood_needed, that is correct at the end of the year.
MIN_WOOD_PERCENT = 0.2
MAX_WOOD_PERCENT = 2.0
# A house with less wood (low) or more wood (high) than this range at the end of the year gets a fitness
# of 0.
KILL_LOW_WOOD_HOUSE = True
KILL_HIGH_WOOD_HOUSE = True
# Brightness of the faces that look along -x, +x, -y, +y, -z, +z in the plots. The y axis is up.
FACE_LIGHT = (0.70, 0.85, 0.45, 1.00, 0.60, 0.80)

# Interior of the first generation, in voxels. 1/8 of the grid is 8 m³ in a 4 m cube, as in Unity.
MIN_INTERIOR = HOUSE_SIZE ** 3 // 8

# Gaussian blobs in the field of a random house of the first generation.
BLOB_COUNT = 4
# Blur of the field of a crossover child, in voxels. Zero gives no blur.
CROSSOVER_SMOOTHING = 1.0

# Maximum number of attempts to generate a random house with enough interior.
_MAX_ATTEMPTS = 100


class House:
    """Grid of HOUSE_SIZE^3 voxels, indexed grid[x, y, z]. The y axis is up, and y = 0 is the ground."""

    def __init__(self, grid):
        grid = np.asarray(grid, dtype=bool)
        if grid.shape != (HOUSE_SIZE,) * 3:
            raise ValueError(f"Grid shape must be {(HOUSE_SIZE,) * 3}, not {grid.shape}.")
        self.grid = grid

    @staticmethod
    def blobs(rng, blob_count=BLOB_COUNT, min_interior=MIN_INTERIOR):
        """A smooth random shape with at least min_interior voxels of closed interior.

        The field is a sum of Gaussian blobs. The shape is the set of voxels with the highest field
        values. Its voxel count is random, from min_interior to the full grid. A shape with less
        interior is replaced.
        """
        size = HOUSE_SIZE ** 3
        house = None
        for _ in range(_MAX_ATTEMPTS):
            field = _blob_field(rng, blob_count).ravel()
            count = int(rng.integers(min_interior, size + 1))
            genes = np.zeros(size, dtype=bool)
            genes[np.argpartition(-field, count - 1)[:count]] = True
            house = House(genes.reshape((HOUSE_SIZE,) * 3))
            if house.interior_count >= min_interior:
                break
        return house

    @property
    def solid_count(self):
        return int(self.grid.sum())

    @property
    def interior_count(self):
        return int(self.interior().sum())

    def shape(self):
        """Returns the outer shape of the built house, as a grid of bool.

        The build keeps the largest part, puts it on the ground, and fills the air that the outside air
        cannot reach.
        """
        return _fill_cavities(_on_ground(_largest_part(self.grid)))

    def interior(self):
        """Returns the closed interior of the built house: the shape without its walls of 1 voxel."""
        return _hollow(self.shape())

    def surface(self):
        """Returns the voxels next to the surface: the solid voxels with an empty neighbor, and the empty
        voxels with a solid neighbor. The space outside the grid is empty."""
        solid_side = self.grid & ~ndimage.binary_erosion(self.grid, border_value=0)
        empty_side = ndimage.binary_dilation(self.grid) & ~self.grid
        return solid_side | empty_side

    def mutate(self, rng, rate=None):
        """Flips each surface voxel with the probability rate. The default rate gives 1 flip on average."""
        surface = self.surface()
        if rate is None:
            rate = 1.0 / max(int(surface.sum()), 1)
        return House(self.grid ^ (surface & (rng.random(self.grid.shape) < rate)))

    def volume(self):
        """Returns the volume in m³ of the built house (see shape)."""
        return int(self.shape().sum()) * VOXEL_SIZE_M ** 3

    def wood_needed(self):
        """Returns the wood that gives the house its full mass, MASS_PER_VOLUME * volume."""
        return MASS_PER_VOLUME * self.volume() / MASS_PER_WOOD

    def wood_check(self, wood):
        """Returns "low", "ok" or "high": the wood of the house compared to the range from
        MIN_WOOD_PERCENT * wood_needed to MAX_WOOD_PERCENT * wood_needed."""
        needed = self.wood_needed()
        if wood < MIN_WOOD_PERCENT * needed:
            return "low"
        if wood > MAX_WOOD_PERCENT * needed:
            return "high"
        return "ok"

    def wind_safety_factors(self, direction_degrees, speed, mass):
        """Returns the safety factor of the built house for each failure mode, as a dict with the keys
        "sliding", "uplift" and "overturning".

        The wind blows toward direction_degrees, around the vertical axis: 0 is +x, 90 is +z. speed is
        in m/s and mass in kg. A safety factor is the dynamic pressure that makes the house fail, divided
        by the dynamic pressure of the wind: the house fails if the smallest factor is less than 1.
        Each face gets the static pressure q * Cp, with q = 0.5 * AIR_DENSITY * speed^2.
        """
        solid = self.shape()
        if not solid.any():
            return {"sliding": 0.0, "uplift": 0.0, "overturning": 0.0}
        angle = math.radians(direction_degrees)
        direction = np.array([math.cos(angle), 0.0, math.sin(angle)])

        centers, normals = _faces(solid)
        exposure = normals @ -direction
        windward = exposure > 0.0
        windward[windward] = ~_shadowed(solid, centers[windward], normals[windward], direction)
        target = np.where(windward, WINDWARD_CP, LEEWARD_CP)
        cp = CROSSWIND_CP + (target - CROSSWIND_CP) * exposure ** 2

        # Force and torque about the origin for a dynamic pressure of 1 Pa. Positive y is up.
        face_forces = -(cp * VOXEL_SIZE_M ** 2)[:, None] * normals
        positions = centers * VOXEL_SIZE_M
        force = face_forces.sum(axis=0)
        torque = np.cross(positions, face_forces).sum(axis=0)
        weight = mass * GRAVITY
        center_of_mass = (np.argwhere(solid).mean(axis=0) + 0.5) * VOXEL_SIZE_M

        wind_pressure = 0.5 * AIR_DENSITY * speed * speed
        critical = {
            "sliding": _sliding_pressure(force, weight),
            "uplift": weight / force[1] if force[1] > 0.0 else math.inf,
            "overturning": _overturning_pressure(solid, force, torque, weight, center_of_mass),
        }
        if wind_pressure <= 0.0:
            return {mode: math.inf for mode in critical}
        return {mode: float(pressure / wind_pressure) for mode, pressure in critical.items()}

    @staticmethod
    def crossover(a, b, rng, t=None, smoothing=CROSSOVER_SMOOTHING):
        """Returns a shape between the two parents: the interpolation of their signed distance fields.

        The two parents first move on x and z until their centers are at the same point. Thus the child
        is a mean of the two shapes, not of their positions. t = 0 gives parent a, and t = 1 gives
        parent b, at that point. The default t is random in [0, 1].
        A Gaussian blur of the interpolated field, with the standard deviation smoothing in voxels,
        removes the small steps of the surface. Zero gives no blur.
        """
        if t is None:
            t = rng.random()
        grid_a, grid_b = _aligned(a.grid, b.grid)
        field = (1.0 - t) * _signed_distance(grid_a) + t * _signed_distance(grid_b)
        if smoothing > 0.0:
            field = ndimage.gaussian_filter(field, smoothing, mode="nearest")
        return House(_crop(field < 0.0))

    def plot(self, cut=None, wind=None, mass=None, wood=None):
        """3D view of the built house, and a vertical cut at z = cut that shows the walls and the interior.

        wind is (direction in degrees, speed in m/s), with the direction where the wind blows to: 0 is +x,
        90 is +z. With a wind, the views show the wind and the title shows the safety factors of the house.
        wood is the wood in the house: the view shows it, and the default mass is MASS_PER_WOOD * wood.
        Without wood, the default mass is MASS_PER_VOLUME * the volume of the house.
        """
        shape = self.shape()
        interior = self.interior()
        quads, light = _face_quads(shape)
        quads = quads[:, :, [0, 2, 1]]  # Matplotlib draws z up.

        fig = plt.figure(figsize=(14, 6))
        ax = fig.add_subplot(1, 2, 1, projection="3d")
        colors = np.outer(light, (0.85, 0.65, 0.45))
        ax.add_collection3d(Poly3DCollection(quads, facecolors=colors, edgecolors="none"))
        ax.set(xlim=(0, HOUSE_SIZE), ylim=(0, HOUSE_SIZE), zlim=(0, HOUSE_SIZE), xlabel="x", ylabel="z",
               zlabel="y")
        ax.set_box_aspect((1, 1, 1))
        title = f"{self}, interior {interior.sum()} voxels\nVolume {self.volume():.1f} m³"
        if wood is not None:
            title += (f", wood {wood:.1f} / {self.wood_needed():.1f} needed "
                      f"({wood / self.wood_needed():.0%}, {self.wood_check(wood)})")
        ax.set_title(title)

        if cut is None:
            cut = HOUSE_SIZE // 2
        section = shape[:, :, cut].astype(int) + interior[:, :, cut]  # 0 air, 1 wall, 2 interior
        ax2 = fig.add_subplot(1, 2, 2)
        ax2.imshow(section.T, origin="lower", cmap=ListedColormap(["white", "saddlebrown", "khaki"]),
                   vmin=0, vmax=2)
        ax2.set(xlabel="x", ylabel="y", title=f"Cut at z = {cut}: walls (brown), interior (yellow)")

        if wind is not None:
            direction, speed = wind
            if mass is None and wood is not None:
                mass = MASS_PER_WOOD * wood
            elif mass is None:
                mass = MASS_PER_VOLUME * self.volume()
            factors = self.wind_safety_factors(direction, speed, mass)
            dx, dz = math.cos(math.radians(direction)), math.sin(math.radians(direction))
            label = f"wind {speed:.0f} m/s, {direction:.0f}°"

            # The arrow goes through the center of the grid, above the top of the grid.
            middle, length = 0.5 * HOUSE_SIZE, 0.6 * HOUSE_SIZE
            ax.computed_zorder = False  # Draw the arrow over the house.
            ax.quiver(middle - 0.5 * length * dx, middle - 0.5 * length * dz, 1.05 * HOUSE_SIZE,
                      length * dx, length * dz, 0.0, color="tab:blue", linewidth=3, arrow_length_ratio=0.3,
                      zorder=10)
            ax.text2D(0.02, 0.95, label, transform=ax.transAxes, color="tab:blue")
            # The cut shows only the x part of the wind.
            if abs(dx) > 1e-6:
                ax2.annotate("", xy=(middle + 0.4 * length * dx, 0.9 * HOUSE_SIZE),
                             xytext=(middle - 0.4 * length * dx, 0.9 * HOUSE_SIZE),
                             arrowprops=dict(arrowstyle="->", color="tab:blue", lw=2))
            ax2.text(0.02, 0.95, label, transform=ax2.transAxes, color="tab:blue", va="top")

            weakest = min(factors, key=factors.get)
            result = "fails" if factors[weakest] < 1.0 else "resists"
            parts = ", ".join(f"{mode} {value:.2f}" for mode, value in factors.items())
            fig.suptitle(f"Safety factors ({mass:.0f} kg): {parts}. The house {result} ({weakest} first).")
        plt.tight_layout()
        plt.show()

    def __repr__(self):
        return f"House({self.solid_count} / {self.grid.size} solid voxels)"

def _face_quads(solid):
    """Returns the quads (Q, 4, 3) between solid and empty voxels, and the brightness of each quad."""
    padded = np.pad(solid, 1)
    quads, light = [], []
    for axis in range(3):
        u, v = [a for a in range(3) if a != axis]
        square = np.zeros((4, 3))
        square[:, u] = (0, 1, 1, 0)
        square[:, v] = (0, 0, 1, 1)
        for side in (0, 1):
            neighbor = np.roll(padded, -1 if side else 1, axis=axis)[1:-1, 1:-1, 1:-1]
            voxels = np.argwhere(solid & ~neighbor).astype(float)
            voxels[:, axis] += side
            quads.append(voxels[:, None, :] + square[None, :, :])
            light.append(np.full(len(voxels), FACE_LIGHT[2 * axis + side]))
    return np.concatenate(quads), np.concatenate(light)


def _faces(solid):
    """Returns the center, in voxels, and the outward normal of each face between a solid voxel and the
    air. The faces on the ground are not included."""
    padded = np.pad(solid, 1)
    centers, normals = [], []
    for axis in range(3):
        for sign in (-1, 1):
            neighbor = np.roll(padded, -sign, axis=axis)[1:-1, 1:-1, 1:-1]
            voxels = np.argwhere(solid & ~neighbor).astype(float)
            if axis == 1 and sign == -1:
                voxels = voxels[voxels[:, 1] > 0]
            normal = np.zeros(3)
            normal[axis] = sign
            voxels += 0.5
            voxels[:, axis] += 0.5 * sign
            centers.append(voxels)
            normals.append(np.broadcast_to(normal, voxels.shape))
    return np.concatenate(centers), np.concatenate(normals)


def _shadowed(solid, centers, normals, direction, step=0.5):
    """Returns True for each face that another part of the house protects from the wind.

    A ray goes from the face toward the wind, from one voxel out of the face, by steps of step voxels.
    """
    positions = centers + normals
    shadowed = np.zeros(len(centers), dtype=bool)
    active = np.ones(len(centers), dtype=bool)
    size = solid.shape[0]
    while active.any():
        cells = np.floor(positions[active]).astype(int)
        inside = ((cells >= 0) & (cells < size)).all(axis=1)
        hit = np.zeros(len(cells), dtype=bool)
        hit[inside] = solid[tuple(cells[inside].T)]
        indices = np.flatnonzero(active)
        shadowed[indices[hit]] = True
        active[indices[hit | ~inside]] = False
        positions[active] -= step * direction
    return shadowed


def _sliding_pressure(force, weight):
    """Lowest dynamic pressure that makes the house slide. An upward force decreases the friction:
    the house slides when q * |horizontal force| > friction * (weight - q * vertical force)."""
    denominator = math.hypot(force[0], force[2]) + GROUND_FRICTION * force[1]
    return GROUND_FRICTION * weight / denominator if denominator > 0.0 else math.inf


def _overturning_pressure(solid, force, torque, weight, center_of_mass):
    """Lowest dynamic pressure that tips the house over an edge of its footprint. Zero if the center
    of mass is not above the footprint."""
    x, z = np.nonzero(solid[:, 0, :])
    corners = np.concatenate([np.column_stack([x + dx, z + dz]) for dx in (0, 1) for dz in (0, 1)])
    hull = corners[ConvexHull(corners).vertices] * VOXEL_SIZE_M
    center = hull.mean(axis=0)
    up = np.array([0.0, 1.0, 0.0])
    gravity = np.array([0.0, -weight, 0.0])
    critical = math.inf
    for a, b in zip(hull, np.roll(hull, -1, axis=0)):
        edge = b - a
        outward = np.array([edge[1], -edge[0]]) / np.hypot(*edge)
        if outward @ (a - center) < 0.0:
            outward = -outward
        pivot = np.array([a[0], 0.0, a[1]])
        axis = np.cross(up, [outward[0], 0.0, outward[1]])
        wind_moment = (torque - np.cross(pivot, force)) @ axis
        gravity_moment = np.cross(center_of_mass - pivot, gravity) @ axis
        if gravity_moment >= 0.0:
            return 0.0
        if wind_moment > 0.0:
            critical = min(critical, -gravity_moment / wind_moment)
    return critical


def _blob_field(rng, blob_count):
    """Sum of Gaussian blobs. The blob centers are in the lower half of the grid."""
    n = HOUSE_SIZE
    axis = np.arange(n) + 0.5
    field = np.zeros((n, n, n), dtype=np.float32)
    for _ in range(blob_count):
        cx, cy, cz = rng.random(3) * (n, 0.5 * n, n)
        radius = rng.uniform(n / 8, n / 3)
        weight = rng.uniform(0.5, 1.0)
        falloff = 1.0 / (2.0 * radius * radius)
        # The Gaussian is separable: exp(-(dx² + dy² + dz²) k) = exp(-dx² k) exp(-dy² k) exp(-dz² k).
        gx = np.exp(-((axis - cx) ** 2) * falloff)
        gy = np.exp(-((axis - cy) ** 2) * falloff)
        gz = np.exp(-((axis - cz) ** 2) * falloff)
        field += weight * gx[:, None, None] * gy[None, :, None] * gz[None, None, :]
    return field


def _center_xz(solid):
    """Mean x and z of the solid voxels. The center of the grid for an empty grid."""
    voxels = np.argwhere(solid)
    if len(voxels) == 0:
        return np.full(2, 0.5 * (solid.shape[0] - 1))
    return voxels[:, [0, 2]].mean(axis=0)


def _aligned(a, b):
    """Moves the two grids on x and z until their centers are at the mean of the two centers.

    The grids get a margin on x and z, thus no voxel goes out of the grid.
    """
    center_a, center_b = _center_xz(a), _center_xz(b)
    target = 0.5 * (center_a + center_b)
    shift_a = np.rint(target - center_a).astype(int)
    shift_b = np.rint(target - center_b).astype(int)
    margin = int(max(np.abs(shift_a).max(), np.abs(shift_b).max()))

    def move(grid, shift):
        grid = np.pad(grid, ((margin, margin), (0, 0), (margin, margin)))
        return np.roll(grid, (shift[0], shift[1]), axis=(0, 2))

    return move(a, shift_a), move(b, shift_b)


def _crop(solid):
    """Returns the HOUSE_SIZE^3 window of a grid with a margin on x and z, centered on the solid voxels."""
    size = solid.shape[0]
    if size == HOUSE_SIZE:
        return solid
    starts = []
    for axis in (0, 2):
        filled = np.flatnonzero(solid.any(axis=tuple(a for a in range(3) if a != axis)))
        middle = 0.5 * (filled[0] + filled[-1]) if len(filled) else 0.5 * (size - 1)
        starts.append(int(np.clip(np.rint(middle - 0.5 * (HOUSE_SIZE - 1)), 0, size - HOUSE_SIZE)))
    x, z = starts
    return solid[x:x + HOUSE_SIZE, :, z:z + HOUSE_SIZE]


def _signed_distance(solid):
    """Distance from each voxel to the surface: negative inside, positive outside. The space outside the
    grid is empty."""
    padded = np.pad(solid, 1)
    inside = ndimage.distance_transform_edt(padded)
    if padded.any():
        outside = ndimage.distance_transform_edt(~padded)
    else:
        outside = np.full(padded.shape, float(padded.shape[0]))
    return (outside - inside)[1:-1, 1:-1, 1:-1]


def _largest_part(solid):
    labels, count = ndimage.label(solid)
    if count <= 1:
        return solid.copy()
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    return labels == np.argmax(sizes)


def _on_ground(solid):
    """Moves the shape down until its lowest voxel is at y = 0."""
    layers = np.flatnonzero(solid.any(axis=(0, 2)))
    if layers.size == 0 or layers[0] == 0:
        return solid
    return np.roll(solid, -layers[0], axis=1)


def _fill_cavities(solid):
    """Fills the air that the outside air cannot reach. The ground closes the bottom."""
    with_ground = np.pad(solid, ((0, 0), (1, 0), (0, 0)), constant_values=True)
    return ndimage.binary_fill_holes(with_ground)[:, 1:, :]


def _hollow(solid):
    """Returns the voxels that are not walls. A voxel at the border of the grid is a wall."""
    with_ground = np.pad(solid, ((0, 0), (1, 0), (0, 0)), constant_values=True)
    return ndimage.binary_erosion(with_ground, border_value=0)[:, 1:, :]
