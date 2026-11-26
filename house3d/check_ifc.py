"""Validate IFC schema + tessellate every product with IfcOpenShell geometry kernel, write OBJ for visual check."""
import sys, collections
import ifcopenshell, ifcopenshell.validate, ifcopenshell.geom, numpy as np
f = ifcopenshell.open(sys.argv[1])
log = ifcopenshell.validate.json_logger()
ifcopenshell.validate.validate(f, log)
print("schema issues:", len(log.statements))
for s in log.statements[:15]:
    print("  ", str(s)[:220])
st = ifcopenshell.geom.settings()
st.set("use-world-coords", True)
st.set("apply-default-materials", True)
it = ifcopenshell.geom.iterator(st, f, 2)
ok = collections.Counter(); verts_total = 0
out = open(sys.argv[2], 'w') if len(sys.argv) > 2 else None
base = 1
if it.initialize():
    while True:
        sh = it.get()
        el = f.by_guid(sh.guid)
        ok[el.is_a()] += 1
        v = np.array(sh.geometry.verts).reshape(-1, 3); fa = np.array(sh.geometry.faces).reshape(-1, 3)
        verts_total += len(v)
        if out and el.is_a() not in ('IfcSpace', 'IfcOpeningElement'):
            out.write(f"o {el.is_a()}_{el.id()}\n")
            for p in v: out.write("v %.4f %.4f %.4f\n" % tuple(p))
            for t in fa: out.write("f %d %d %d\n" % tuple(t + base))
            base += len(v)
        if not it.next():
            break
products = collections.Counter(p.is_a() for p in f.by_type('IfcProduct') if p.Representation)
missing = {k: products[k] - ok.get(k, 0) for k in products if products[k] != ok.get(k, 0)}
print("tessellated:", dict(ok))
print("products w/o geometry result:", missing)
print("verts", verts_total)
