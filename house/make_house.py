"""Простой одноэтажный дом 10 x 8 м с двускатной крышей -> house.ifc (IFC4, метры).

Запуск: python3 make_house.py   (нужен ifcopenshell 0.8.x)
Импорт в ArchiCAD: Файл -> Открыть -> house.ifc (или Файл -> Взаимодействие -> Объединить).
"""
import os
import numpy as np
import ifcopenshell
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.api.context
import ifcopenshell.api.aggregate
import ifcopenshell.api.spatial
import ifcopenshell.api.geometry
import ifcopenshell.api.feature
import ifcopenshell.api.material
import ifcopenshell.api.pset

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "house.ifc")

# ---- параметры дома (метры) ----
L, W = 10.0, 8.0          # габариты по наружным граням
T_EXT, T_INT = 0.3, 0.12  # толщина наружных стен / перегородки
H = 3.0                   # высота стен
T_SLAB = 0.2              # толщина плиты пола
RISE = 2.0                # высота конька над верхом стен (уклон ~26.6°)
OVER = 0.5                # свес крыши
T_ROOF = 0.25             # толщина кровли (по вертикали)
PART_X = 6.0              # ось перегородки

m = ifcopenshell.api.project.create_file(version="IFC4")
project = ifcopenshell.api.root.create_entity(m, ifc_class="IfcProject", name="Простой дом")
ifcopenshell.api.unit.assign_unit(m, units=[
    ifcopenshell.api.unit.add_si_unit(m, unit_type="LENGTHUNIT"),
    ifcopenshell.api.unit.add_si_unit(m, unit_type="AREAUNIT"),
    ifcopenshell.api.unit.add_si_unit(m, unit_type="VOLUMEUNIT"),
    ifcopenshell.api.unit.add_si_unit(m, unit_type="PLANEANGLEUNIT"),
])
model3d = ifcopenshell.api.context.add_context(m, context_type="Model")
body = ifcopenshell.api.context.add_context(m, context_type="Model", context_identifier="Body",
                                            target_view="MODEL_VIEW", parent=model3d)

site = ifcopenshell.api.root.create_entity(m, ifc_class="IfcSite", name="Участок")
building = ifcopenshell.api.root.create_entity(m, ifc_class="IfcBuilding", name="Дом")
storey = ifcopenshell.api.root.create_entity(m, ifc_class="IfcBuildingStorey", name="1 этаж")
storey.Elevation = 0.0
ifcopenshell.api.aggregate.assign_object(m, products=[site], relating_object=project)
ifcopenshell.api.aggregate.assign_object(m, products=[building], relating_object=site)
ifcopenshell.api.aggregate.assign_object(m, products=[storey], relating_object=building)
for p in (site, building, storey):
    ifcopenshell.api.geometry.edit_object_placement(m, product=p)


def mat4(x, y, z, angle_deg=0.0):
    a = np.radians(angle_deg)
    M = np.eye(4)
    M[:3, :3] = [[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]
    M[:3, 3] = [x, y, z]
    return M


def shift(M, dx, dy, dz):
    return M @ mat4(dx, dy, dz)


def place(el, M, container=True):
    ifcopenshell.api.geometry.edit_object_placement(m, product=el, matrix=M)
    if container:
        ifcopenshell.api.spatial.assign_container(m, products=[el], relating_structure=storey)


def layer_set(name, mat_name, thickness, category):
    mat = ifcopenshell.api.material.add_material(m, name=mat_name, category=category)
    ls = ifcopenshell.api.material.add_material_set(m, name=name, set_type="IfcMaterialLayerSet")
    layer = ifcopenshell.api.material.add_layer(m, layer_set=ls, material=mat)
    layer.LayerThickness = thickness
    return ls


ls_ext = layer_set("Наружная стена 300", "Кирпич", T_EXT, "brick")
ls_int = layer_set("Перегородка 120", "Кирпич", T_INT, "brick")
ls_slab = layer_set("Плита пола 200", "Бетон", T_SLAB, "concrete")
ls_roof = layer_set("Кровля 250", "Дерево", T_ROOF, "wood")


def add_wall(name, M, length, thickness, ls, external):
    w = ifcopenshell.api.root.create_entity(m, ifc_class="IfcWall", name=name, predefined_type="STANDARD")
    rep = ifcopenshell.api.geometry.add_wall_representation(m, context=body, length=length, height=H, thickness=thickness)
    ifcopenshell.api.geometry.assign_representation(m, product=w, representation=rep)
    place(w, M)
    ifcopenshell.api.material.assign_material(m, products=[w], type="IfcMaterialLayerSetUsage", material=ls)
    ps = ifcopenshell.api.pset.add_pset(m, product=w, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(m, pset=ps, properties={"IsExternal": external, "LoadBearing": external})
    return w


# ---- стены: локальная X вдоль стены, толщина в +Y (внутрь дома) ----
walls = {
    "S": (add_wall("Стена Юг", mat4(0, 0, 0, 0), L, T_EXT, ls_ext, True), mat4(0, 0, 0, 0)),
    "E": (add_wall("Стена Восток", mat4(L, T_EXT, 0, 90), W - 2 * T_EXT, T_EXT, ls_ext, True), mat4(L, T_EXT, 0, 90)),
    "N": (add_wall("Стена Север", mat4(L, W, 0, 180), L, T_EXT, ls_ext, True), mat4(L, W, 0, 180)),
    "W": (add_wall("Стена Запад", mat4(0, W - T_EXT, 0, 270), W - 2 * T_EXT, T_EXT, ls_ext, True), mat4(0, W - T_EXT, 0, 270)),
}
Mp = mat4(PART_X + T_INT / 2, T_EXT, 0, 90)
walls["P"] = (add_wall("Перегородка", Mp, W - 2 * T_EXT, T_INT, ls_int, False), Mp)


def add_opening(wall_key, along, sill, width, height, fill_class, name):
    wall, M = walls[wall_key]
    t = T_EXT if wall_key != "P" else T_INT
    op = ifcopenshell.api.root.create_entity(m, ifc_class="IfcOpeningElement", name=f"Проём {name}")
    rep = ifcopenshell.api.geometry.add_wall_representation(m, context=body, length=width, height=height, thickness=t + 0.1)
    ifcopenshell.api.geometry.assign_representation(m, product=op, representation=rep)
    place(op, shift(M, along, -0.05, sill), container=False)
    ifcopenshell.api.feature.add_feature(m, feature=op, element=wall)

    el = ifcopenshell.api.root.create_entity(m, ifc_class=fill_class, name=name)
    el.OverallWidth, el.OverallHeight = width, height
    if fill_class == "IfcDoor":
        el.PredefinedType = "DOOR"
        el.OperationType = "SINGLE_SWING_LEFT"
        rep = ifcopenshell.api.geometry.add_door_representation(m, context=body, overall_width=width,
                                                                overall_height=height, unit_scale=1.0)
    else:
        el.PredefinedType = "WINDOW"
        el.PartitioningType = "SINGLE_PANEL"
        rep = ifcopenshell.api.geometry.add_window_representation(m, context=body, overall_width=width,
                                                                  overall_height=height, unit_scale=1.0)
    ifcopenshell.api.geometry.assign_representation(m, product=el, representation=rep)
    place(el, shift(M, along, 0, sill))
    ifcopenshell.api.feature.add_filling(m, opening=op, element=el)
    return el


# двери
add_opening("S", 2.0, 0.0, 1.0, 2.1, "IfcDoor", "Входная дверь")
add_opening("P", 0.8, 0.0, 0.9, 2.1, "IfcDoor", "Межкомнатная дверь")
# окна (подоконник 0.9, проём 1.2 x 1.4)
add_opening("S", 3.8, 0.9, 1.2, 1.4, "IfcWindow", "Окно Ю1")
add_opening("S", 7.4, 0.9, 1.2, 1.4, "IfcWindow", "Окно Ю2")
add_opening("N", 1.8, 0.9, 1.2, 1.4, "IfcWindow", "Окно С1")   # вдоль северной стены от восточного угла
add_opening("N", 6.0, 0.9, 1.2, 1.4, "IfcWindow", "Окно С2")
add_opening("E", 3.1, 0.9, 1.2, 1.4, "IfcWindow", "Окно В")
add_opening("W", 3.1, 0.9, 1.2, 1.4, "IfcWindow", "Окно З")

# ---- плита пола ----
slab = ifcopenshell.api.root.create_entity(m, ifc_class="IfcSlab", name="Плита пола", predefined_type="FLOOR")
rep = ifcopenshell.api.geometry.add_slab_representation(m, context=body, depth=T_SLAB,
                                                        polyline=[(0, 0), (L, 0), (L, W), (0, W)])
ifcopenshell.api.geometry.assign_representation(m, product=slab, representation=rep)
place(slab, mat4(0, 0, -T_SLAB))
ifcopenshell.api.material.assign_material(m, products=[slab], type="IfcMaterialLayerSetUsage", material=ls_slab)


# ---- произвольная призма: профиль в плоскости (глобальная Y, Z), выдавливание вдоль глобальной X ----
def yz_prism(points_yz, x0, length):
    pts = [m.createIfcCartesianPoint((float(y), float(z))) for y, z in points_yz]
    pts.append(pts[0])
    prof = m.createIfcArbitraryClosedProfileDef("AREA", None, m.createIfcPolyline(pts))
    pos = m.createIfcAxis2Placement3D(m.createIfcCartesianPoint((float(x0), 0.0, 0.0)),
                                      m.createIfcDirection((1.0, 0.0, 0.0)),
                                      m.createIfcDirection((0.0, 1.0, 0.0)))
    solid = m.createIfcExtrudedAreaSolid(prof, pos, m.createIfcDirection((0.0, 0.0, 1.0)), float(length))
    return m.createIfcShapeRepresentation(body, "Body", "SweptSolid", [solid])


# фронтоны (треугольники над торцевыми стенами)
s = RISE / (W / 2)
gable = [(0, H), (W, H), (W / 2, H + RISE)]
for name, x0 in (("Фронтон Запад", 0.0), ("Фронтон Восток", L - T_EXT)):
    g = ifcopenshell.api.root.create_entity(m, ifc_class="IfcWall", name=name, predefined_type="STANDARD")
    ifcopenshell.api.geometry.assign_representation(m, product=g, representation=yz_prism(gable, x0, T_EXT))
    place(g, np.eye(4))
    ifcopenshell.api.material.assign_material(m, products=[g], type="IfcMaterialLayerSet", material=ls_ext)
    ps = ifcopenshell.api.pset.add_pset(m, product=g, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(m, pset=ps, properties={"IsExternal": True, "LoadBearing": False})

# ---- двускатная крыша: IfcRoof из двух скатов IfcSlab(ROOF) ----
roof = ifcopenshell.api.root.create_entity(m, ifc_class="IfcRoof", name="Крыша", predefined_type="GABLE_ROOF")
place(roof, np.eye(4))
z_eave = H - s * OVER
south = [(-OVER, z_eave), (W / 2, H + RISE), (W / 2, H + RISE + T_ROOF), (-OVER, z_eave + T_ROOF)]
north = [(W - y, z) for y, z in south]
north = [north[1], north[0], north[3], north[2]]  # сохранить обход против часовой
parts = []
for name, poly in (("Скат Юг", south), ("Скат Север", north)):
    r = ifcopenshell.api.root.create_entity(m, ifc_class="IfcSlab", name=name, predefined_type="ROOF")
    ifcopenshell.api.geometry.assign_representation(m, product=r, representation=yz_prism(poly, -OVER, L + 2 * OVER))
    ifcopenshell.api.geometry.edit_object_placement(m, product=r, matrix=np.eye(4))
    ifcopenshell.api.material.assign_material(m, products=[r], type="IfcMaterialLayerSet", material=ls_roof)
    parts.append(r)
ifcopenshell.api.aggregate.assign_object(m, products=parts, relating_object=roof)

# ---- помещения (в ArchiCAD станут зонами) ----
def add_space(name, x1, y1, x2, y2):
    sp = ifcopenshell.api.root.create_entity(m, ifc_class="IfcSpace", name=name, predefined_type="INTERNAL")
    sp.LongName = name
    rep = ifcopenshell.api.geometry.add_slab_representation(m, context=body, depth=H,
                                                            polyline=[(x1, y1), (x2, y1), (x2, y2), (x1, y2)])
    ifcopenshell.api.geometry.assign_representation(m, product=sp, representation=rep)
    ifcopenshell.api.geometry.edit_object_placement(m, product=sp, matrix=np.eye(4))
    ifcopenshell.api.aggregate.assign_object(m, products=[sp], relating_object=storey)


add_space("Гостиная-кухня", T_EXT, T_EXT, PART_X - T_INT / 2, W - T_EXT)
add_space("Спальня", PART_X + T_INT / 2, T_EXT, L - T_EXT, W - T_EXT)

tmp = OUT + ".tmp"
m.write(tmp)
os.replace(tmp, OUT)
print("saved", OUT)
