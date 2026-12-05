#!/usr/bin/env python3
# Rule: a `text <l>/<dt> <metal>` layer names nets on that metal only. A label drawn over two stacked metals that
# are NOT joined by a via must not merge them; with a `text` line that names no metal it labels every metal, as
# before. A net crossing a cell boundary (a pin in the child circuit) must not crash the dump. Needs the klayout Python module; exits 0 with a note when it is absent (CI has none).
# Run: python3 klayout/test_text_per_metal.py [path/to/klayout_netdump.py]
import os, subprocess, sys, tempfile
try:
    import klayout.db as db
except ImportError:
    print("skip: no klayout module"); sys.exit(0)

here = os.path.dirname(os.path.abspath(__file__))
driver = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "klayout_netdump.py")
d = tempfile.mkdtemp()
ly = db.Layout(); ly.dbu = 0.001; top = ly.create_cell("t")
m1, m2, t1 = ly.layer(1, 0), ly.layer(2, 0), ly.layer(1, 20)
top.shapes(m1).insert(db.Box(0, 0, 10000, 100))      # net A on M1
top.shapes(m2).insert(db.Box(0, -50, 10000, 150))    # an M2 wire over it, no via
top.shapes(t1).insert(db.Text("A", db.Trans(db.Vector(5000, 50))))
gds = os.path.join(d, "t.gds"); ly.write(gds)

def run(text_line):
    lm = os.path.join(d, "lm.txt")
    open(lm, "w").write(f"metal M1 1/0 0.1 0 0.1\nmetal M2 2/0 0.1 0 0.1\n{text_line}\n")
    out = subprocess.run([sys.executable, driver, "--gds", gds, "--top", "t", "--layermap", lm, "--out", "-"],
                         capture_output=True, text=True, check=True).stdout
    segs = {}
    for l in out.splitlines():
        f = l.split()
        if f and f[0] == "SEG":
            segs.setdefault(f[1], []).append(f[4])
    return segs

bound = run("text 1/20 M1")
assert bound.get("A") == ["M1"], f"label bound to M1: net A is the M1 wire only, got {bound}"
assert any(v == ["M2"] for k, v in bound.items() if k != "A"), f"the M2 wire is its own net, got {bound}"
free = run("text 1/20")
assert sorted(free.get("A", [])) == ["M1", "M2"], f"label on every metal: both wires named A, got {free}"
# a net that crosses a cell boundary gives the child circuit a pin: the dump must not crash on it
sub = ly.create_cell("sub"); sub.shapes(m1).insert(db.Box(0, 1000, 2000, 1100))
top.insert(db.CellInstArray(sub.cell_index(), db.Trans()))
top.shapes(m1).insert(db.Box(2000, 1000, 4000, 1100))
top.shapes(t1).insert(db.Text("B", db.Trans(db.Vector(3000, 1050))))
ly.write(gds)
hier = run("text 1/20 M1")
assert hier.get("B") == ["M1"], f"hierarchical net B dumped, got {hier}"
print("ok")
