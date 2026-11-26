"""Build an IFC4 model (ArchiCAD-ready) from arch.json + meshes.npz/meshes.json.
python3 make_ifc.py <out_dir> <out.ifc>
"""
import sys, os, json, math, time
import numpy as np
import ifcopenshell
import ifcopenshell.api as api
import ifcopenshell.guid
from ifcopenshell.util.shape_builder import ShapeBuilder
from shapely.geometry import Polygon

OUT = sys.argv[1]
IFC_PATH = sys.argv[2]
arch = json.load(open(os.path.join(OUT, 'arch.json')))
mj = json.load(open(os.path.join(OUT, 'meshes.json')))
npz = np.load(os.path.join(OUT, 'meshes.npz'))

f = api.run("project.create_file", version="IFC4")
proj = api.run("root.create_entity", f, ifc_class="IfcProject", name="Dom jednorodzinny z poddaszem użytkowym")
proj.Description = "Model 3D BIM wykonany na podstawie rysunku DWG (rzut parteru, rzut piętra, przekroje A-A, B-B)"
proj.LongName = "Одноквартирный дом с мансардой – 3D модель (IFC4)"
lu = api.run("unit.add_si_unit", f, unit_type="LENGTHUNIT")
au = api.run("unit.add_si_unit", f, unit_type="AREAUNIT")
vu = api.run("unit.add_si_unit", f, unit_type="VOLUMEUNIT")
pu = api.run("unit.add_si_unit", f, unit_type="PLANEANGLEUNIT")
api.run("unit.assign_unit", f, units=[lu, au, vu, pu])
model = api.run("context.add_context", f, context_type="Model")
body = api.run("context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW",
               parent=model)
B = ShapeBuilder(f)

site = api.run("root.create_entity", f, ifc_class="IfcSite", name="Działka")
building = api.run("root.create_entity", f, ifc_class="IfcBuilding", name="Budynek mieszkalny jednorodzinny")
api.run("aggregate.assign_object", f, products=[site], relating_object=proj)
api.run("aggregate.assign_object", f, products=[building], relating_object=site)
for p in (site, building):
    api.run("geometry.edit_object_placement", f, product=p)

LEVELS = arch["levels"]
STOREY_NAMES = {'FND': ('00 Fundamenty', -1.35), 'GF': ('01 Parter', 0.0), 'UF': ('02 Piętro (poddasze)', 2.80),
                'ROOF': ('03 Dach', 3.80)}
storeys = {}
for key, (nm, el) in STOREY_NAMES.items():
    s = api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name=nm)
    s.Elevation = el
    api.run("aggregate.assign_object", f, products=[s], relating_object=building)
    api.run("geometry.edit_object_placement", f, product=s, matrix=mat4((0, 0, el), 0) if False else None)
    storeys[key] = s


def mat4(loc=(0, 0, 0), rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    m[:3, 3] = loc
    return m


for key, (nm, el) in STOREY_NAMES.items():
    api.run("geometry.edit_object_placement", f, product=storeys[key], matrix=mat4((0, 0, el)))


def container(st):
    if st in ('SITE',):
        return site
    return storeys.get(st, storeys['GF'])


# ----------------------------------------------------------------------------
# styles
STYLES = {}


def style_for(key, name, color, alpha=1.0, rough=0.5, metal=0.0):
    if key in STYLES:
        return STYLES[key]
    st = api.run("style.add_style", f, name=name)
    attrs = {"SurfaceColour": {"Name": None, "Red": float(color[0]), "Green": float(color[1]), "Blue": float(color[2])},
             "Transparency": float(max(0.0, min(1.0, 1.0 - alpha))),
             "ReflectanceMethod": "METAL" if metal > 0.5 else "NOTDEFINED"}
    api.run("style.add_surface_style", f, style=st, ifc_class="IfcSurfaceStyleRendering", attributes=attrs)
    STYLES[key] = st
    return st


MATS = mj["materials"]
IFCMAT = {}


def ifc_material(key):
    if key in IFCMAT:
        return IFCMAT[key]
    md = MATS.get(key, dict(name=key, color=(0.8, 0.8, 0.8), alpha=1, rough=0.5, metal=0))
    m = api.run("material.add_material", f, name=md["name"])
    st = style_for(key, md["name"], md["color"], md["alpha"], md["rough"], md["metal"])
    api.run("style.assign_material_style", f, material=m, style=st, context=body)
    IFCMAT[key] = m
    return m


def generic_style(name, color, alpha=1.0):
    return style_for('g:' + name, name, color, alpha)


def add_pset(el, name, props):
    ps = api.run("pset.add_pset", f, product=el, name=name)
    api.run("pset.edit_pset", f, pset=ps, properties={k: v for k, v in props.items() if v is not None})


# ----------------------------------------------------------------------------
def extrude_profile(points2d, plane, a0, a1):
    """plane XY: (x,y) along z; YZ: (y,z) along x."""
    pts = [tuple(map(float, p)) for p in points2d]
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    curve = B.polyline(pts, closed=True)
    prof = B.profile(curve)
    if plane == 'XY':
        return B.extrude(prof, magnitude=float(a1 - a0), position=(0.0, 0.0, float(a0)))
    if plane == 'YZ':
        return B.extrude(prof, magnitude=float(a1 - a0), position=(float(a0), 0.0, 0.0),
                         position_z_axis=(1.0, 0.0, 0.0), position_x_axis=(0.0, 1.0, 0.0))


def assign_body(el, items, styles=None):
    rep = B.get_representation(body, items if isinstance(items, list) else [items])
    api.run("geometry.assign_representation", f, product=el, representation=rep)
    if styles:
        for it, st in zip(items if isinstance(items, list) else [items], styles if isinstance(styles, list) else [styles]):
            api.run("style.assign_item_style", f, item=it, style=st)
    return rep


def new_el(cls, name, st, ptype=None, desc=None, matrix=None):
    el = api.run("root.create_entity", f, ifc_class=cls, name=name, predefined_type=None)
    if ptype:
        try:
            el.PredefinedType = ptype
        except Exception:
            try:
                el.PredefinedType = 'USERDEFINED'
                if hasattr(el, 'ObjectType'):
                    el.ObjectType = ptype
            except Exception:
                pass
    if desc:
        el.Description = desc
    api.run("spatial.assign_container", f, products=[el], relating_structure=container(st))
    api.run("geometry.edit_object_placement", f, product=el, matrix=matrix if matrix is not None else np.eye(4))
    return el


handled = set()

# ----------------------------------------------------------------------------
# walls (parametric extrusions with layered material + openings)
WALL_EL = {}
for w in arch["walls"]:
    st = w["storey"]
    el = new_el("IfcWall", w["name"], st, w["ptype"], w.get("desc"))
    item = extrude_profile(w["prof"], 'YZ', w["x0"], w["x1"])
    face_key = w["out"] or w["inn"]
    assign_body(el, [item], [style_for(face_key, MATS.get(face_key, {}).get('name', face_key),
                                       MATS.get(face_key, {}).get('color', (0.85, 0.85, 0.85)))])
    if w.get("layers"):
        lset = api.run("material.add_material_set", f, name=f"Warstwy – {w['name']}", set_type="IfcMaterialLayerSet")
        for lname, th in w["layers"]:
            m = api.run("material.add_material", f, name=lname)
            ly = api.run("material.add_layer", f, layer_set=lset, material=m)
            ly.LayerThickness = th
        api.run("material.assign_material", f, products=[el], type="IfcMaterialLayerSet", material=lset)
    add_pset(el, "Pset_WallCommon", dict(IsExternal=bool(w["external"]), LoadBearing=bool(w["external"]),
                                         Reference="ZEW" if w["external"] else "WEW"))
    WALL_EL[w["name"]] = el
    handled.add(w["name"])

# openings
OPEN_FOR = {}
for w in arch["walls"]:
    for i, op in enumerate(w["openings"]):
        el = new_el("IfcOpeningElement", f"Otwór – {op['fill'] or w['name']}", w["storey"], "OPENING")
        e = 0.01
        x0, x1, y0, y1 = op["x0"], op["x1"], op["y0"], op["y1"]
        # extend through wall thickness
        if abs(x0 - w["x0"]) < 1e-4 and abs(x1 - w["x1"]) < 1e-4:
            x0 -= e; x1 += e
        if abs(y0 - w["y0"]) < 1e-4 and abs(y1 - w["y1"]) < 1e-4:
            y0 -= e; y1 += e
        item = extrude_profile([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'XY', op["z0"], op["z1"])
        assign_body(el, [item])
        api.run("feature.add_feature", f, feature=el, element=WALL_EL[w["name"]])
        if op["fill"]:
            OPEN_FOR[op["fill"]] = el

# slabs / footings
for s in arch["slabs"]:
    cls = s["ifc"]
    el = new_el(cls, s["name"], s["storey"], s["ptype"], s.get("desc"))
    item = extrude_profile(s["poly"], 'XY', s["z0"], s["z1"])
    md = MATS.get(s["mat"], {})
    assign_body(el, [item], [style_for(s["mat"], md.get('name', s["mat"]), md.get('color', (0.7, 0.7, 0.7)))])
    if s.get("layers"):
        lset = api.run("material.add_material_set", f, name=f"Warstwy – {s['name']}", set_type="IfcMaterialLayerSet")
        for lname, th in s["layers"]:
            m = api.run("material.add_material", f, name=lname)
            ly = api.run("material.add_layer", f, layer_set=lset, material=m)
            ly.LayerThickness = th
        api.run("material.assign_material", f, products=[el], type="IfcMaterialLayerSet", material=lset)
    else:
        api.run("material.assign_material", f, products=[el], type="IfcMaterial", material=ifc_material(s["mat"]))
    if cls == 'IfcSlab':
        add_pset(el, "Pset_SlabCommon", dict(IsExternal=s["ptype"] in ('BASESLAB', 'ROOF'), LoadBearing=True))
    handled.add(s["name"])

# roof (IfcRoof aggregating two pitched slabs)
roof = api.run("root.create_entity", f, ifc_class="IfcRoof", name="Dach dwuspadowy 40°", predefined_type="GABLE_ROOF")
roof.Description = "Dach dwuspadowy, kąt 40°, okap 40 cm, pokrycie blachą na rąbek stojący RAL 7016"
api.run("spatial.assign_container", f, products=[roof], relating_structure=storeys['ROOF'])
api.run("geometry.edit_object_placement", f, product=roof, matrix=np.eye(4))
rparts = []
for r in arch["roofs"]:
    el = api.run("root.create_entity", f, ifc_class="IfcSlab", name=r["name"], predefined_type="ROOF")
    api.run("geometry.edit_object_placement", f, product=el, matrix=np.eye(4))
    item = extrude_profile(r["prof"], 'YZ', r["x0"], r["x1"])
    assign_body(el, [item], [style_for('Metal_Roof', MATS['Metal_Roof']['name'], MATS['Metal_Roof']['color'])])
    lset = api.run("material.add_material_set", f, name=f"Warstwy – {r['name']}", set_type="IfcMaterialLayerSet")
    for lname, th in (("Blacha stalowa na rąbek stojący", 0.006), ("Łaty + kontrłaty (wentylacja)", 0.06),
                      ("Membrana wysokoparoprzepuszczalna", 0.001), ("Krokwie 8x20 + wełna mineralna", 0.20),
                      ("Wełna mineralna (ruszt)", 0.05), ("Folia paroizolacyjna + płyta g-k", 0.045)):
        m = api.run("material.add_material", f, name=lname)
        ly = api.run("material.add_layer", f, layer_set=lset, material=m)
        ly.LayerThickness = th
    api.run("material.assign_material", f, products=[el], type="IfcMaterialLayerSet", material=lset)
    add_pset(el, "Pset_SlabCommon", dict(IsExternal=True, LoadBearing=True, PitchAngle=40.16))
    rparts.append(el)
    handled.add(r["name"])
api.run("aggregate.assign_object", f, products=rparts, relating_object=roof)

# ----------------------------------------------------------------------------
# stair aggregate
stair = api.run("root.create_entity", f, ifc_class="IfcStair", name="Schody wewnętrzne dwubiegowe",
                predefined_type="QUARTER_TURN_STAIR")
stair.Description = "Schody zabiegowe ze spocznikiem: 16 podstopni x 17,5 cm = 280 cm, stopnie 26 cm, dąb"
api.run("spatial.assign_container", f, products=[stair], relating_structure=storeys['GF'])
api.run("geometry.edit_object_placement", f, product=stair, matrix=np.eye(4))
add_pset(stair, "Pset_StairCommon", dict(NumberOfRiser=16, NumberOfTreads=14, RiserHeight=0.175, TreadLength=0.26,
                                         IsExternal=False))
stair_parts = []

RECLASS = {'IfcRoof': ('IfcCovering', 'FLASHING'), 'IfcFlowTerminal': ('IfcSpaceHeater', 'RADIATOR'),
           'IfcGeographicElement': ('IfcGeographicElement', None)}

ELEMS = {}
t0 = time.time()
for o in mj["objects"]:
    if o["name"] in handled:
        continue
    cls, ptype = o["ifc_class"], o.get("ptype")
    if cls in RECLASS:
        cls, p2 = RECLASS[cls]
        ptype = p2 or ptype
    if cls == 'IfcGeographicElement' and ptype not in ('TERRAIN',):
        ptype = 'USERDEFINED' if ptype not in (None, 'NOTDEFINED') else None
    st = o["storey"]
    if st == 'Site' or o.get("collection", "").startswith('Site') and st == 'GF' and cls in ('IfcFurniture', 'IfcFurnishingElement'):
        pass
    M = mat4(o["loc"], o["rot"])
    in_stair = o["name"].startswith(('Bieg schodów', 'Spocznik', 'Balustrada biegu', 'Balustrada spocznika'))
    if in_stair:
        el = api.run("root.create_entity", f, ifc_class=cls, name=o["name"])
        try:
            el.PredefinedType = ptype
        except Exception:
            pass
        api.run("geometry.edit_object_placement", f, product=el, matrix=M)
        stair_parts.append(el)
    else:
        el = new_el(cls, o["name"], st, ptype, o.get("desc"), M)
    v = npz[o["key"] + "_v"].astype(np.float64)
    fa = npz[o["key"] + "_f"]
    mi = npz[o["key"] + "_m"]
    items, styles = [], []
    used_mats = []
    for slot in np.unique(mi):
        sel = fa[mi == slot]
        if len(sel) == 0:
            continue
        idx, inv = np.unique(sel.ravel(), return_inverse=True)
        pts = np.round(v[idx], 4)
        tris = (inv.reshape(-1, 3) + 1).tolist()
        pl = f.createIfcCartesianPointList3D(pts.tolist())
        fs = f.createIfcTriangulatedFaceSet(pl, None, None, tris, None)
        items.append(fs)
        mkey = o["slots"][slot] if slot < len(o["slots"]) and o["slots"][slot] else None
        md = MATS.get(mkey, dict(name='Domyślny', color=(0.8, 0.8, 0.8), alpha=1, rough=.5, metal=0))
        styles.append(style_for(mkey or 'default', md["name"], md["color"], md["alpha"], md["rough"], md["metal"]))
        if mkey and mkey not in used_mats:
            used_mats.append(mkey)
    if items:
        rep = B.get_representation(body, items, representation_type="Tessellation")
        api.run("geometry.assign_representation", f, product=el, representation=rep)
        for it, stl in zip(items, styles):
            api.run("style.assign_item_style", f, item=it, style=stl)
    # materials
    if len(used_mats) == 1:
        api.run("material.assign_material", f, products=[el], type="IfcMaterial", material=ifc_material(used_mats[0]))
    elif used_mats:
        cset = api.run("material.add_material_set", f, name=f"Materiały – {o['name']}", set_type="IfcMaterialConstituentSet")
        for mk in used_mats:
            api.run("material.add_constituent", f, constituent_set=cset, material=ifc_material(mk))
        api.run("material.assign_material", f, products=[el], type="IfcMaterialConstituentSet", material=cset)
    if o.get("desc"):
        el.Description = o["desc"]
    pr = o.get("props") or {}
    if cls == 'IfcWindow':
        el.OverallWidth = pr.get('width'); el.OverallHeight = pr.get('height')
        add_pset(el, "Pset_WindowCommon", dict(IsExternal=True, ThermalTransmittance=0.8, Reference=o["name"].split(' ')[0]))
    if cls == 'IfcDoor':
        el.OverallWidth = pr.get('width'); el.OverallHeight = pr.get('height')
        ext = pr.get('kind') != 'interior'
        add_pset(el, "Pset_DoorCommon", dict(IsExternal=ext, Reference=o["name"].split(' ')[0],
                                             ThermalTransmittance=1.1 if ext else None))
    if cls == 'IfcRailing':
        add_pset(el, "Pset_RailingCommon", dict(Height=pr.get('Height', 1.0), IsExternal=False))
    if cls == 'IfcStairFlight':
        add_pset(el, "Pset_StairFlightCommon", dict(NumberOfRiser=pr.get('NumberOfRiser'),
                                                    NumberOfTreads=pr.get('NumberOfTreads'),
                                                    RiserHeight=pr.get('RiserHeight'), TreadLength=pr.get('TreadLength')))
    if o["name"] in OPEN_FOR:
        api.run("feature.add_filling", f, opening=OPEN_FOR[o["name"]], element=el)
    ELEMS[o["name"]] = el
api.run("aggregate.assign_object", f, products=stair_parts, relating_object=stair)
print("mesh elements", len(ELEMS), "in", round(time.time() - t0, 1), "s")

# ----------------------------------------------------------------------------
# spaces
for sp in arch["spaces"]:
    st = sp["st"]
    z0 = 0.0 if st == 'GF' else 2.80
    el = api.run("root.create_entity", f, ifc_class="IfcSpace", name=sp["name"], predefined_type="INTERNAL")
    el.LongName = sp["long"]
    api.run("aggregate.assign_object", f, products=[el], relating_object=storeys[st])
    api.run("geometry.edit_object_placement", f, product=el, matrix=np.eye(4))
    pts = [tuple(p) for p in sp["poly"]]
    item = extrude_profile(pts, 'XY', z0, z0 + sp["h"])
    poly = Polygon(pts)
    for h in sp.get("holes", []) or []:
        poly = poly.difference(Polygon(h))
        hole_item = extrude_profile(h, 'XY', z0 - 0.01, z0 + sp["h"] + 0.01)
        item = f.createIfcBooleanResult("DIFFERENCE", item, hole_item)
    assign_body(el, [item], [generic_style('Przestrzeń', (0.55, 0.75, 0.95), 0.15)])
    area = round(poly.area, 2)
    add_pset(el, "Pset_SpaceCommon", dict(IsExternal=False, Reference=sp["name"]))
    q = api.run("pset.add_qto", f, product=el, name="Qto_SpaceBaseQuantities")
    api.run("pset.edit_qto", f, qto=q, properties={"NetFloorArea": area, "GrossFloorArea": area,
                                                   "Height": sp["h"], "NetVolume": round(area * sp["h"], 2)})
    print("space", sp["name"], sp["long"], area, "m2")

# project info
add_pset(building, "Pset_BuildingCommon", dict(NumberOfStoreys=2,
                                                GrossPlannedArea=round(9.51 * 7.09, 2)))
add_pset(building, "Opis_projektu", dict(Wymiary_zewnętrzne="9,51 x 7,09 m", Wysokość_kalenicy="7,26 m",
                                         Kąt_dachu="40°", Poziom_parteru="±0,00", Poziom_piętra="+2,80",
                                         Źródło="DWG: rzut parteru 1:50, rzut piętra, przekroje A-A i B-B"))
f.write(IFC_PATH)
print("WROTE", IFC_PATH, os.path.getsize(IFC_PATH) / 1e6, "MB")
