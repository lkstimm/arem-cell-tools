"""Historical Onebox assembly steps, to adapt to a project.

Run from the target project directory with its pdm.json, part_ids.py and mesh/
exports in place. Replace the mesh patterns with those for the active baseline.
Keep this example in its packaged location to resolve the harness renderer.
"""
import json
from pathlib import Path
import sys

project = Path.cwd()
scripts = Path(__file__).resolve().parents[1] / 'scripts'
sys.path[:0] = [str(scripts), str(project)]

for required in ('pdm.json', 'part_ids.py', 'mesh'):
    if not (project / required).exists():
        raise SystemExit(f'Run from a prepared project directory. Missing {required}.')

import assembly_pdf as ikea
from matplotlib.backends.backend_pdf import PdfPages

page = ikea.page
P = json.loads((project / 'pdm.json').read_text(encoding='utf-8'))
DOCF = 'ikea/assembly-example.pdf'
Path(DOCF).parent.mkdir(exist_ok=True)
cam = 'mono_L'; ALL = {'mono_L': ['color', 'mono_R', 'side_L', 'side_R']}; FRONT = ('mono_L', 'color', 'mono_R'); SIDE = ('side_L', 'side_R')
PL = ['plate_q*']
pins = lambda *ix: [f'HWP_oak_lidar_{i}' for i in ix]
ikea.use_bom(P)
with PdfPages(DOCF) as pdf:
    ikea.parts_list(pdf, P); ikea.hardware_sheet(pdf, P)
    n = iter(range(1, 99))
    page(pdf, next(n), "Grundplatte: 4 Viertel (gedruckt v8) zusammenstecken", PL, [], {'plate_q1_FR': (1, 1, 0), 'plate_q2_FL': (-1, 1, 0), 'plate_q3_RL': (-1, -1, 0), 'plate_q4_RR': (1, -1, 0)},
         off=12, view=(60, -60), note="Puzzle-Verbindung von oben einschieben, Oberseiten bündig.", pad=5)
    page(pdf, next(n), "Grundplatte: Einschmelzmuttern von oben eindrücken", ['HWI_cam_*_plate', 'HWI_hub_*'], PL, (0, 0, -1), off=25, view=(55, -60),
         tools=["Lötkolben + Einpressspitze M3"], note="Muttern bündig mit der Oberseite: unter den 5 Pod-Laschen und (75|±45) für die Hub-Wanne.", pad=5)
    page(pdf, next(n), "Kamera-Wiege: 4 Einschmelzmuttern seitlich", [f'HWI_cam_{cam}_pivot*', f'HWI_cam_{cam}_clamp', f'HWI_cam_{cam}_plunger'], [f'cam_cradle_{cam}'],
         {f'HWI_cam_{cam}_pivotR': (-1, 0, 0), f'HWI_cam_{cam}_plunger': (-1, 0, 0), '*': (1, 0, 0)}, off=18, view=(20, -35), tools=["Lötkolben"], per=5, variants=ALL)
    page(pdf, next(n), "Kameramodul auf die Wiege (Objektiv nach außen)", [f'BUY_cam_{cam}', f'HWS_cam_{cam}_m?'], [f'cam_cradle_{cam}', f'HWI_cam_{cam}_pivot*', f'HWI_cam_{cam}_clamp', f'HWI_cam_{cam}_plunger'],
         {f'HWS_cam_{cam}_m?': (0, -0.866, 0.5), '*': (0, -0.866, 0.5)}, off=22, view=(15, 30), tools=["PH0"], per=5, variants=ALL,
         note="Farbmodul (M12-Optik) in die Mitte, Mono links/rechts und an den Seiten.")
    page(pdf, next(n), "Pod: 2 Stifte in die Unterseite", [f'HWP_cam_{cam}_*'], [f'cam_pod_{cam}'], (0, 0, 1), off=15, view=(-25, -60), tools=["Hammer / Schraubstock"], per=5, variants=ALL)
    page(pdf, next(n), "Wiege in den Pod, Achse + Klemmung + Raste, Pitch einstellen", [f'cam_cradle_{cam}', f'HWS_cam_{cam}_pivot*', f'HWS_cam_{cam}_clamp', f'HWW_cam_{cam}_*', f'HWS_cam_{cam}_plunger'],
         [f'cam_pod_{cam}', f'HWP_cam_{cam}_*', f'BUY_cam_{cam}', f'HWS_cam_{cam}_m?', f'HWI_cam_{cam}_pivot*', f'HWI_cam_{cam}_clamp', f'HWI_cam_{cam}_plunger'],
         {f'HWS_cam_{cam}_pivotR': (-1, 0, 0), f'HWS_cam_{cam}_pivotL': (1, 0, 0), f'HWS_cam_{cam}_clamp': (1, 0, 0), f'HWW_cam_{cam}_*': (1, 0, 0), f'HWS_cam_{cam}_plunger': (-1, 0, 0), '*': (0, 0, -1)},
         off=20, view=(18, -55), tools=["Innensechskant 2", "Schlitz 1,5"], per=5, variants=ALL, note="Druckstück zuerst in die Wiege. Pitch über die Raste wählen, dann Klemmschraube fest.")
    page(pdf, next(n), "OAK-Pod: 6 Stifte, Pod auf die Platte", pins(23, 24, 29, 35, 36, 41) + ['oak_pod', 'HWI_oak_lidar_*'], PL, (0, 0, -1), off=25, view=(35, -60), tools=["Hammer"], pad=10)
    page(pdf, next(n), "OAK-Board: 4 Abstandsbolzen, Board, 8 Schrauben", pins(19, 20, 21, 22) + ['HWS_oak_lidar_[3-9]', 'HWS_oak_lidar_10', 'BUY_oak_board'], ['oak_pod'] + PL,
         {'HWS_oak_lidar_[3579]': (0, 0, 1), '*': (0, 0, -1)}, off=25, view=(30, -60), tools=["Innensechskant 2,5", "Gabelschlüssel 5,5"], pad=10, note="Steckerkante J7–J11 zeigt nach vorn zu den Kameras.")
    page(pdf, next(n), "3 Front-Pods auf die Platte: Stifte in die Rasterlöcher, Laschenschraube", [f'HWS_cam_{c}_tab' for c in FRONT] + [f'{p}_{c}' for p in ('cam_pod', 'cam_cradle', 'BUY_cam') for c in FRONT],
         PL + ['HWI_cam_*_plate', 'oak_pod', 'BUY_oak_board'] + [f'H*_cam_{c}_[!t]*' for c in FRONT], {'*': (0, 0, -1)}, off=30, view=(30, -70), tools=["Innensechskant 2,5"],
         note="mono links, Farbe Mitte, mono rechts.", variants={'cam_pod_': []})
    page(pdf, next(n), "2 Seiten-Pods auf die Platte", [f'HWS_cam_{c}_tab' for c in SIDE] + [f'{p}_{c}' for p in ('cam_pod', 'cam_cradle', 'BUY_cam') for c in SIDE],
         PL + ['HWI_cam_*_plate', 'oak_pod', 'BUY_oak_board'] + [f'H*_cam_{c}_[!t]*' for c in SIDE], {'*': (0, 0, -1)}, off=30, view=(30, -20), tools=["Innensechskant 2,5"])
    page(pdf, next(n), "Flachbandkabel: 5 Module → OAK J7 / J9 / J10 / J11 / J8", ['BUY_ffc_*'], ['BUY_oak_board', 'oak_pod'] + [f'{p}_{c}' for p in ('cam_pod', 'cam_cradle', 'BUY_cam') for c in FRONT + SIDE],
         (0, 0, -1), off=0, view=(45, -100), note="mono L → J7, Farbe → J10 (oben), mono R → J11, Seite L → J9, Seite R → J8. Flach führen, 25 mm Schlaufe für den Pitch.")
    page(pdf, next(n), "Lidar-Beine: 8 Stifte, 4 Beine auf den OAK-Pod", pins(25, 26, 31, 32, 37, 38, 43, 44) + ['lidar_leg_*'], ['oak_pod', 'BUY_oak_board'] + PL, (0, 0, -1), off=25, view=(25, -60), tools=["Hammer"], pad=10)
    page(pdf, next(n), "Lidar-Platte: 8 Stifte, Platte, 4 Gewindestangen M3", pins(27, 28, 33, 34, 39, 40, 45, 46) + ['lidar_plate', 'BUY_rod_M3_*'], ['lidar_leg_*', 'oak_pod'] + PL,
         {'BUY_rod_M3_*': (0, 0, 1), '*': (0, 0, -1)}, off=30, view=(25, -60), pad=10, note="Gewindestangen: Muttern sind im Modell noch nicht vorgesehen (Befund F-SYNC-2).")
    page(pdf, next(n), "Ouster OS0: 2 Passstifte, Lidar aufsetzen, 4 Schrauben von unten", pins(47, 48) + ['BUY_ouster_os0', 'HWS_oak_lidar_1[1-4]'], ['lidar_plate', 'lidar_leg_*'],
         {'HWS_oak_lidar_1[1-4]': (0, 0, 1), '*': (0, 0, -1)}, off=45, view=(-18, -60), tools=["Innensechskant 2,5"], pad=5, focus=20)
    page(pdf, next(n), "Rücken-Pod: 4 Einschmelzmuttern, 2 Stifte, 4 Schrauben von unten", ['HWI_spine_*', 'HWP_spine_*', 'spine_pod', 'HWS_spine_*'], PL,
         {'HWS_spine_*': (0, 0, -1), '*': (0, 0, 1)}, off=20, view=(-30, -60), tools=["Lötkolben", "Innensechskant 2,5"], pad=5, focus=25)
    page(pdf, next(n), "Griff-Pod + Griff", ['HWI_handle_*', 'HWP_handle_*', 'handle_pod', 'HWS_handle_*', 'BUY_handle'], PL,
         {'BUY_handle': (0, 0, -1), 'HWS_handle_*': (0, 0, -1), '*': (0, 0, 1)}, off=25, view=(-25, -60), tools=["Lötkolben", "Innensechskant 2,5"], pad=5, focus=30)
    page(pdf, next(n), "Akku-Halter, V-Mount-Platte, Akku", ['HWI_bat_bracket_*', 'HWP_bat_bracket_*', 'bat_bracket', 'HWS_bat_bracket_*', 'BUY_vmount_plate', 'BUY_battery_VB99'], PL,
         {'BUY_battery_VB99': (0, -1, 0), 'BUY_vmount_plate': (0, -1, 0), 'HWS_bat_bracket_8[56]': (0, -1, 0), 'HWS_bat_bracket_*': (0, 0, -1), '*': (0, 0, 1)}, off=25, view=(20, -130), focus=30,
         tools=["Innensechskant 2,5", "Innensechskant 3/16\""], pad=10, note="1/4\"-20-Schrauben liegen der V-Mount-Platte bei (Länge am Teil prüfen).")
    page(pdf, next(n), "Mojave: Pod mit 2 Stiften, Einschmelzmuttern, Sensor, 2 Schrauben", ['HWP_mojave_*', 'HWI_mojave_*', 'mojave_pod', 'BUY_mojave', 'HWS_mojave_*'], PL,
         {'BUY_mojave': (0, 0, -1), 'HWS_mojave_*': (0, 0, -1), '*': (0, 0, 1)}, off=15, view=(-25, -70), tools=["Hammer", "Innensechskant 2,5"], pad=5, focus=25)
    page(pdf, next(n), "LCD-Pod: 2 Stifte, Einschmelzmutter, Schraube", ['HWP_lcd_*', 'HWI_lcd', 'lcd_pod', 'HWS_lcd'], PL, (0, 0, -1), off=15, view=(25, -60), tools=["Innensechskant 2,5"], pad=5, focus=25)
    page(pdf, next(n), "LCD-Kopf: Display, 90°-Buchse, ESP (Litzen gelötet), Deckel", ['BUY_lcd', 'BUY_plug_lcd_hdr90', 'BUY_esp32c3', 'BUY_cable_lcd_esp', 'lcd_lid', 'HWS_lcd_lid_*'], ['lcd_head'],
         {'BUY_lcd': (0, 1, 0), '*': (0, -1, 0)}, off=25, view=(15, 60), tools=["Lötkolben", "PH0"], note="ESP-USB-C zeigt durch den seitlichen Schlitz nach außen.")
    page(pdf, next(n), "LCD-Kopf auf den Pod: Achsbolzen, Scheibe, Sicherungsmutter", ['lcd_head', 'HWS_lcd_pivot', 'HWW_lcd_pivot', 'HWN_lcd_pivot'],
         ['lcd_pod', 'HWS_lcd', 'HWI_lcd', 'HWP_lcd_*', 'lcd_lid', 'BUY_lcd', 'BUY_esp32c3'], {'HWS_lcd_pivot': (1, 0, 0), 'HWW_lcd_pivot': (-1, 0, 0), 'HWN_lcd_pivot': (-1, 0, 0), '*': (0, 0, -1)},
         off=25, view=(20, 55), tools=["Innensechskant 2,5", "Gabelschlüssel 5,5"], note="Mutter nur so fest, dass der Kopf in seiner Stellung hält.", pad=10)
    page(pdf, next(n), "Phone: Träger, Halter (3 Schrauben), Riegel (2 Schrauben), iPhone", ['phone_mount', 'HWI_phone_*', 'phone_holder', 'HWS_phone_*', 'phone_latch', 'BUY_phone_iphone14pro'], PL,
         {'BUY_phone_iphone14pro': (0, 1, 0), 'HWS_phone_*': (0, 1, 0), '*': (0, 0, 1)}, off=25, view=(15, -150), focus=30, tools=["Lötkolben", "Innensechskant 2,5"], pad=10,
         note="Befestigung Phone-Träger → Platte ist im Modell nicht vorhanden (Befund F-SYNC-3).")
    page(pdf, next(n), "Hub in die Wanne (Ports nach außen), Wanne von unten an die Platte", ['hub_tray', 'BUY_hub_vemont', 'BUY_cable_hub', 'HWS_hub_*'], PL + ['HWI_hub_*'],
         (0, 0, 1), off=30, view=(-30, -40), focus=30, tools=["Innensechskant 2,5"], note="Alle 8 Ports zeigen nach außen (+x). Schrauben von unten durch die Senkung im Keil.")
    page(pdf, next(n), "USB: Hub-Ports, Verlängerung zur OAK, ESP, Akku, Mojave, Phone, Bestandskabel", ['BUY_cable_USB_*', 'BUY_cable_v8_*'],
         ['hub_tray', 'BUY_hub_vemont', 'BUY_oak_board', 'lcd_head', 'BUY_battery_VB99', 'BUY_mojave', 'BUY_phone_iphone14pro'] + PL,
         (0, 0, -1), off=0, view=(20, -60), note="Hüllkurven-Führung: Clips/Kanäle folgen. Hub-Festkabel + 0,3-m-Verlängerung + 90°-Adapter an OAK J4.", pad=10)
ikea.write_manifest('ikea/manifest.json', P['baseline'], DOCF)
print('pages', len(ikea.MANIFEST))
