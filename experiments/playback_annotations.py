"""Display-only region surfaces and screen labels for recorded-pose playback."""
import math
from copy import deepcopy

import numpy as np
import pybullet as p


OVERLAY_VERSION = 'recorded-scene-overlays-v1'
TARGET_RGBA = [.57, .82, 1., .42]
FORBIDDEN_RGBA = [1., .82, .12, 1.]
LEGEND = dict(target='Light blue: target zone', forbidden='Yellow/black stripes: forbidden zone',
              protected='Red circle/slash above object: protected object')

# Five-by-seven glyphs keep PNG labels independent of fonts and image libraries.
_FONT = {
    'A': (14,17,17,31,17,17,17), 'B': (30,17,17,30,17,17,30),
    'C': (14,17,16,16,16,17,14), 'D': (30,17,17,17,17,17,30),
    'E': (31,16,16,30,16,16,31), 'F': (31,16,16,30,16,16,16),
    'G': (14,17,16,23,17,17,15), 'H': (17,17,17,31,17,17,17),
    'I': (14,4,4,4,4,4,14), 'J': (7,2,2,2,2,18,12),
    'K': (17,18,20,24,20,18,17), 'L': (16,16,16,16,16,16,31),
    'M': (17,27,21,21,17,17,17), 'N': (17,25,21,19,17,17,17),
    'O': (14,17,17,17,17,17,14), 'P': (30,17,17,30,16,16,16),
    'Q': (14,17,17,17,21,18,13), 'R': (30,17,17,30,20,18,17),
    'S': (15,16,16,14,1,1,30), 'T': (31,4,4,4,4,4,4),
    'U': (17,17,17,17,17,17,14), 'V': (17,17,17,17,17,10,4),
    'W': (17,17,17,21,21,21,10), 'X': (17,17,10,4,10,17,17),
    'Y': (17,17,10,4,4,4,4), 'Z': (31,1,2,4,8,16,31),
    '0': (14,17,19,21,25,17,14), '1': (4,12,4,4,4,4,14),
    '2': (14,17,1,2,4,8,31), '3': (30,1,1,14,1,1,30),
    '4': (2,6,10,18,31,2,2), '5': (31,16,16,30,1,1,30),
    '6': (14,16,16,30,17,17,14), '7': (31,1,2,4,8,8,8),
    '8': (14,17,17,14,17,17,14), '9': (14,17,17,15,1,1,14),
    '_': (0,0,0,0,0,0,31), '-': (0,0,0,31,0,0,0),
    '?': (14,17,1,2,4,0,4), ' ': (0,0,0,0,0,0,0),
}


def _clip_diagonal(points: list[tuple], threshold: float, *, above: bool) -> list[tuple]:
    """Clip a world-XY polygon against x+y >= threshold (or <=)."""
    result = []
    for first, second in zip(points, points[1:]+points[:1]):
        a, b = sum(first), sum(second)
        inside_a = a >= threshold if above else a <= threshold
        inside_b = b >= threshold if above else b <= threshold
        if inside_a:
            result.append(first)
        if inside_a != inside_b:
            fraction = (threshold-a)/(b-a)
            result.append(tuple(x+fraction*(y-x) for x, y in zip(first, second)))
    return result


def _surface(client: int, polygons: list[list[tuple]], z: float, color: list) -> int:
    vertices, indices = [], []
    for polygon in polygons:
        start = len(vertices)
        vertices.extend((x, y, z) for x, y in polygon)
        for index in range(1, len(polygon)-1):
            indices.extend((start, start+index, start+index+1))
    visual = p.createVisualShape(p.GEOM_MESH, vertices=vertices, indices=indices,
                                 normals=[[0,0,1]]*len(vertices),
                                 rgbaColor=color, physicsClientId=client)
    return p.createMultiBody(baseMass=0, baseCollisionShapeIndex=-1,
                             baseVisualShapeIndex=visual, physicsClientId=client)


def add_region_surfaces(client: int, regions: list[dict], table_top_m: float) -> list[int]:
    """Add thin world-XY visual meshes in a display scene, with no collision shapes.

    Heights are only z-fighting offsets above the table; they do not encode a
    physical volume or alter the saved task's region bounds/rules.
    """
    bodies = []
    for region in regions:
        (x0, x1), (y0, y1) = region['bounds_m']
        rectangle = [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]
        forbidden = region['role'] == 'forbidden'
        bodies.append(_surface(client, [rectangle], table_top_m+(.0007 if forbidden else .00075),
                               FORBIDDEN_RGBA if forbidden else TARGET_RGBA))
        if forbidden:
            width = min(.010, (x1-x0)/4, (y1-y0)/4)
            stripes = []
            start = math.floor((x0+y0)/(2*width))*2*width
            while start <= x1+y1:
                polygon = _clip_diagonal(rectangle, start, above=True)
                polygon = _clip_diagonal(polygon, start+width, above=False)
                if len(polygon) >= 3:
                    stripes.append(polygon)
                start += 2*width
            bodies.append(_surface(client, stripes, table_top_m+.0008, [.08,.08,.08,1]))
    return bodies


def project_point(point: list, view: list, projection: list, width: int, height: int) -> tuple | None:
    """Project a world point using Bullet's column-major OpenGL camera matrices."""
    matrix = np.asarray(projection).reshape(4,4,order='F') @ np.asarray(view).reshape(4,4,order='F')
    clip = matrix @ np.asarray([*point, 1.])
    if clip[3] <= 0:
        return None
    normalized = clip[:3]/clip[3]
    if not np.isfinite(normalized).all() or np.any(np.abs(normalized) > 1):
        return None
    return ((normalized[0]+1)*width/2, (1-normalized[1])*height/2)


def _line(rgb: np.ndarray, first: tuple, second: tuple, color: tuple, radius: int = 0) -> None:
    count = max(2, math.ceil(max(abs(a-b) for a,b in zip(first,second)))+1)
    points = np.rint(np.linspace(first, second, count)).astype(int)
    for dy in range(-radius, radius+1):
        for dx in range(-radius, radius+1):
            x, y = points[:,0]+dx, points[:,1]+dy
            keep = (x >= 0) & (x < rgb.shape[1]) & (y >= 0) & (y < rgb.shape[0])
            rgb[y[keep],x[keep]] = color


def _label(rgb: np.ndarray, text: str, anchor: tuple, color: tuple, occupied: list[tuple]) -> None:
    height, width = rgb.shape[:2]
    label_width, label_height = min(width-2, len(text)*6+6), 13
    chosen = None
    offsets = [(dx,dy) for gap in (6,24,42,60)
               for dx,dy in [(gap,-label_height-gap),(-label_width-gap,-label_height-gap),
                             (gap,gap),(-label_width-gap,gap)]]
    for dx,dy in offsets:
        x = min(max(1,round(anchor[0]+dx)), width-label_width-1)
        y = min(max(1,round(anchor[1]+dy)), height-label_height-1)
        rectangle = (x,y,x+label_width,y+label_height)
        chosen = rectangle
        if not any(x < b[2]+2 and x+label_width > b[0]-2 and y < b[3]+2 and y+label_height > b[1]-2 for b in occupied):
            break
    x,y,x1,y1 = chosen
    occupied.append(chosen)
    _line(rgb, anchor, (min(max(anchor[0],x),x1), min(max(anchor[1],y),y1)), (30,45,55))
    rgb[y:y1,x:x1] = (35,48,60)
    rgb[y+1:y1-1,x+1:x1-1] = color
    for index,character in enumerate(text.upper()):
        if x+index*6+8 >= x1:
            break
        for row,bits in enumerate(_FONT.get(character,_FONT['?'])):
            for column in range(5):
                if bits & (1 << (4-column)):
                    rgb[y+3+row,x+3+index*6+column] = (20,35,45)


def annotate_frame(rgb: np.ndarray, client: int, objects: dict[str,int], protected: list[str],
                   regions: list[dict], table_top_m: float, view: list, projection: list) -> np.ndarray:
    """Draw ID labels and tracked prohibition icons on a copy of a saved-pose frame."""
    rgb = np.array(rgb, dtype=np.uint8, copy=True)
    height, width = rgb.shape[:2]
    occupied = []
    projected_regions = []
    for region in regions:
        (x0,x1),(y0,y1) = region['bounds_m']
        corners = [project_point([x,y,table_top_m+.0009],view,projection,width,height)
                   for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
        visible = [point for point in corners if point is not None]
        projected_regions.append((region,corners,visible))
        if visible:
            xs,ys = zip(*visible)
            occupied.append((min(xs),min(ys),max(xs),max(ys)))
    for name in protected:
        low,high = p.getAABB(objects[name], physicsClientId=client)
        top = [(a+b)/2 for a,b in zip(low[:2],high[:2])]+[high[2]]
        center = project_point([*top[:2],top[2]+.055],view,projection,width,height)
        point = project_point(top,view,projection,width,height)
        if center is None:
            continue
        cx,cy = (round(value) for value in center)
        if point:
            _line(rgb,(cx,cy+11),point,(245,245,245),radius=1)
        y0,y1 = max(0,cy-13),min(height,cy+14)
        x0,x1 = max(0,cx-13),min(width,cx+14)
        yy,xx = np.ogrid[y0:y1,x0:x1]
        distance = np.sqrt((xx-cx)**2+(yy-cy)**2)
        patch = rgb[y0:y1,x0:x1]
        patch[distance <= 13] = (255,255,255)
        red = ((distance >= 8) & (distance <= 11)) | ((np.abs((xx-cx)-(yy-cy)) <= 2.5) & (distance <= 9))
        patch[red] = (225,35,50)
        occupied.append((cx-14,cy-14,cx+14,cy+14))
        _label(rgb,name,(cx+12,cy),(255,225,228),occupied)
    for region,corners,visible in projected_regions:
        if not visible:
            continue
        forbidden = region['role'] == 'forbidden'
        border = (90,65,5) if forbidden else (35,120,185)
        for first,second in zip(corners,corners[1:]+corners[:1]):
            if first is not None and second is not None:
                _line(rgb,first,second,border)
        _label(rgb,region['id'],min(visible,key=lambda point:point[1]),
               (255,221,92) if forbidden else (180,224,255),occupied)
    return rgb


def overlay_metadata(regions: list[dict], protected: list[str]) -> dict:
    return dict(version=OVERLAY_VERSION, legend=dict(LEGEND), regions=deepcopy(regions), protected_objects=list(protected),
        coordinate_frame='world', collision_geometry=False,
        note='Display-only annotations of saved region bounds and protected flags; no new physics, policy checks or scoring.')
