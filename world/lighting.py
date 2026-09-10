"""Scene lighting: a soft ambient fill, a directional 'sun', and a fixed-size
PointLight pool so dynamic entity glow stays cheap and never triggers Panda3D
shader recompilation on spawn/kill/pickup."""

from panda3d.core import AmbientLight, DirectionalLight, PointLight, Vec4
from config import PER_PIXEL_LIGHTING, MAX_DYNAMIC_LIGHTS


_OFF_COLOR = Vec4(0, 0, 0, 1)


def setup_lighting(render):
    """Attach ambient + directional lights to ``render``. Returns the two light
    NodePaths in case the caller wants to tweak or remove them later."""
    if PER_PIXEL_LIGHTING:
        # per-pixel via the shader generator, so the entities' point lights
        # cast visible glow pools instead of dying between vertices
        render.setShaderAuto()

    ambient = AmbientLight("ambient")
    ambient.setColor((0.3, 0.3, 0.3, 1))
    ambient_np = render.attachNewNode(ambient)
    render.setLight(ambient_np)

    sun = DirectionalLight("sun")
    sun.setColor((1, 1, 1, 1))
    sun_np = render.attachNewNode(sun)
    sun_np.setHpr(45, -45, 0)
    render.setLight(sun_np)

    return ambient_np, sun_np


class LightPool:
    """Fixed pool of PointLights attached once to ``render``.

    Each frame, ``update(focus_pos, sources)`` assigns the closest ``max_lights``
    glowing entities to the pooled lights and zeroes out any unused slots.
    Keeping the light count constant avoids per-spawn/kill shader recompiles.
    """

    def __init__(self, render, max_lights=MAX_DYNAMIC_LIGHTS):
        self.render = render
        self._slots = []
        for i in range(max_lights):
            light = PointLight(f"pooled_light_{i}")
            light.setColor(_OFF_COLOR)
            light.setAttenuation((1, 0.3, 0.5))
            np = render.attachNewNode(light)
            render.setLight(np)
            self._slots.append((light, np))

    def update(self, focus_pos, sources):
        """Assign the nearest ``(pos, color, attenuation)`` entries to the pool."""
        fx, fy = focus_pos.x, focus_pos.y
        ranked = sorted(
            sources,
            key=lambda s: (s[0].x - fx) ** 2 + (s[0].y - fy) ** 2,
        )
        for i, (light, np) in enumerate(self._slots):
            if i < len(ranked):
                pos, color, attenuation = ranked[i]
                np.setPos(pos)
                light.setColor(color)
                light.setAttenuation(attenuation)
            else:
                light.setColor(_OFF_COLOR)

    def destroy(self):
        for _, np in self._slots:
            self.render.clearLight(np)
            np.removeNode()
        self._slots.clear()
