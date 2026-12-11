"""Onebox part number registry. One number per DESIGN (all instances share it), revision letter per design change,
version alias = the baseline the revision was released in. Numbers never get reused; a changed design keeps its
number and gets the next revision letter (fit/function-breaking change -> new number)."""
import re, json
P = "OBX"
REG = [  # pattern (fnmatch on mesh name), id, name, rev, alias (baseline of that rev), kind
 ("plate_q1_FR", "OBX-P-001", "Grundplatte Viertel vorn rechts", "A", "v8 (gedruckt, eingefroren)", "P"),
 ("plate_q2_FL", "OBX-P-002", "Grundplatte Viertel vorn links", "A", "v8 (gedruckt, eingefroren)", "P"),
 ("plate_q3_RL", "OBX-P-003", "Grundplatte Viertel hinten links", "A", "v8 (gedruckt, eingefroren)", "P"),
 ("plate_q4_RR", "OBX-P-004", "Grundplatte Viertel hinten rechts", "A", "v8 (gedruckt, eingefroren)", "P"),
 ("cam_pod_*", "OBX-P-010", "Kamera-Pod", "B", "v9.4", "P"),
 ("cam_cradle_*", "OBX-P-011", "Kamera-Wiege", "B", "v9.4", "P"),
 ("hub_tray", "OBX-P-020", "Hub-Wanne", "B", "v9.4", "P"),
 ("lcd_head", "OBX-P-030", "LCD-Kopf", "B", "v9.4", "P"),
 ("lcd_lid", "OBX-P-031", "LCD-Deckel", "B", "v9.4", "P"),
 ("lcd_pod", "OBX-P-032", "LCD-Pod", "A", "v8", "P"),
 ("mojave_pod", "OBX-P-040", "Mojave-Pod", "B", "v9.4", "P"),
 ("oak_pod", "OBX-P-050", "OAK-Pod (Spinne)", "A", "v8", "P"),
 ("lidar_leg_*", "OBX-P-051", "Lidar-Bein", "A", "v8", "P"),
 ("lidar_plate", "OBX-P-052", "Lidar-Platte", "A", "v8", "P"),
 ("bat_bracket", "OBX-P-060", "Akku-Halter", "A", "v8", "P"),
 ("handle_pod", "OBX-P-061", "Griff-Pod", "A", "v8", "P"),
 ("spine_pod", "OBX-P-062", "Rücken-Pod", "A", "v8", "P"),
 ("phone_mount", "OBX-P-070", "Phone-Träger", "A", "v8", "P"),
 ("phone_holder", "OBX-P-071", "Phone-Halter", "A", "v9.0", "P"),
 ("phone_latch", "OBX-P-072", "Phone-Riegel", "A", "v9.0", "P"),
 ("BUY_oak_board", "OBX-B-101", "Luxonis OAK 4 FFC", "–", "", "B"),
 ("BUY_cam_mono_*", "OBX-B-102", "Luxonis OAK-FFC V2 Mono", "–", "", "B"),
 ("BUY_cam_color", "OBX-B-103", "Luxonis OAK-FFC V2 Farbe (M12)", "–", "", "B"),
 ("BUY_cam_side_*", "OBX-B-102", "Luxonis OAK-FFC V2 Mono (Seitenposition)", "–", "", "B"),
 ("BUY_hub_vemont", "OBX-B-110", "VEMONT USB-C Hub 10 Gbps", "–", "", "B"),
 ("BUY_cable_hub", "OBX-B-110", "VEMONT Hub Festkabel", "–", "", "B"),
 ("BUY_esp32c3", "OBX-B-120", "ESP32-C3 Super Mini", "–", "", "B"),
 ("BUY_lcd", "OBX-B-121", "GC9A01 Rund-TFT 1,28\"", "–", "", "B"),
 ("BUY_plug_lcd_hdr90", "OBX-B-122", "Buchsenleiste 2,54 mm 1×7, 90°", "–", "", "B"),
 ("BUY_battery_VB99", "OBX-B-130", "SmallRig VB99 SE V-Mount-Akku", "–", "", "B"),
 ("BUY_vmount_plate", "OBX-B-131", "SmallRig 2987 Mini-V-Mount-Platte", "–", "", "B"),
 ("BUY_handle", "OBX-B-132", "Griff", "–", "", "B"),
 ("BUY_mojave", "OBX-B-140", "PreAct Mojave", "–", "", "B"),
 ("BUY_ouster_os0", "OBX-B-141", "Ouster OS0", "–", "", "B"),
 ("BUY_phone_iphone14pro", "OBX-B-150", "iPhone 14 Pro", "–", "", "B"),
 ("BUY_rod_M3_*", "OBX-N-221", "Gewindestange M3 (DIN 976-1)", "–", "", "N"),
 ("BUY_ffc_*", "OBX-B-160", "FFC 26-pol. 0,5 mm Molex 15166 (152/203 mm)", "–", "", "B"),
 ("BUY_cable_USB_hub_captive*", "OBX-B-161", "USB-C 3.2 Verlängerung 0,3 m + 90°-Adapter", "–", "", "B"),
 ("BUY_cable_*", "OBX-B-162", "Kabel (Route)", "–", "", "B"),
 ("BUY_plug_*", "OBX-B-163", "Stecker (Hülle)", "–", "", "B"),
 ("HWS_cam_*_tab", "OBX-N-201", "ISO 4762 M3×10", "–", "", "N"),
 ("HWS_cam_*_pivot*", "OBX-N-202", "ISO 7380 M3×8", "–", "", "N"),
 ("HWS_cam_*_clamp", "OBX-N-203", "ISO 7380 M3×10", "–", "", "N"),
 ("HWW_*", "OBX-N-204", "ISO 7089 Scheibe 3", "–", "", "N"),
 ("HWS_cam_*_plunger", "OBX-N-205", "GN 615-3 Kugeldruckstück M3", "–", "", "N"),
 ("HWS_cam_*_m?", "OBX-N-206", "ISO 7049 ST2,2×6,5", "–", "", "N"),
 ("HWS_lcd_lid_*", "OBX-N-206", "ISO 7049 ST2,2×6,5", "–", "", "N"),
 ("HWI_*", "OBX-N-207", "ruthex RX-M3×5,7 Einschmelzmutter", "–", "", "N"),
 ("HWP_cam_*", "OBX-N-208", "ISO 8734 Zylinderstift 3×8 m6", "–", "", "N"),
 ("HWP_mojave_*", "OBX-N-208", "ISO 8734 Zylinderstift 3×8 m6", "–", "", "N"),
 ("HWS_hub_*", "OBX-N-209", "ISO 4762 M3×14", "–", "", "N"),
 ("HWS_lcd_pivot", "OBX-N-210", "ISO 4762 M3×45", "–", "", "N"),
 ("HWN_*", "OBX-N-211", "ISO 10511 M3 Sicherungsmutter", "–", "", "N"),
 ("HWS_lcd", "OBX-N-212", "ISO 4762 M3×10 (v8)", "–", "", "N"),
 ("HWP_oak_lidar_19", "OBX-N-213", "Abstandsbolzen M3 SW5,5 × 25 (v8)", "–", "", "N"),
 ("HWP_oak_lidar_2?", "OBX-N-213", "Abstandsbolzen M3 SW5,5 × 25 (v8)", "–", "", "N"),
 ("HWP_*", "OBX-N-214", "ISO 8734 Zylinderstift 3×8 m6 (v8)", "–", "", "N"),
 ("HWS_*", "OBX-N-215", "ISO 4762 M3 (v8, Länge s. Stückliste)", "–", "", "N"),
]
import fnmatch
def lookup(name):
    for pat, i, n, rev, alias, kind in REG:
        if fnmatch.fnmatch(name, pat): return dict(id=i, name=n, rev=rev, alias=alias, kind=kind)
    return None
def label(name):
    d = lookup(name)
    if not d: return name
    return f"{d['id']}" + (f" Rev {d['rev']} · {d['alias']}" if d['rev'] != '–' else "")
if __name__ == "__main__":
    import glob, os
    names = sorted(os.path.basename(f)[:-4] for f in glob.glob('mesh/*.stl'))
    miss = [n for n in names if not lookup(n)]
    print('unmapped:', miss)
    json.dump([dict(pattern=p, id=i, name=n, rev=r, alias=a, kind=k) for p, i, n, r, a, k in REG], open('part_ids.json', 'w'), indent=1, ensure_ascii=False)
