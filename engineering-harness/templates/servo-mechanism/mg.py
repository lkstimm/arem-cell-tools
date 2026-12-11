"""OBX-G-100 Mini-Parallelgreifer v0.1 (Lukas 10 Dec 2026, 22:23): smallest functional parallel gripper around one
Feetech STS3215 (servo = structure), both jaws symmetric, printed joints only, ESP32-C3 + round GC9A01 LCD in a side pod.
Focus: stiffness + low-friction kinematics for contact force from servo current.

Servo frame (from SO-ARM100 STS3215_03a.step): body x +-22.7, y +-12.4, case z -17.7..17.0, output axis A1=(12.5, 0),
output horn face z 18.7, idler horn face z -17.7, horns d20, 4 holes d2.5 on PCD ~14; connectors at the bottom, x~-1.6.

Kinematics: two parallelograms in the x-y plane (tool axis = +x, grip direction = y, symmetry plane y = YC).
  side 1: crank A1 (servo, both horns) + idler B1 = A1 - (0, E); jaw 1 pins C1 = A1 + L e(t), D1 = B1 + L e(t)
  side 2: mirror about y = YC; crank 2 on body pin A2, coupled to crank 1 by a gear pair (m 1.25, z 20, r 12.5)
  closed at t = 0 (finger faces meet at y = YC); open at t = -40 deg -> ~36 mm gap.
Link plates sit in two layers outside the servo (top on the output horn face, bottom on the idler horn face);
jaws, body bosses live in the middle band, so every link straddles a fixed block -> no cantilever, short pins.
"""
import math, os
from pathlib import Path
import numpy as np
import build123d as bd

TEMPLATE_DIR = Path(__file__).resolve().parent
WORK_DIR = Path(os.environ.get("AREM_SERVO_OUTPUT", TEMPLATE_DIR / "output")).expanduser().resolve()
SERVO_STEP = Path(os.environ.get("AREM_SERVO_STEP", TEMPLATE_DIR / "inputs/STS3215_03a.step")).expanduser().resolve()

# ---------------- parameters ----------------
A1 = (12.5, 0.0)
M, ZT = 1.25, 20                      # gear module / teeth
RP = M * ZT / 2                       # 12.5
YC = RP                               # symmetry plane
A2 = (12.5, 2 * RP)                   # 25
E = 17.5                              # crank-idler offset (disk r11 + boss r5.5 + 1)
B1 = (12.5, -E)
B2 = (12.5, 2 * YC + E)               # 42.5
L = 28.0                              # link length
T_OPEN, T_CLOSE = -40.0, 3.0          # crank 1 angle range [deg]
TOP = (18.7, 22.7)                    # link layer on the output-horn face
GEAR_TOP = 25.7                       # gear face 7 mm (18.7..25.7)
BOT = (-21.7, -17.7)                  # link layer on the idler-horn face
MID = (-17.3, 18.3)                   # middle band: jaw blocks, body bosses (0.4 axial gap to the plates)
PIN_D, PIN_HOLE_RUN, PIN_HOLE_FIX = 6.0, 6.25, 6.1     # fixed members: slip fit (35 mm long bore, no press); pins held by head + press cap
BOSS_R = 5.5
CAP_SCREWS_Y = (0.5, 9.0)          # clear of the M4 insertion bores at y -8.7 (Rev B)
SV_CL_Y = 0.15                     # servo pocket clearance across (gear centre distance), Rev B
HORN_PCD_PTS = [(12.5 + dx, dy) for dx in (-4.9, 4.9) for dy in (-4.9, 4.9)]
FL = dict(x0=-52.6, x1=-43.0, r=32.0, pcd=49.0, d_hole=4.8)   # clamp 9.6 = OBX-P-080 / -081 Rev C -> same M4 screws
NECK = dict(x0=-43.0, x1=-31.0, r=14.0)
CRADLE_X0 = -31.0
SV = dict(x0=-22.7, x1=22.7, y=12.4, zb=-17.7, zt=17.0, cl=0.3)
FINGER = dict(x0=46.0, x1=78.0, t=7.0, z0=MID[0], z1=MID[0] + 22.0)
LCD = dict(d=38.2, tab_w=23.3, tab_r=26.5, t=4.6)
POD = dict(xc=-7.0, zc=0.0, r=25.5, y_face=-37.5, y_back=-24.0)
ESP = dict(w=22.5, h=18.0, t=3.5)
BEZEL_SCREWS = [(POD['xc'] + 22.6 * math.cos(math.radians(a)), 22.6 * math.sin(math.radians(a))) for a in (45, -45)]


# ---------------- helpers ----------------
def box(x0, x1, y0, y1, z0, z1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)

def cylz(x, y, r, z0, z1):
    return bd.Pos(x, y, (z0 + z1) / 2) * bd.Cylinder(r, z1 - z0)

def cyly(x, z, r, y0, y1):
    return bd.Pos(x, (y0 + y1) / 2, z) * bd.Rot(90, 0, 0) * bd.Cylinder(r, abs(y1 - y0))

def cylx(y, z, r, x0, x1):
    return bd.Pos((x0 + x1) / 2, y, z) * bd.Rot(0, 90, 0) * bd.Cylinder(r, abs(x1 - x0))

def slot_plate(p0, r0, p1, r1, z0, z1):
    """hull of two circles, extruded in z"""
    (x0, y0), (x1, y1) = p0, p1
    a = math.atan2(y1 - y0, x1 - x0); n = (-math.sin(a), math.cos(a))
    pts = [(x0 + n[0] * r0, y0 + n[1] * r0), (x1 + n[0] * r1, y1 + n[1] * r1),
           (x1 - n[0] * r1, y1 - n[1] * r1), (x0 - n[0] * r0, y0 - n[1] * r0)]
    s = bd.Pos(0, 0, z0) * bd.extrude(bd.Polygon(*pts, align=None), amount=z1 - z0, dir=(0, 0, 1))
    return s + cylz(x0, y0, r0, z0, z1) + cylz(x1, y1, r1, z0, z1)

def rotz(shape, ang, about):
    return bd.Pos(about[0], about[1], 0) * bd.Rot(0, 0, ang) * bd.Pos(-about[0], -about[1], 0) * shape

def mirror_y(shape):
    return shape.mirror(bd.Plane(origin=(0, YC, 0), z_dir=(0, 1, 0)))


# ---------------- gear (involute, sector) ----------------
def gear_profile(cx, cy, phase_deg, sector, backlash=0.25):
    """closed polygon of an involute spur gear sector (body angles in deg) centred (cx, cy)."""
    alpha = math.radians(20)
    rp, rb = RP, RP * math.cos(alpha)
    ra, rf = RP + M, RP - 1.25 * M
    pitch_ang = 2 * math.pi / ZT
    # half tooth thickness angle at pitch circle (minus backlash)
    s_half = (math.pi * M / 2 - backlash) / (2 * rp)
    inv = lambda a: math.tan(a) - a
    inv_p = inv(alpha)
    def flank(sign, tooth_c):
        pts = []
        for r in np.linspace(max(rb, rf), ra, 10):
            a = math.acos(min(1, rb / r)); th = s_half + inv_p - inv(a)
            ang = tooth_c + sign * th
            pts.append((r, ang))
        return pts
    s0, s1 = [math.radians(v) for v in sector]
    n0 = math.ceil((s0 - math.radians(phase_deg)) / pitch_ang); n1 = math.floor((s1 - math.radians(phase_deg)) / pitch_ang)
    poly = []
    poly.append((rf, s0))
    for k in range(n0, n1 + 1):
        tc = math.radians(phase_deg) + k * pitch_ang
        right = flank(-1, tc)                    # lower-angle flank
        left = flank(+1, tc)[::-1]
        poly.append((rf, right[0][1]))
        poly += right
        poly += left
        poly.append((rf, left[-1][1]))
    poly.append((rf, s1))
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for r, a in poly]

def gear_sector_solid(cx, cy, phase, sector, z0, z1):
    prof = gear_profile(cx, cy, phase, sector)
    # close through the centre so the sector is a solid wedge+teeth
    pts = [(cx, cy)] + prof
    return bd.Pos(0, 0, z0) * bd.extrude(bd.Polygon(*pts, align=None), amount=z1 - z0, dir=(0, 0, 1))


# ---------------- moving parts (at t = 0, closed) ----------------
C1 = (A1[0] + L, A1[1]); D1 = (B1[0] + L, B1[1])

def crank1_top():
    p = cylz(*A1, 11.0, TOP[0], TOP[1]) + slot_plate(A1, 7.0, C1, BOSS_R, *TOP)
    p += gear_sector_solid(*A1, 90.0, (72, 148), TOP[0], GEAR_TOP)    # tooth centred at 90 deg (toward A2)
    p -= cylz(*A1, 3.2, TOP[0] - 1, GEAR_TOP + 1)                     # horn centre screw access
    for (x, y) in HORN_PCD_PTS:
        p -= cylz(x, y, 1.35, TOP[0] - 1, GEAR_TOP + 1)              # d2.7: horn screws (servo bag), M2/M2.5
        p -= cylz(x, y, 2.4, TOP[1] - 1.6, GEAR_TOP + 1)             # head counterbore
    p -= cylz(*C1, PIN_HOLE_RUN / 2, TOP[0] - 1, TOP[1] + 1)
    p.label = "crank1_top"; return p

def crank1_bot():
    p = cylz(*A1, 11.0, BOT[0], BOT[1]) + slot_plate(A1, 7.0, C1, BOSS_R, *BOT)
    p -= box(A1[0] - 20, A1[0] - 9.6, -20, 20, BOT[0] - 1, BOT[1] + 1)                       # trimmed toward the servo plugs
    p -= cylz(*A1, 3.2, BOT[0] - 1, BOT[1] + 1)
    for (x, y) in HORN_PCD_PTS:
        p -= cylz(x, y, 1.35, BOT[0] - 1, BOT[1] + 1)
        p -= cylz(x, y, 2.4, BOT[0] - 1, BOT[0] + 1.6)
    p -= cylz(*C1, PIN_HOLE_RUN / 2, BOT[0] - 1, BOT[1] + 1)
    p.label = "crank1_bot"; return p

def link_plate(p0, layer):
    p1 = (p0[0] + L, p0[1])
    p = slot_plate(p0, BOSS_R, p1, BOSS_R, *layer)
    p -= cylz(*p0, PIN_HOLE_RUN / 2, layer[0] - 1, layer[1] + 1) + cylz(*p1, PIN_HOLE_RUN / 2, layer[0] - 1, layer[1] + 1)
    return p

def crank2_top():
    p = cylz(*A1, 9.0, TOP[0], TOP[1]) + slot_plate(A1, 7.0, C1, BOSS_R, *TOP)
    # gear 2 = mirror of gear 1 rotated by half a pitch -> tooth/gap mesh
    p += gear_sector_solid(*A1, 90.0 + 180.0 / ZT, (72, 148), TOP[0], GEAR_TOP)
    p += cylz(*A1, 6.5, TOP[1] - 0.5, GEAR_TOP)                        # Rev C: hub to gear height - pin A2 cap sits on it (was floating 3 mm)
    p -= cylz(*A1, PIN_HOLE_RUN / 2, TOP[0] - 1, GEAR_TOP + 1)
    p -= cylz(*A1, 4.9, TOP[1], GEAR_TOP + 1)          # cap pocket in the gear hub: cap seats flat on the plate (Lukas 11 Dec)
    p -= cylz(*C1, PIN_HOLE_RUN / 2, TOP[0] - 1, TOP[1] + 1)
    p = mirror_y(p)                                    # built in side-1 frame, mirrored onto A2
    p.label = "crank2_top"; return p

def jaw1():
    zb, zt = MID
    blk = slot_plate(C1, 6.5, D1, 6.5, zb, zt) + box(C1[0] - 6.5, FINGER['x0'] + 2, D1[1], YC - 1.5, zb, zt)
    fin = box(FINGER['x0'] - 4, FINGER['x1'], YC - FINGER['t'], YC, FINGER['z0'], FINGER['z1'])
    fin -= box(FINGER['x1'] - 8, FINGER['x1'] + 1, YC - FINGER['t'] - 1, YC - 4.0, FINGER['z0'] - 1, FINGER['z1'] + 1)  # tip taper
    for k in range(6):                                                    # 0.6 mm grip grooves on the face
        x = FINGER['x0'] + 4 + k * 4.5
        fin -= box(x, x + 1.2, YC - 0.6, YC + 1, FINGER['z0'] - 1, FINGER['z1'] + 1)
    j = blk + fin
    j -= cylz(*C1, PIN_HOLE_FIX / 2, zb - 1, zt + 1) + cylz(*D1, PIN_HOLE_FIX / 2, zb - 1, zt + 1)
    j -= box(C1[0] - 3, C1[0] + 3, D1[1] + 6.5, C1[1] - 6.5, zb + 4, zt - 4)          # lighten between pins
    j.label = "jaw1"; return j

def pin(length):
    p = bd.Cylinder(PIN_D / 2, length + 1.6, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    p += bd.Cylinder(4.5, 1.6, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    p = p.translate((0, 0, 0))
    return p

def pin_cap():
    c = bd.Cylinder(4.5, 3.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    c -= bd.Cylinder(2.88, 2.4, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))   # press onto d6 pin end
    return c

PIN_LEN = (BOT[1] - BOT[0]) + 0.4 + (MID[1] - MID[0]) + 0.4 + (TOP[1] - TOP[0]) + 2.2  # through both plates + 2.2 into cap
PIN_LEN_A2 = PIN_LEN + (GEAR_TOP - TOP[1])


# ---------------- body ----------------
def body():
    b = cylx(YC, 0, FL['r'], FL['x0'], FL['x1'])
    for k in range(6):
        a = math.radians(30 + 60 * k)
        b -= cylx(YC + FL['pcd'] / 2 * math.cos(a), FL['pcd'] / 2 * math.sin(a), FL['d_hole'] / 2, FL['x0'] - 1, FL['x1'] + 1)
    b += cylx(YC, 0, NECK['r'], NECK['x0'], NECK['x1'] + 0.5)
    # cradle: back wall, floor (with pocket for the bottom land), side walls
    ys = SV['y'] + SV['cl']
    b += box(CRADLE_X0, SV['x0'] - SV['cl'], -ys - 3, ys + 3, -21.7, 17.3)                   # back wall 8 thick (cap screw inserts)
    b += box(CRADLE_X0, -6.0, -ys - 3, ys + 3, -21.7, -15.9 - SV['cl'])                         # floor under the back of the case
    b -= box(-17.4 - SV['cl'], -5.6, -9.2 - SV['cl'], 9.2 + SV['cl'], -18.0, -15.0)             # pocket for the bottom land (x/y lock)
    b += box(CRADLE_X0, 0.0, -ys - 3, -ys, -21.7, 17.3)                                         # -y wall
    b += box(CRADLE_X0, 0.0, ys, ys + 3, -21.7, 17.3)                                           # +y wall
    # -y frame with idler boss B1 and the LCD pod
    zb, zt = MID
    b += box(-6.0, B1[0], B1[1] - 4, -ys, zb, zt) + cylz(*B1, BOSS_R + 0.5, zb, zt)
    b += box(-6.0, 4.0, POD['y_back'] - 1, -ys, zb, zt)
    pod = cyly(POD['xc'], POD['zc'], POD['r'], POD['y_face'], POD['y_back'])
    pod += box(POD['xc'] - LCD['tab_r'] - 2.5, POD['xc'], POD['y_face'], POD['y_back'], -LCD['tab_w'] / 2 - 3, LCD['tab_w'] / 2 + 3)
    pod += box(POD['xc'] - 10, -6.0, POD['y_back'] - 0.5, -ys, -POD['r'] + 4, POD['r'] - 4)  # pod -> cradle web
    b += pod
    # +y frame with crank-2 pivot A2 and idler boss B2
    b += box(-6.0, A2[0], ys, B2[1] + BOSS_R, zb, zt) - box(-1, 7, ys + 3, B2[1] - 2, zb + 4, zt - 4)   # frame, lightened
    b += cylz(*A2, BOSS_R + 1.0, zb, zt) + cylz(*B2, BOSS_R + 0.5, zb, zt)
    # servo pocket (keep it clean)
    b -= box(SV['x0'] - SV['cl'], SV['x1'] + 5, -ys, ys, -15.9 - SV['cl'], 30)
    b -= box(-6.0, SV['x1'] + 5, -ys, ys, -30, 30)                                               # connectors / horn zone open
    # pins in the body: press (fix) at A2, B1, B2
    for p in (A2, B1, B2):
        b -= cylz(*p, PIN_HOLE_FIX / 2, zb - 1, zt + 1)
    # LCD pod cavity: LCD from the front onto a 1.5 ledge, ESP32-C3 behind it, USB-C out at the bottom
    y_lcd_back = POD['y_face'] + 1.6 + LCD['t']                          # bezel 1.6
    b -= cyly(POD['xc'], POD['zc'], LCD['d'] / 2 + 0.35, POD['y_face'] - 1, y_lcd_back + 0.2)
    b -= box(POD['xc'] - LCD['tab_r'] - 0.8, POD['xc'], POD['y_face'] - 1, y_lcd_back + 0.2, -LCD['tab_w'] / 2 - 0.35, LCD['tab_w'] / 2 + 0.35)
    b -= cyly(POD['xc'], POD['zc'], LCD['d'] / 2 - 1.5, y_lcd_back, y_lcd_back + 5.5)          # cavity behind the LCD (wires)
    ye = (y_lcd_back + 2.0, y_lcd_back + 2.0 + ESP['t'] + 0.4)
    b -= box(POD['xc'] - ESP['w'] / 2 - 0.25, POD['xc'] + ESP['w'] / 2 + 0.25, ye[0], ye[1], -ESP['h'] / 2 - 0.25, ESP['h'] / 2 + 0.25)
    b -= box(POD['xc'] - 6.5, POD['xc'] + 6.5, ye[0] - 2, ye[1] + 1.5, -POD['r'] - 1, -ESP['h'] / 2 + 1)   # USB-C plug channel out of the bottom
    # bezel screws: 2 x M2 into nuts from the pod side
    for (bx, bz) in BEZEL_SCREWS:
        b -= cyly(bx, bz, 0.85, POD['y_face'] - 1, POD['y_face'] + 9)                                # M2 self-tapping pilot d1.7
    # cap screw inserts (ruthex M3, d4.0 x 7) in the back wall
    for y in (-8.0, 8.0):
        b -= cylz(-27.0, y, 2.0, 10.0, 17.4)
    b.label = "body"; return b

def cap():
    ys = SV['y'] + SV['cl']
    c = box(CRADLE_X0, -4.0, -ys - 3, ys + 3, 17.3, 21.3)
    for x in (-18.0, -8.0):
        for y in (-6.0, 6.0):
            c += box(x - 2, x + 2, y - 2, y + 2, 17.3 - 0.4, 17.3)        # 0.4 crush pads onto the servo top
    for y in CAP_SCREWS_Y:
        c -= cylz(-27.0, y, 1.7, 15, 25) + cylz(-27.0, y, 2.9, 19.3, 25)  # M3 clearance + DIN 912 head
    c.label = "cap"; return c

def bezel():
    y0 = POD['y_face']
    g = cyly(POD['xc'], 0, POD['r'] - 0.0, y0 - 1.6, y0) + box(POD['xc'] - LCD['tab_r'] - 2.5, POD['xc'], y0 - 1.6, y0, -LCD['tab_w'] / 2 - 3, LCD['tab_w'] / 2 + 3)
    g -= cyly(POD['xc'], 0, 33.6 / 2, y0 - 3, y0 + 1)                     # view window (active d32.4)
    for (bx, bz) in BEZEL_SCREWS:
        g -= cyly(bx, bz, 1.2, y0 - 3, y0 + 1)
    g.label = "bezel"; return g


def servo():
    if not SERVO_STEP.is_file():
        raise FileNotFoundError(f"Servo STEP missing: {SERVO_STEP}. Set AREM_SERVO_STEP to the upstream STS3215_03a.step.")
    s = bd.import_step(str(SERVO_STEP)); s.label = "BUY_sts3215"; return s


def assembly(t1=0.0):
    """moving parts at crank-1 angle t1 (deg). Side 2 mirrors."""
    dx, dy = L * (math.cos(math.radians(t1)) - 1), L * math.sin(math.radians(t1))
    parts = {}
    parts['crank1_top'] = rotz(crank1_top(), t1, A1)
    parts['crank1_bot'] = rotz(crank1_bot(), t1, A1)
    parts['idler1_top'] = rotz(link_plate(B1, TOP), t1, B1)
    parts['idler1_bot'] = rotz(link_plate(B1, BOT), t1, B1)
    parts['jaw1'] = bd.Pos(dx, dy, 0) * jaw1()
    parts['crank2_top'] = mirror_y(rotz(mirror_y(crank2_top()), t1, A1))
    parts['crank2_bot'] = mirror_y(rotz(link_plate(A1, BOT), t1, A1))
    parts['idler2_top'] = mirror_y(rotz(link_plate(B1, TOP), t1, B1))
    parts['idler2_bot'] = mirror_y(rotz(link_plate(B1, BOT), t1, B1))
    parts['jaw2'] = mirror_y(bd.Pos(dx, dy, 0) * jaw1())
    return parts
