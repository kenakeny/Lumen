"""Scene lighting: a soft ambient fill plus a directional 'sun' so the dungeon
geometry reads with some shading."""

from panda3d.core import AmbientLight, DirectionalLight


def setup_lighting(render):
    """Attach ambient + directional lights to ``render``. Returns the two light
    NodePaths in case the caller wants to tweak or remove them later."""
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
