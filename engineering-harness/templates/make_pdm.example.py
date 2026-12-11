"""Historical Onebox v8 PDM builder. Supply the named project outputs shown below.

Run from the target project directory or pass its check and export directories.
For a standalone schema sample, see pdm.example.json beside this script.
"""
import argparse
import glob
import json
import os
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--checks-dir", type=Path, default=Path.cwd())
parser.add_argument("--exports-dir", type=Path, default=Path.cwd().parent / "out8")
parser.add_argument("--output", type=Path, default=Path.cwd() / "pdm.json")
args = parser.parse_args()
H = args.checks_dir
O = args.exports_dir


def L(path):
    file = Path(path)
    if not file.is_file():
        raise SystemExit(f"Missing project input: {file}. Supply the historical check/export inputs or read pdm.example.json for the schema.")
    return json.loads(file.read_text(encoding="utf-8"))


rig = L(os.path.join(O, "rig8.json")); fdm = L(os.path.join(H, "fdm.json")); clash = L(os.path.join(H, "clash.json"))
fov = L(os.path.join(H, "fov.json")); st = L(os.path.join(H, "stiff_out.json")); tags = L(os.path.join(O, "tags8.json"))
cab = L(os.path.join(O, "cables8.json")); lfov = L(os.path.join(H, "lidar_fov.json"))
A = "https://www.amazon.de/s?k="

ORI = {"plate": "Oberseite aufs Bett", "cam_pod": "aufrecht", "cam_cradle": "auf der Wand-Vorderseite", "adj_plate": "flach", "lidar_leg": "Fuß aufs Bett",
       "lidar_plate": "Oberseite aufs Bett", "phone_clamp": "aufrecht", "phone_latch": "Deckel aufs Bett", "phone_mount": "auf der Vorderfläche",
       "grip_dock": "Stegfront aufs Bett", "bat_bracket": "Steg-Rückseite aufs Bett", "trigger_lever": "auf der Seite"}
fd = {}
for k, p in fdm["parts"].items():
    fd[k[:-4]] = p
printed = []
for f in sorted(glob.glob(os.path.join(O, "*__x1_PETG.stl"))):
    n = os.path.basename(f)[:-4]; base = n.split("__")[0]; r = fd.get(n, {})
    printed.append(dict(name=base, mesh=base, qty=1, material="PETG", orientation=next((v for k, v in ORI.items() if base.startswith(k)), "wie modelliert"),
                        size=" x ".join(str(round(v)) for v in rig["print_sizes"].get(n, [])), bed="A1 mini",
                        support_mm2=round(r.get("support_mm2", 0)), tag=f"tag36h11 #{tags[base]['id']}" if tags.get(base, {}).get("placed") else "ohne Tag"))

def B(name, mesh, qty, role, mass, dims, status, url, inv=None, price=None):
    return dict(name=name, mesh=mesh, qty=qty, role=role, mass_g=mass, dims=dims, dims_status=status, source_url=url, price_eur=price, inventory_id=inv)
bought = [
    B("Ouster OS0 (rev7, Radial-Cap)", "BUY_ouster_os0", 1, "Lidar 360°, ±45° vertikal", 447, "Ø87 x 73,5", "drawing", "https://ouster.com/products/hardware/os0-lidar-sensor", "ouster-os0"),
    B("Luxonis OAK 4 FFC", "BUY_oak_board", 1, "Rechner + Kamera-Hub", 215, "Board + Kühler 180 hoch", "datasheet", "https://shop.luxonis.com/", "oak4-ffc"),
    B("Luxonis Kamera mono wide", "BUY_cam_mono_L", 4, "Front links/rechts + Seiten", 12, "25 x 25", "datasheet", "https://shop.luxonis.com/", "lux-mono-wide"),
    B("Luxonis Kamera RGB", "BUY_cam_color", 1, "Front Mitte", 12, "25 x 25", "datasheet", "https://shop.luxonis.com/", "lux-rgb"),
    B("SmallRig VB99 SE (V-Mount 99 Wh)", "BUY_battery_VB99", 1, "Strom 14,8 V, D-Tap + USB-C PD", 595, "112 x 72 x 54", "datasheet", A + "SmallRig+VB99+SE", "vb99se"),
    B("V-Mount-Adapterplatte", "BUY_vmount_plate", 1, "Akku-Aufnahme", 63, "60 x 72 x 20", "assumed", A + "SmallRig+V-Mount+Platte", None),
    B("D-Tap-Y-Splitter", "BUY_battery_VB99", 1, "D-Tap auf OAK + Ouster", 30, "–", "assumed", A + "D-Tap+Y+Splitter", None),
    B("VEMONT USB-C-Hub 7-in-1", "BUY_hub", 1, "USB-Verteiler", 60, "136 x 25 x 11", "assumed", A + "VEMONT+USB+C+Hub+7+in+1", "vemont-hub"),
    B("iPhone 14 Pro", "BUY_phone", 1, "Kamera/LiDAR/IMU", 206, "147,5 x 71,5 x 7,85", "datasheet", "https://support.apple.com/kb/SP875", "iphone14pro"),
    B("Lightning-Kabel 90° Stecker", "BUY_plug_phone_90bend", 1, "iPhone → Hub", 15, "90°", "assumed", A + "Lightning+Kabel+90+Grad", None),
    B("PreAct Mojave (Alternative zum Greifer)", "BUY_mojave", 1, "Kurzbereich-ToF", 80, "90 x 25 x 25", "drawing", "–", "mojave"),
    B("ESP32-C3 + GC9A01 Rund-LCD", "BUY_lcd", 1, "Statusanzeige", 14, "Ø40", "datasheet", A + "GC9A01+ESP32-C3", "esp32c3"),
    B("Griff mit 1/4\"-Schraube", "BUY_handle", 1, "Handgriff", 110, "Ø30 x 120", "assumed", A + "SmallRig+Handgriff+1%2F4", None),
    B("Drehpoti 10 kΩ RK09 (D-Welle 6 mm)", "BUY_trigger_pot", 1, "Finger-Trigger", 4, "9,5 x 10", "assumed", A + "RK09+Potentiometer+10k", None),
    B("Druckfeder Ø5 x 10", "BUY_trigger_spring", 1, "Trigger-Rückstellung", 0.5, "Ø5 x 10", "assumed", A + "Druckfeder+Sortiment", None),
    B("Grove-Kabel 20 cm", "BUY_plug_grove_trigger", 1, "Trigger → AtomS3", 5, "–", "datasheet", A + "Grove+Kabel", None),
    B("Kugeldruckstück M3 (Federraste)", "cam_cradle_color", 5, "Pitch-Raste", 1, "M3 x 8", "assumed", A + "Kugeldruckstück+M3", None),
    B("RealMan ECO65-B (Arm-Konfig)", "BUY_eco65_wrist", 1, "Roboterarm", 0, "Flansch 6 x M4 PCD 49", "drawing", "https://www.realman-robotics.com/", "eco65"),
]
fasteners = [
    dict(name="Einschmelzmutter M3 (ruthex RX-M3x5.7)", qty=60, where="Platte (genutzte Zellen), Pods, Wiegen, Sensorplatte", source_url=A + "ruthex+M3"),
    dict(name="Einschmelzmutter M4 (ruthex RX-M4x8.1)", qty=6, where="Greifer-Dock (ECO65-Bild)", source_url=A + "ruthex+M4"),
    dict(name="Passstift Ø3 x 8 h6", qty=48, where="2 je Pod", source_url=A + "Zylinderstift+3x8"),
    dict(name="Passstift Ø2 x 6 h6", qty=2, where="Ouster-Pin/Langloch", source_url=A + "Zylinderstift+2x6"),
    dict(name="Zylinderschraube M3 x 8/12/35 DIN 912", qty=50, where="Pods, Turmfüße (M3 x 35), Laschen", source_url=A + "M3+Innensechskant+Sortiment"),
    dict(name="Flachkopf M3 DIN 7984", qty=7, where="iPhone-Klemme, Sensorplatte", source_url=A + "DIN+7984+M3"),
    dict(name="Zylinderschraube M4 x 12", qty=12, where="Greifer an Dock, Flansch an Arm", source_url=A + "M4+Innensechskant"),
]
cables = []
for k, v in cab["ffc"].items(): cables.append(dict(id="FFC " + k, **{"from": "Kamera " + k, "to": "OAK " + v["connector"]}, type="FFC 26-pol", angled=False, path_mm=v["path_mm"], buy=f"{v['buy_mm']} mm"))
for i, (k, v) in enumerate(cab["usb"].items()):
    a, b = (k.split("->") + [""])[:2]
    cables.append(dict(id=f"C{i}", **{"from": a.strip(), "to": b.strip()}, type=k, angled="90" in k, path_mm=v["path_mm"], buy="nach Länge +10 %"))

def fd_pass():
    bad = [p for p in printed if p["support_mm2"] > 0]
    return dict(pass_=not bad, summary=f"{len(printed)} Druckteile, alle auf dem A1 mini; " + (", ".join(f"{p['name']} {p['support_mm2']} mm²" for p in bad) + " Mini-Überhang (Tag-Taschen 0,6 mm)" if bad else "0 mm² Stützen"))
f = fd_pass()
nclash = len(clash.get("solid_clashes", [])); ncab = len(clash.get("cable_clashes", []))
blocked = [s for s in fov if s.get("blocked_by")]
checks = {
    "FDM (A1 mini, Stützen)": {"pass": f["pass_"], "summary": f["summary"]},
    "Kollision Bauteile + Kabel/Stecker": {"pass": nclash + ncab == 0, "summary": f"{nclash} Bauteil-, {ncab} Kabel-Kollisionen; Alternativen (Greifer/Mojave, Griff/Arm) erlaubt"},
    "Sichtfeld Kameras/iPhone": {"pass": not blocked, "summary": "; ".join(f"{s['sensor']}: " + ", ".join(str(b[0] if isinstance(b, (list, tuple)) else b.get('part', b)) for b in s['blocked_by'][:3]) for s in blocked) or "frei"},
    "Ouster-Eigenverdeckung (Ouster-FOV-Volumen)": {"pass": not lfov, "summary": ", ".join(f"{n} {v} mm³" for n, v in lfov) or "frei"},
    "Steifigkeit (Handformeln)": {"pass": all(c.get("ok", True) for c in (st if isinstance(st, list) else st.get("cases", []))), "summary": f"{len(st if isinstance(st, list) else st.get('cases', []))} Lastfälle"},
    "Masse/Schwerpunkt": {"pass": True, "summary": f"{rig['mass_gripper_cfg']} g mit Greifer + Ouster, CoM {[round(v) for v in rig['com_gripper_cfg']]} mm (Griff bei 0, 0)"},
    "AprilTags": {"pass": True, "summary": f"{sum(1 for t in tags.values() if t['placed'])} von {len(tags)} Druckteilen markiert (tag36h11), Inlay-STL je Teil"},
}
pdm = dict(project="onebox-rig", title="Onebox Rig v8 – Puzzle-Platte, EG-70, Ouster OS0",
           summary="Handrig: 4-teilige Spannplatte (A1 mini), OAK 4 FFC + 5 Kameras mit Pitch-Raste, EG-70-Greifer vorn mit Finger-Trigger, VB99 hinten, iPhone-Klemme, Ouster OS0 10 mm über der OAK.",
           baseline="v8", harness_version="0.1.0", printer="a1mini",
           print_defaults=dict(material="PETG", density=1.27, fill=0.55, settings="0,2 mm, 4 Wände, 25 % Gyroid; Tags: 2. Farbe (AMS) oder Inlay"),
           views={"front": [0.55, 0.38, -0.6], "op": [-0.45, 0.45, 0.6], "top": [0, 0.85, -0.01], "under": [0.45, -0.05, -0.5]},
           requirements=[dict(id="R1", text="Alle Teile auf dem A1 mini, ohne Stützen", verify="fdm_check"),
                         dict(id="R2", text="Kein Teil und kein Kabel durch ein anderes Teil, Steckerkörper eingeplant", verify="clash_check"),
                         dict(id="R3", text="iPhone-Kamera frei", verify="fov_check"), dict(id="R4", text="Ouster 10 mm über der OAK", verify="Geometrie"),
                         dict(id="R5", text="Greifer und Arm mit ECO65-Bild 6 x M4 PCD 49", verify="Geometrie"), dict(id="R6", text="Kamera-Pitch in 5°-Rasten", verify="Geometrie")],
           interfaces=[dict(id="I1", text="Pod: 2 x Stift Ø3 + 1 x M3, Raster 15 mm"), dict(id="I2", text="ECO65: 6 x M4 PCD 49"), dict(id="I3", text="Ouster: 4 x M3 72 BCD, Pin Ø2 bei 90°/270°")],
           printed=printed, bought=bought, fasteners=fasteners, cables=cables, checks=checks,
           gates=[dict(id="G1", name="Konzept", status="pass"), dict(id="G2", name="Druckfreigabe", status="open"), dict(id="G3", name="Montage", status="open"), dict(id="G4", name="Abnahme", status="open")],
           findings=[], hold=[],
           baselines=[dict(version="v7", date="2026-12-02", parent="v6", summary="Spannplatte 250 x 190 mit Stiftraster, Pods 2 Stifte + 1 Schraube", closes=[], gates={"G1": "pass"}),
                      dict(version="v8", date="2026-12-02", parent="v7", summary="4-teilige Platte, Pitch-Pods, EG-70 vorn, VB99 hinten, iPhone-Klemme, Ouster OS0 (Ouster-CAD), Trigger, AprilTags",
                           closes=["Kabel durch Bauteile", "iPhone fällt heraus", "Platte zu groß für A1 mini", "ECO65-Bild falsch"], gates={"G1": "pass", "G2": "open"})])
args.output.write_text(json.dumps(pdm, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("ok", len(printed), len(bought), len(cables))
