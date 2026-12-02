import ctypes
import math
import os
import random
import sys
import time
from dataclasses import dataclass, field

try:
    from qr_scanner import read_qr
except Exception:
    read_qr = None

from sounds import SoundFX

try:
    import cv2
    import numpy as np
    import mediapipe as mp
except ImportError as _err:
    print(f"Missing dependency: {_err}")
    print("Install everything with:\n    pip install opencv-python mediapipe==0.10.14 numpy pygame")
    sys.exit(1)

if not hasattr(mp, "solutions"):
    print("This mediapipe build has no legacy 'solutions' API.")
    print("Install a compatible version:\n    pip install mediapipe==0.10.14")
    sys.exit(1)


#TODO: add a command-line option to disable the Windows-only focus hack
WINDOW_NAME = "SLIME ELEMENTAL WAND"
CAM_SOURCE = 0
CAM_W, CAM_H = 1280, 720
PROC_W = 640

#TODO: WAND SPEED, SPELL_SIZE, SPELL_HIT_RADIUS, SPELL_RANGE, SPELL_TRAIL, ATTACK_COOLDOWN, TARGET_GLOW_TIME, POINTS_PER_KILL, POINTS_BOSS
SPELL_SPEED = 1800.0
SPELL_SIZE = 11.0
SPELL_HIT_RADIUS = 15.0
SPELL_RANGE = 2600.0
SPELL_TRAIL = 12
ATTACK_COOLDOWN = 0.30
TARGET_GLOW_TIME = 1.0
POINTS_PER_KILL = 5
POINTS_BOSS = 50

#TODO: PINCH - CREATE A SINGLE ATTACK
PINCH_ON = 0.38
PINCH_OFF = 0.55
PINCH_SETTLE = 0.15

#TODO:SHOCKWAVE - now one of the scan powers (the double pinch was removed)
SHOCKWAVE_RANGE = 640.0
SHOCKWAVE_HEIGHT = 500.0
SHOCKWAVE_TIME = 0.45

#TODO: GROUND - CREATE HOLES, CRACKS, AND REGENERATE
GROUND_FRAC = 0.05
SEGMENTS = 64
HOLE_ROCK_GROW = 1.3
HOLE_BOMB_RADIUS = 48.0
CRACK_TIME = 0.15
CRUMBLE_STAGGER = 0.05
GROUND_RECOVERY_TIME = 8.0
GROUND_REGROW_TIME = 1.2
GROUND_HEAL_STAGGER = 0.08
FALL_GRAVITY = 2200.0
FOOT_REACH = 14.0

#TODO: START - COUNTDOWN, GO
THUMB_HOLD = 0.5
COUNTDOWN_SECONDS = 3
GO_TIME = 0.7

#TODO: MOUTH - DETECT OPEN / CLOSED
MOUTH_ON = 0.38
MOUTH_OFF = 0.24

#TODO: SLIME - HEAD TURN / TILT, SPEED, LIVES, INVULNERABILITY
YAW_DEADZONE = 0.05
YAW_FULL = 0.22
ROLL_DEADZONE = 6.0
ROLL_FULL = 24.0
SLIME_SPEED = 400.0
SLIME_SMOOTH = 7.0
START_LIVES = 3
INVULN_TIME = 1.6
FX_TIME = 3.0

#TODO: BOMB - DETECT LANDING, BLAST RADIUS
BOMB_RADIUS = 95.0

#TODO: ELEMENTAL POWERS (cast by scanning ingredient cards) - BREATH LENGTH / RANGE, FREEZE TIME, LIGHTNING BOUNCES
ACTIVATE_COOLDOWN = 0.9
BREATH_MAX = 1.8
BREATH_RANGE = 1450.0
BREATH_HIT_EXTRA_LENGTH = 700.0
BREATH_HIT_EXTRA_RADIUS = 30.0
FREEZE_TIME = 3.0
FREEZE_SLOW = 0.25
LIGHTNING_BOUNCES = 5
LIGHTNING_SPEED = 1900.0
BOOST_TIME = 6.0
BOOST_MULT = 1.6

#TODO: BOSS - HEALTH, SCORE, ATTACK COST, STRIKE SPEED, SPAWN RATE
BOSS_HP = 5
BOSS_FIRST_SCORE = 50
BOSS_SCORE_STEP = 50
BOSS_WARN_TIME = 3.0
BOSS_ATTACK_COST = 30
BOSS_HP_GAIN = 1
BOSS_HP_MAX = 10
BOSS_STRIKE_BASE = 2.8
BOSS_STRIKE_STEP = 0.2
BOSS_STRIKE_MIN = 1.1
ROUND_SPAWN_GAIN = 0.10
ROUND_SPAWN_MAX = 10
SPAWN_INTERVAL_MIN = 0.5
BOSS_STRIKE_TIME = 0.45
BOSS_DEATH_TIME = 1.4          # how long the boss takes to die (game seconds, shown in slow motion)
BALL_SPEED = 1000.0           # fireball / ice ball speed
BALL_SIZE = 15.0
SLIME_DEATH_TIME = 0.9        # slime melting animation before GAME OVER (game seconds, slow motion)

# INGREDIENT COMBINATION / ALIEN PARALYSIS
# Must match the printed cards from make_cards.py exactly (6 cards - "Alien Crystal" had no card, so it was removed).
INGREDIENTS = ["Dragon Scale", "Moon Dust", "Frog Toe", "Glitter",
               "Mystery Sock", "Phoenix Feather"]
# The slime's power now comes from the ingredients you scan (no more eating falling balls).
INGREDIENT_POWER = {"Dragon Scale": "fire", "Phoenix Feather": "fire",
                    "Moon Dust": "ice", "Frog Toe": "ice",
                    "Glitter": "lightning", "Mystery Sock": "shockwave"}
KILLS_FOR_POWER = 6          # stones / bombs you must destroy before the ingredient scan power appears
SCAN_EVERY = 3               # read the QR code every N frames (full-size QR detection every frame made the game lag)
COMBO_TIME = 18.0
RECOVERY_TIME = 14.0
CHALLENGE_SLOW = 0.28
ALIEN_SHOT_INTERVAL = 3.4
ALIEN_SHOT_SPEED = 360.0
ALIEN_PARALYSIS_TIME = 9999.0

#TODO: DIFFICULTY - SCORE, FALL SPEED
DIFF_SCORE = 300.0
FALL_SPEED_START = 125.0
FALL_SPEED_GAIN = 290.0

#TODO: COLORS
WHITE = (255, 255, 255)
GOLD = (0, 215, 255)
PINK = (190, 150, 255)
MINT = (190, 255, 200)
CYAN = (255, 255, 0)
RED = (80, 80, 255)
FONT = cv2.FONT_HERSHEY_DUPLEX
FINGER_COLORS = [(0, 165, 255), (0, 255, 255), (0, 255, 0), (255, 200, 0), (255, 0, 255)]

#TODO: ELEMENTS - FIRE, ICE, LIGHTNING
ELEMS = {"fire": ("FIRE", (30, 110, 250)), "ice": ("ICE", (255, 200, 90)), "shockwave": ("SHOCKWAVE", (0, 215, 255)),
         "lightning": ("LIGHTNING", (40, 235, 255))}

FACE_CONTOURS = list(mp.solutions.face_mesh.FACEMESH_CONTOURS)
HAND_CONNECTIONS = list(mp.solutions.hands.HAND_CONNECTIONS)
OVAL_IDX = np.array([10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
                     152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109])



#TODO: GAME HELPERS - Easing, clamping, drawing, smoothing, debouncing, hand tracking, face tracking, ground management
class Obj:
    def __init__(self, **values):
        self.__dict__.update(values)

#TODO: Makes the animation move fast at first and slow down at the end.
def ease_out(k):
    k = min(1.0, max(0.0, k))
    return 1 - (1 - k) ** 3

#TODO: Makes the animation move slow at first and fast at the end.
def ease_back(k):
    k = min(1.0, max(0.0, k))
    c1 = 1.70158
    return 1 + (c1 + 1) * (k - 1) ** 3 + c1 * (k - 1) ** 2

#TODO: Keeps a value between a minimum and a maximum.
def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v

#TODO: Converts the x and y coordinates into whole numbers.
def ip(x, y):
    return (int(x), int(y))

#TODO: Makes a color darker or brighter.
def scale_col(col, f):
    f = max(0.0, f)
    return (min(255, int(col[0] * f)), min(255, int(col[1] * f)), min(255, int(col[2] * f)))

#TODO: Mixes a color with white to make it look lighter.
def mix_white(col, t):
    return (int(col[0] + (255 - col[0]) * t), int(col[1] + (255 - col[1]) * t), int(col[2] + (255 - col[2]) * t))

#TODO: Checks how close a point is to a line.
def seg_dist(x0, y0, x1, y1, px, py):
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy
    if length2 < 1e-9:
        return math.hypot(px - x0, py - y0)
    t = clamp(((px - x0) * dx + (py - y0) * dy) / length2, 0.0, 1.0)
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))

#TODO: Creates a jagged line, like a lightning bolt.
def jag(x0, y0, x1, y1, n, amp):
    pts = [(x0, y0)]
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) + 1e-6
    nx, ny = -dy / length, dx / length
    for i in range(1, n):
        t = i / n
        offset = random.uniform(-amp, amp)
        pts.append((x0 + dx * t + nx * offset, y0 + dy * t + ny * offset))
    pts.append((x1, y1))
    return np.array(pts, np.int32)

#TODO: Draws text on an image with optional outline and alignment.
def put_text(img, text, x, y, scale, color, thick=1, anchor="left", outline=True):
    (tw, _), _ = cv2.getTextSize(text, FONT, scale, thick)
    if anchor == "center":
        x -= tw // 2
    elif anchor == "right":
        x -= tw
    org = (int(x), int(y))
    if outline:
        cv2.putText(img, text, org, FONT, scale, (0, 0, 0), thick + 3, cv2.LINE_AA)
    cv2.putText(img, text, org, FONT, scale, color, thick, cv2.LINE_AA)

#TODO: Draws a semi-transparent rectangle on an image.
def draw_panel(img, x0, y0, x1, y1, alpha=0.55):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = (img[y0:y1, x0:x1] * (1 - alpha)).astype(np.uint8)

#TODO: Draws a circle that shows progress.
def draw_progress_ring(img, center, radius, frac, color, thick=6):
    cv2.circle(img, center, radius, (0, 0, 0), thick + 3, cv2.LINE_AA)
    if frac > 0:
        cv2.ellipse(img, center, (radius, radius), -90, 0, 360 * min(1.0, frac), color, thick, cv2.LINE_AA)

#TODO: Draws a colored shape on the image with adjustable transparency.
def fill_poly_alpha(img, poly, color, alpha):
    poly = np.asarray(poly).astype(np.int32)
    H, W = img.shape[:2]
    x, y, bw, bh = cv2.boundingRect(poly)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + bw), min(H, y + bh)
    if x1 <= x0 or y1 <= y0:
        return
    sub = img[y0:y1, x0:x1]
    overlay = sub.copy()
    cv2.fillPoly(overlay, [(poly - [x0, y0]).astype(np.int32)], color, cv2.LINE_AA)
    img[y0:y1, x0:x1] = cv2.addWeighted(overlay, alpha, sub, 1 - alpha, 0)

#TODO: Creates points around an oval shape.
def ellipse_points(cx, cy, rx, ry, n=32):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([cx + rx * np.cos(t), cy + ry * np.sin(t)], 1)

#TODO:Draws a heart shape on the image.
def draw_heart(img, x, y, size, col):
    r = max(1, int(size * 0.5))
    cv2.circle(img, (int(x - r * 0.9), int(y)), r, col, -1, cv2.LINE_AA)
    cv2.circle(img, (int(x + r * 0.9), int(y)), r, col, -1, cv2.LINE_AA)
    tri = np.array([(x - r * 1.75, y + r * 0.35), (x + r * 1.75, y + r * 0.35), (x, y + r * 2.3)], np.int32)
    cv2.fillPoly(img, [tri], col, cv2.LINE_AA)

#TODO: Brings the game window to the front so it becomes active.
def force_window_focus(title):
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            user32.ShowWindow(hwnd, 5)
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass

#TODO: Draws the hand's fingers and joints on the screen.
def draw_hand_skeleton(img, pts, u):
    thick, outline = max(2, int(3 * u)), max(5, int(7 * u))
    p = pts.astype(int)
    for a, b in HAND_CONNECTIONS:
        cv2.line(img, tuple(p[a]), tuple(p[b]), (0, 0, 0), outline, cv2.LINE_AA)
    for a, b in HAND_CONNECTIONS:
        cv2.line(img, tuple(p[a]), tuple(p[b]), FINGER_COLORS[(max(a, b) - 1) // 4], thick, cv2.LINE_AA)
    for i, q in enumerate(p):
        r = int((7 if i in (4, 8) else 4) * u)
        col = (255, 255, 255) if i == 0 else FINGER_COLORS[(i - 1) // 4]
        cv2.circle(img, tuple(q), r + 2, (0, 0, 0), -1, cv2.LINE_AA)
        cv2.circle(img, tuple(q), r, col, -1, cv2.LINE_AA)


#TODO: HAND TRACKING (thumbs-up, pinch, pointer, finger ratios)
class OneEuro:

    #TODO: Sets the filter's starting settings.
    def __init__(self, min_cutoff=2.0, beta=0.05, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.t = None

    #TODO: Resets the filter's time tracking.
    def reset(self):
        self.t = None

    #TODO: Calculates how much to smooth the movement.
    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    #TODO: Smooths the movement to make it less shaky while tracking.
    def __call__(self, p, t):
        p = np.asarray(p, dtype=np.float64)
        if self.t is None:
            self.x, self.dx, self.t = p, np.zeros(2), t
            return p
        dt = max(t - self.t, 1e-3)
        dx = (p - self.x) / dt
        a = self._alpha(self.d_cutoff, dt)
        self.dx = a * dx + (1 - a) * self.dx
        cutoff = self.min_cutoff + self.beta * float(np.linalg.norm(self.dx))
        a = self._alpha(cutoff, dt)
        self.x = a * p + (1 - a) * self.x
        self.t = t
        return self.x


class Debounce:
    #TODO: Sets how many frames are needed to turn on or off.
    def __init__(self, n_on, n_off):
        self.n_on, self.n_off = n_on, n_off
        self.on_count = self.off_count = 0
        self.state = False
    #TODO: Checks whether a signal stays on or off long enough before changing its state.
    def update(self, raw):
        if raw:
            self.on_count, self.off_count = self.on_count + 1, 0
        else:
            self.off_count, self.on_count = self.off_count + 1, 0
        if not self.state and self.on_count >= self.n_on:
            self.state = True
        elif self.state and self.off_count >= self.n_off:
            self.state = False
        return self.state

#TODO: Stores information about the hand detected by the camera.
@dataclass
class HandState:
    hands: list = field(default_factory=list)
    names: list = field(default_factory=list)
    thumbs: bool = False
    pinches: dict = field(default_factory=dict)
    pointers: dict = field(default_factory=dict)
    ratios: dict = field(default_factory=dict)

    #TODO: Checks if at least one hand is detected.
    @property
    def present(self):
        return len(self.hands) > 0


#TODO: Tracks the hand's position, gestures, and movements using MediaPipe.
class HandTracker:
    FOLD = 1.10
    NAMES = ("LEFT", "RIGHT")

    #TODO: Sets the hand detection settings and initializes the tracker.
    def __init__(self):
        self.hands = mp.solutions.hands.Hands(
            max_num_hands=2, model_complexity=0,
            min_detection_confidence=0.6, min_tracking_confidence=0.5)
        self.thumb_debounce = Debounce(3, 4)
        self.pointer_filter = {n: OneEuro() for n in self.NAMES}
        self.pinch_state = {n: False for n in self.NAMES}
        self.last_hand_time = {n: None for n in self.NAMES}

    #TODO:Calculates the finger's length compared to the palm.
    @staticmethod
    def finger_ratio(pts, tip, pip):
        return np.linalg.norm(pts[tip] - pts[0]) / (np.linalg.norm(pts[pip] - pts[0]) + 1e-6)

    #TODO:Resets the hand's pinch state and movement filter.
    def reset_hand(self, name):
        self.pinch_state[name] = False
        self.pointer_filter[name].reset()

    #TODO:Checks if the hand is making a thumbs-up gesture.
    def is_thumbs_up(self, pts):
        size = float(np.linalg.norm(pts[9] - pts[0])) + 1e-6
        rise = pts[0][1] - pts[4][1]
        folds = [self.finger_ratio(pts, 8, 6), self.finger_ratio(pts, 12, 10),
                 self.finger_ratio(pts, 16, 14), self.finger_ratio(pts, 20, 18)]
        return bool(rise > 0.8 * size and pts[4][1] < pts[3][1] < pts[2][1]
                    and abs(pts[4][0] - pts[0][0]) < 1.2 * rise and max(folds) < self.FOLD)

    #TODO:Detects hands and gets their positions and labels from the camera.
    def read_hands(self, result, w, h):
        found = []
        for k, hand_lms in enumerate(result.multi_hand_landmarks[:2]):
            pts = np.array([(p.x * w, p.y * h) for p in hand_lms.landmark], dtype=np.float32)
            label = ""
            try:
                label = result.multi_handedness[k].classification[0].label.upper()
            except Exception:
                pass
            found.append([label, pts])
        for item in found:
            if item[0] not in self.NAMES:
                item[0] = "RIGHT"
        return found

    #TODO:Processes hand movements and detects thumbs-up and pinch gestures.
    def process(self, rgb, w, h, now):
        state = HandState()
        result = self.hands.process(rgb)
        thumbs_now = False
        if result.multi_hand_landmarks:
            for name, pts in self.read_hands(result, w, h):
                state.hands.append(pts)
                state.names.append(name)
                if self.is_thumbs_up(pts):
                    thumbs_now = True
                palm_width = float(np.linalg.norm(pts[5] - pts[17])) + 1e-6
                ratio = float(np.linalg.norm(pts[4] - pts[8])) / palm_width
                if self.pinch_state[name]:
                    if ratio > PINCH_OFF:
                        self.pinch_state[name] = False
                elif ratio < PINCH_ON:
                    self.pinch_state[name] = True
                state.pinches[name] = self.pinch_state[name]
                state.ratios[name] = ratio
                state.pointers[name] = self.pointer_filter[name]((pts[4] + pts[8]) / 2, now)

                self.last_hand_time[name] = now
        for name in self.NAMES:
            if name not in state.pinches:
                self.reset_hand(name)
                self.last_hand_time[name] = None
        state.thumbs = self.thumb_debounce.update(thumbs_now)
        return state

    #TODO:Closes the hand tracker and releases its resources.
    def close(self):
        self.hands.close()


#TODO: FACE TRACKING (landmarks, smoothing, yaw, roll, mouth open)
class FaceTracker:
    #TODO:Initializes the face tracker and sets the starting values.
    def __init__(self):
        self.mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=False,
            min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.pts = None
        self.raw = None
        self.last_seen = 0.0

    #TODO:Detects the face, tracks its landmarks, and smooths head movements.
    def process(self, rgb, w, h, now):
        result = self.mesh.process(rgb)
        if result.multi_face_landmarks:
            lm = result.multi_face_landmarks[0].landmark
            new = np.array([(p.x * w, p.y * h) for p in lm], dtype=np.float32)
            self.raw = new
            if self.pts is None or now - self.last_seen > 0.5:
                self.pts = new
            else:
                face_w = float(np.linalg.norm(new[234] - new[454])) + 1e-3
                idx = [1, 152, 10]
                motion = float(np.linalg.norm(new[idx] - self.pts[idx], axis=1).mean()) / face_w
                a = float(np.clip(0.30 + motion * 8, 0.30, 0.95))
                self.pts = a * new + (1 - a) * self.pts
            self.last_seen = now
            return self.pts
        if self.pts is not None and now - self.last_seen < 0.3:
            return self.pts
        self.pts = None
        self.raw = None
        return None

    #TODO:Closes the face tracker and releases its resources.
    def close(self):
        self.mesh.close()

#TODO: Stores information about the face's geometry, including eye positions, yaw, and roll.
class FaceGeom:
    #TODO:Calculates face positions, size, and head rotation.
    def __init__(self, pts):
        self.pts = pts
        eye_l = (pts[33] + pts[133]) / 2
        eye_r = (pts[362] + pts[263]) / 2
        if eye_l[0] > eye_r[0]:
            eye_l, eye_r = eye_r, eye_l
        self.el, self.er = eye_l, eye_r
        axis = eye_r - eye_l
        self.a = axis / (np.linalg.norm(axis) + 1e-6)
        self.fw = float(np.linalg.norm(pts[454] - pts[234])) + 1e-6
        self.center = pts[OVAL_IDX].mean(axis=0)
        mid = (pts[234] + pts[454]) / 2
        self.yaw = float((pts[1][0] - mid[0]) / self.fw
                         )
    #TODO:Calculates the head's rotation angle in degrees.
    def roll_deg(self):
        return math.degrees(math.atan2(float(self.a[1]), float(self.a[0])))

#TODO:Checks how wide the mouth is open.
def mouth_ratio(raw):
    gap = float(np.linalg.norm(raw[13] - raw[14]))
    width = float(np.linalg.norm(raw[78] - raw[308])) + 1e-6
    return gap / width


#TODO:Manages the ground, including solid areas, holes, cracks, and regrowth.
class Ground:
    GRASS = 10
    BLADES = 8

    #TODO:Sets up the ground and initializes its properties.
    def __init__(self, w, h, u):
        self.w, self.h, self.u = w, h, u
        self.n = SEGMENTS
        self.seg_w = w / self.n
        self.thick0 = GROUND_FRAC * h
        self.build_tiles()
        self.reset()

    #TODO:Resets the ground and clears holes and regrowth data.
    def reset(self):
        self.thick = self.thick0
        self.solid = [True] * self.n
        self.queued = {}
        self.heal_at = {}
        self.regrow = {}
        self.clock = 0.0

    #TODO:Gets the top position of the ground.
    @property
    def top(self):
        return self.h - self.thick

    #TODO:Finds the left edge of the remaining ground.
    @property
    def left(self):
        for i, s in enumerate(self.solid):
            if s:
                return i * self.seg_w
        return 0.0

    #TODO:Finds the right edge of the remaining ground.
    @property
    def right(self):
        for i in range(self.n - 1, -1, -1):
            if self.solid[i]:
                return (i + 1) * self.seg_w
        return float(self.w)

    #TODO:Calculates how much of the ground remains.
    def width_frac(self):
        return sum(self.solid) / self.n

    #TODO:Checks if ground exists at a given horizontal position.
    def has_ground_at(self, x):
        i = int(x // self.seg_w)
        return 0 <= i < self.n and self.solid[i]

    #TODO:Checks if the player's feet are supported by the ground.
    def supported(self, x, foot):
        return any(self.has_ground_at(x + d) for d in (-foot, 0.0, foot))

    #TODO:Converts a ground segment index into an x-coordinate.
    def seg_x(self, i):
        return int(round(i * self.seg_w))

    #TODO:Creates a hole in the ground at the given position.
    def make_hole(self, x, radius):
        first = max(0, int((x - radius) // self.seg_w))
        last = min(self.n - 1, int((x + radius) // self.seg_w))
        area = list(range(first, last + 1))
        for i in area:
            self.solid[i] = False
            self.queued.pop(i, None)
            self.regrow.pop(i, None)
            self.heal_at[i] = self.clock + GROUND_RECOVERY_TIME
        return len(area)

    #TODO:Handles the creation of falling ground pieces.
    def spawn_chunks(self, i):
        return

    #TODO:Updates the ground, manages holes, and restores damaged sections.
    def update(self, dt):
        self.clock += dt
        broken, healed = [], []
        self.queued.clear()

        for i, t in list(self.heal_at.items()):
            if self.solid[i] and i not in self.queued:
                del self.heal_at[i]
            elif self.clock >= t and not self.solid[i] and i not in self.queued:
                del self.heal_at[i]
                self.regrow[i] = 0.0

        for i in list(self.regrow):
            self.regrow[i] += dt / GROUND_REGROW_TIME
            if self.regrow[i] >= 1.0:
                del self.regrow[i]
                self.solid[i] = True
                healed.append((i + 0.5) * self.seg_w)

        growing = [((i + 0.5) * self.seg_w, p) for i, p in self.regrow.items()]
        return broken, growing, healed

    #TODO:Calculates the growing ground's top position during regrowth.
    def grow_top(self, p):
        gy = int(self.top) - int(self.BLADES * self.u)
        return int(self.h - ease_out(p) * (self.h - gy))

    #TODO:Creates the grass and dirt images used to draw the ground.
    def build_tiles(self):
        u, w = self.u, self.w
        grass_rows = max(2, int((self.BLADES + self.GRASS) * u))
        dirt_rows = int(max(2, self.thick0 - self.GRASS * u)) + 2

        dirt = np.empty((dirt_rows, w, 3), np.uint8)
        dirt[:] = (42, 78, 132)

        grass = np.empty((grass_rows, w, 3), np.uint8)
        grass[:] = (55, 175, 65)

        mask = np.ones((grass_rows, w), dtype=bool)
        self.dirt, self.grass, self.mask = dirt, grass, mask

    #TODO:Draws the grass and dirt, leaving holes and showing regrowth.
    def draw(self, img):
        u = self.u
        top = int(self.top)
        gy = top - int(self.BLADES * u)
        a = self.grass.shape[0]
        y2 = top + int(self.GRASS * u)
        dh = min(self.h - y2, self.dirt.shape[0])

        i = 0
        while i < self.n:
            if not self.solid[i]:
                i += 1
                continue

            j = i
            while j + 1 < self.n and self.solid[j + 1]:
                j += 1

            xl, xr = self.seg_x(i), min(self.w, self.seg_x(j + 1))
            region = img[gy:gy + a, xl:xr]
            m = self.mask[:region.shape[0], xl:xr]
            region[m] = self.grass[:region.shape[0], xl:xr][m]

            if dh > 0:
                img[y2:y2 + dh, xl:xr] = self.dirt[:dh, xl:xr]

            i = j + 1

        for i, p in self.regrow.items():
            xl, xr = self.seg_x(i), min(self.w, self.seg_x(i + 1))
            vt = self.grow_top(p)
            r0 = max(gy, vt)

            if r0 < gy + a:
                region = img[r0:gy + a, xl:xr]
                m = self.mask[r0 - gy:r0 - gy + region.shape[0], xl:xr]
                region[m] = self.grass[
                    r0 - gy:r0 - gy + region.shape[0], xl:xr
                ][m]

            ys = max(y2, vt)
            if dh > 0 and ys < y2 + dh:
                img[ys:y2 + dh, xl:xr] = self.dirt[ys - y2:dh, xl:xr]


#TODO:Manages the game's state, player, ground, and objects.
class Game:
    #TODO:Initializes the game and sets its starting values.
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.u = h / 720.0
        self.top_h = int(40 * self.u)
        self.margin = 40 * self.u
        self.ground = Ground(w, h, self.u)
        self.show_hand, self.show_mesh, self.paused = True, False, False
        self.state = "READY"
        self.thumb_t0, self.thumb_block, self.thumb_frac = None, True, 0.0
        self.hs = HandState()
        self.geom = None
        self.now = 0.0
        self.last_face = -9.0
        self.face_ok = False
        self.cd_t0, self.over_t0 = 0.0, 0.0
        self.mouth_ratio, self.mouth_open, self.mouth_token = 0.0, False, False
        self.opening_used, self.mouth_amt = False, 0.0
        self.mouth_on_count = self.mouth_off_count = 0
        self.mouth_pos = np.array([w / 2, h * 0.5], np.float32)

        # player card + sound
        self.player_id = ""
        self.scan_block = False
        self.key_player = ""
        self.id_message, self.id_message_until = "", 0.0
        self.cd_last = -1
        self.sfx = SoundFX()
        self.sfx.start_music()

        self.red = np.zeros((h, w, 3), np.uint8)
        self.red[:] = (0, 0, 200)

        t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        c0, c1 = np.array([200, 150, 120], np.float32), np.array([150, 200, 120], np.float32)
        self.tint = np.broadcast_to(
            (c0 * (1 - t) + c1 * t).astype(np.uint8),
            (h, w, 3)
        ).copy()

        self.parts, self.rings, self.banners, self.floats = [], [], [], []
        self.sx, self.svx, self.face_dir = w / 2, 0.0, 1
        self.reset_run()

    #TODO:Resets the score, lives, player, ground, and game objects.
    def reset_run(self):
        self.lives = START_LIVES
        self.score = 0
        self.t = 0.0
        self.survival_t = 0.0
        self.gt = 0.0
        self.ground.reset()
        self.sx, self.svx, self.face_dir = self.w / 2, 0.0, 1
        self.obs, self.spells, self.waves = [], [], []
        self.breath = None
        self.bolt = None
        self.boost_until = 0.0
        self.last_activate = -9.0
        self.balls = []
        self.death_t0 = None
        self.last_target = None
        self.last_target_time = -9.0
        self.fx = {}
        self.boss = None
        self.boss_ever = False
        self.boss_spawn_at = None
        self.bosses_defeated = 0
        self.boss_strikes = []
        self.spawn_timer = 1.6
        self.invuln_until = self.hurt_until = self.flash_until = 0.0
        self.cast_anim = 0.0
        self.face_lock, self.crumble_note = 0.0, -9.0
        self.falling, self.fall_y, self.fall_vy = False, 0.0, 0.0
        self.hand_cooldown = {"LEFT": -9.0, "RIGHT": -9.0}
        self.pending = {}
        self.prev_pinches = {}
        self.kill_count = 0
        self.challenge = None
        self.challenge_timer = 0.0
        self.challenge_required = []
        self.challenge_index = 0
        self.challenge_kind = None
        self.challenge_message = ""
        self.challenge_message_until = 0.0
        self.last_qr_seen = ""
        self.paralyzed = False
        self.recovery_retry_at = 0.0
        self._magic_resolving = False
        self.challenge_power = None
        self.scan_tick = 0
        self.key_scan = ""
        self.key_player = ""

        for lst in (self.parts, self.rings, self.banners, self.floats):
            lst.clear()

    #TODO:Starts a new game and begins the countdown.
    def begin_countdown(self, now):
        self.reset_run()
        self.state = "COUNTDOWN"
        self.cd_t0 = now
        self.cd_last = -1
        self.thumb_block, self.thumb_t0 = True, None
        self.sfx.play("start")

    #TODO:Ends the game and clears active objects.
    def end_run(self, now):
        self.state = "GAME_OVER"
        self.over_t0 = now
        self.thumb_block, self.thumb_t0 = True, None
        self.scan_block = True          # card must leave the camera, then be scanned again
        self.sfx.play("gameover")
        self.obs.clear(), self.spells.clear(), self.waves.clear()
        self.breath = self.bolt = self.boss = None
        self.balls = []
        self.challenge = None
        self.challenge_kind = None
        self.paralyzed = False
        self.banners.clear(), self.floats.clear()

    #TODO:Updates the player's score.
    def add_points(self, n):
        old_score = self.score
        self.score = max(0, self.score + int(n))

    #TODO:Calculates the game's difficulty based on the score.
    def difficulty(self):
        return min(1.0, self.score / DIFF_SCORE)

    #TODO:Calculates the falling speed based on the game's difficulty.
    def fall_speed(self):
        return (FALL_SPEED_START + FALL_SPEED_GAIN * self.difficulty()) * self.u

    #TODO:Checks if the player is currently using a speed boost.
    def boosting(self):
        return self.state == "PLAYING" and self.gt < self.boost_until



    #TODO:Creates a particle with movement, color, size, and lifetime.
    def emit(self, x, y, vx, vy, life, color, size, gravity, kind):
        self.parts.append(Obj(x=x, y=y, vx=vx, vy=vy, life=life, max_life=life, color=color,
                              size=size, gravity=gravity, kind=kind))

    #TODO:Creates multiple particles with random directions and speeds.
    def spark(self, x, y, n, color, speed=(60, 320), life=(0.4, 1.0), size=(2, 5), grav=0.0, kind=0, arc=(0.0, 6.283)):
        u = self.u
        for _ in range(n):
            ang, sp, lf = random.uniform(*arc), random.uniform(*speed) * u, random.uniform(*life)
            self.emit(x, y, math.cos(ang) * sp, math.sin(ang) * sp, lf, color, random.uniform(*size) * u, grav * u, kind)
        if len(self.parts) > 400:
            del self.parts[:len(self.parts) - 400]

    #TODO:Creates an expanding circle effect.
    def ring(self, x, y, r0, r1, dur, color, thick):
        self.rings.append(Obj(x=x, y=y, r0=r0, r1=r1, age=0.0, dur=dur, color=color, thick=thick))

    #TODO:Displays a message banner on the screen.
    def banner(self, text, color, scale, dur, slot):
        self.banners.append(Obj(text=text, color=color, scale=scale, age=0.0, dur=dur, slot=slot))

    #TODO:Displays floating text at a given position.
    def float_text(self, text, x, y, color):
        self.floats.append(Obj(text=text, x=x, y=y, age=0.0, color=color))

    #TODO:Updates particles and visual effects over time.
    def update_effects(self, dt):
        for p in self.parts:
            p.life -= dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += p.gravity * dt
        self.parts = [p for p in self.parts if p.life > 0]
        for lst in (self.rings, self.banners):
            for e in lst:
                e.age += dt
        self.rings = [r for r in self.rings if r.age < r.dur]
        self.banners = [b for b in self.banners if b.age < b.dur]
        for f in self.floats:
            f.age += dt
            f.y -= 45 * self.u * dt
        self.floats = [f for f in self.floats if f.age < 1.1]

    #TODO:Gets the active visual effect levels.
    def fx_levels(self):
        levels = {}
        for kind, (start, end) in self.fx.items():
            if self.gt < end:
                levels[kind] = max(0.0, min(1.0, (self.gt - start) / 0.18, (end - self.gt) / 1.1))
        return levels

    #TODO:Handles keyboard controls for pausing and displaying options.
    def on_key(self, ch, key, now):
        if ch == "p" and self.state == "PLAYING":
            self.paused = not self.paused
        elif ch == "h":
            self.show_hand = not self.show_hand
        elif ch == "g":
            self.show_mesh = not self.show_mesh
        elif ch == "w":
            force_window_focus(WINDOW_NAME)
        elif ch and ch in "123456" and self.state == "PLAYING":
            self.key_scan = INGREDIENTS[int(ch) - 1]                 # test key: pretend this card was scanned
        elif ch == "m" and self.state == "PLAYING" and self.challenge is None and not self.paralyzed:
            self.start_ingredient_challenge("magic")                 # test key: start an ingredient challenge
        elif ch == "z" and self.state == "PLAYING":
            self.alien_hit()                                         # test key: get paralyzed
        elif ch == "n" and self.state in ("READY", "GAME_OVER"):
            self.key_player = "TEST-001"                             # test key: pretend a player card was scanned

    #TODO:Reads a player card QR. Returns the player ID when a valid card is scanned, else None.
    def scan_player_card(self, frame, now):
        value, keyed = self.key_player, bool(self.key_player)
        self.key_player = ""
        if not value:
            if read_qr is None:
                return None
            self.scan_tick += 1
            if self.scan_tick % SCAN_EVERY != 0:
                return None
            try:
                value = read_qr(frame) or ""
            except Exception:
                value = ""
        value = value.strip()
        if not value:
            self.scan_block = False                      # card removed, ready for the next scan
            return None
        if self.scan_block and not keyed:
            return None
        pid = value
        if "|" in value:
            prefix, rest = value.split("|", 1)
            if prefix.strip().upper() in ("PLAYER", "ID") and rest.strip():
                pid = rest.strip()
        if pid.casefold() in (n.casefold() for n in INGREDIENTS):
            self.id_message = "THAT IS AN INGREDIENT CARD - SCAN YOUR PLAYER CARD"
            self.id_message_until = now + 2.0
            self.sfx.play("scan_bad")
            return None
        self.player_id = pid[:24]
        self.id_message = f"WELCOME, PLAYER {self.player_id}!"
        self.id_message_until = now + 2.0
        self.sfx.play("scan_ok")
        return self.player_id

    #TODO:Updates the game, processes player actions, and draws the screen.
    def step(self, frame, hs, face_pts, face_raw, now, dt, fps):
        self.hs, self.now = hs, now
        geom = FaceGeom(face_pts) if face_pts is not None else None
        self.geom = geom
        if geom is not None:
            self.last_face = now
            self.mouth_pos = (geom.pts[13] + geom.pts[14]) / 2
        self.face_ok = geom is not None or (now - self.last_face < 1.0)
        # The QR challenge timer uses real time, while the world slows down.
        if self.state == "PLAYING" and self.challenge is not None and not self.paused:
            self.challenge_timer -= dt
            self.process_ingredient_scan(frame, dt)
            if self.challenge is not None and self.challenge_timer <= 0:
                self.fail_challenge()
        if (self.state == "PLAYING" and self.paralyzed and self.challenge is None
                and self.gt >= self.recovery_retry_at and not self.paused):
            self.start_ingredient_challenge("recovery")
        time_scale = CHALLENGE_SLOW if self.challenge is not None else 1.0
        if self.death_t0 is not None:
            time_scale = min(time_scale, 0.3)                       # slime death in slow motion
        elif self.boss is not None and self.boss.dying >= 0:
            time_scale = min(time_scale, 0.35)                      # boss death in slow motion
        play_dt = 0.0 if self.paused else dt * time_scale
        self.update_mouth(face_raw if geom is not None else None)
        self.move_slime(play_dt)
        self.cast_anim = max(0.0, self.cast_anim - play_dt * 4.0)

        if self.state == "READY":
            if self.scan_player_card(frame, now):
                self.begin_countdown(now)
        elif self.state == "COUNTDOWN":
            el = now - self.cd_t0
            n = int(el)
            if n != self.cd_last and n <= COUNTDOWN_SECONDS:
                self.cd_last = n
                self.sfx.play("go" if n >= COUNTDOWN_SECONDS else "beep")
            if not self.paused and el >= COUNTDOWN_SECONDS + GO_TIME:
                self.state = "PLAYING"
                self.banner("SURVIVE!", MINT, 1.1, 1.6, 0)
        elif self.state == "PLAYING":
            if not self.paused:
                self.survival_t += max(0.0, dt)
                if self.face_ok:
                    self.update_playing(play_dt, now)
        elif self.state == "GAME_OVER":
            if now - self.over_t0 > 1.2 and self.scan_player_card(frame, now):
                self.begin_countdown(now)
        self.sfx.set_music({"READY": 0.20, "COUNTDOWN": 0.25, "PLAYING": 0.32, "GAME_OVER": 0.10}[self.state]
                           * (0.4 if self.paused else 1.0))
        self.update_effects(play_dt)
        if self.state != "PLAYING" or self.paused:
            self.prev_pinches = dict(hs.pinches)
            self.pending.clear()

        glow = np.zeros_like(frame)
        self.render_world(frame, glow, now)
        frame[:] = cv2.addWeighted(frame, 1.0, glow, 0.28, 0)
        self.draw_overlays(frame, now)
        self.draw_ui(frame, now)
        if self.show_hand:
            for pts in hs.hands:
                draw_hand_skeleton(frame, pts, self.u)
        self.draw_cursors(frame, hs)
        self.draw_status_line(frame, hs, geom, fps)
        return frame

    #TODO:Measures how long the player holds a thumbs-up gesture.
    def thumb_progress(self, hs, now):
        if self.thumb_block:
            if not hs.thumbs:
                self.thumb_block = False
            return 0.0
        if hs.thumbs:
            if self.thumb_t0 is None:
                self.thumb_t0 = now
            return min(1.0, (now - self.thumb_t0) / THUMB_HOLD)
        self.thumb_t0 = None
        return 0.0

    #TODO:Updates gameplay objects, attacks, obstacles, and player survival.
    def update_playing(self, dt, now):
        if dt <= 0:
            return
        self.gt += dt
        self.t += dt
        self.recover_ground(dt)
        self.check_support()
        self.update_spawns(dt)
        self.update_boss(dt)
        self.update_obstacles(dt)
        if not self.falling and not self.paralyzed and self.challenge is None and self.death_t0 is None:
            self.handle_pinch()
        self.try_start_power()
        self.update_spells(dt)
        self.update_waves(dt)
        self.update_breath(dt)
        self.update_balls(dt)
        self.update_bolt(dt)
        self.emit_face_fx(dt)
        if self.last_target is not None and self.target_pos(self.last_target) is None:
            self.last_target = None
        if self.death_t0 is not None:
            self.update_death(dt, now)
        elif self.falling and self.fall_y > self.h - self.ground.top + 110 * self.u:
            self.end_run(now)
        elif self.lives <= 0:
            self.lives = 0
            self.begin_death(now)



    #TODO:Control the slime's movement direction using head turning or tilting.
    def head_control(self, geom):
        if geom is None:
            return 0.0
        turn = tilt = 0.0
        if abs(geom.yaw) > YAW_DEADZONE:
            turn = math.copysign(min(1.0, (abs(geom.yaw) - YAW_DEADZONE) / (YAW_FULL - YAW_DEADZONE)), geom.yaw)
        roll = geom.roll_deg()
        if abs(roll) > ROLL_DEADZONE:
            tilt = math.copysign(min(1.0, (abs(roll) - ROLL_DEADZONE) / (ROLL_FULL - ROLL_DEADZONE)), roll)
        return turn if abs(turn) >= abs(tilt) else tilt

    #TODO:Move the slime based on head movement and handle falling.
    def move_slime(self, dt):
        if dt <= 0:
            return
        u = self.u
        if self.falling:                                        # falling comes first, so a paralyzed slime can still fall
            self.svx *= max(0.0, 1 - 2.0 * dt)
            self.fall_vy += FALL_GRAVITY * u * dt
            self.fall_y += self.fall_vy * dt
            self.sx += self.svx * dt
            return
        if self.paralyzed:
            self.svx = 0.0
            return
        boost = BOOST_MULT if self.boosting() else 1.0
        target_speed = self.head_control(self.geom) * SLIME_SPEED * u * boost
        self.svx += (target_speed - self.svx) * min(1.0, SLIME_SMOOTH * dt)
        self.sx = clamp(self.sx + self.svx * dt, 28 * u, self.w - 28 * u)
        if abs(self.svx) > 30 * u and self.gt >= self.face_lock:
            self.face_dir = 1 if self.svx > 0 else -1

    #TODO:Check whether the slime has ground beneath it and start falling if not.
    def check_support(self):
        if self.falling or self.state != "PLAYING":
            return
        if self.ground.supported(self.sx, FOOT_REACH * self.u):
            return
        self.falling, self.fall_vy, self.fall_y = True, 0.0, 0.0
        self.sfx.play("fall")
        self.banner("NO GROUND - FALLING!", RED, 1.1, 1.5, 4)
        self.spark(self.sx, self.ground.top, 10, (90, 220, 90), (60, 200), (0.3, 0.7), (3, 5), grav=500, kind=3)

    #TODO:Track whether the player's mouth is open or closed.
    def update_mouth(self, raw):
        if raw is None:
            self.mouth_ratio, raw_open = 0.0, False
        else:
            self.mouth_ratio = mouth_ratio(raw)
            raw_open = self.mouth_ratio > (MOUTH_OFF if self.mouth_open else MOUTH_ON)
        want = clamp((self.mouth_ratio - 0.06) / 0.55, 0.0, 1.0)
        self.mouth_amt += (want - self.mouth_amt) * 0.6
        if raw_open:
            self.mouth_on_count, self.mouth_off_count = self.mouth_on_count + 1, 0
        else:
            self.mouth_off_count, self.mouth_on_count = self.mouth_off_count + 1, 0
        if not self.mouth_open and self.mouth_on_count >= 2:
            self.mouth_open, self.mouth_token, self.opening_used = True, True, False
        elif self.mouth_open and self.mouth_off_count >= 2:
            self.mouth_open, self.mouth_token = False, False

    #TODO:Calculate the slime's base vertical position.
    def slime_base_y(self):
        return self.ground.top + 4 * self.u + self.fall_y

    #TODO:Get the slime's mouth position.
    def mouth_xy(self):
        return self.sx, self.slime_base_y() - 46 * self.u * 0.26

    #TODO:Calculate the starting position of the slime's wand.
    def wand_base(self):
        return self.sx + self.face_dir * 46 * self.u, self.slime_base_y() - 26 * self.u

    #TODO:Calculate the wand's angle toward the current target.
    def wand_angle(self):
        pos = self.target_pos(self.last_target) if self.last_target is not None else None
        bx, by = self.wand_base()
        if pos is not None:
            return math.atan2(pos[1] - by, pos[0] - bx)
        return -math.pi / 2 + self.face_dir * 0.25

    #TODO:Calculate the tip position of the wand.
    def wand_tip(self):
        bx, by = self.wand_base()
        angle, length = self.wand_angle(), 40 * self.u
        return bx + math.cos(angle) * length, by + math.sin(angle) * length

    #TODO:Create a hole in the ground when a rock or bomb damages it.
    def create_ground_hole(self, o):
        if o.damaged:
            return
        o.damaged = True
        self.sfx.play("crack")
        u, gr = self.u, self.ground
        radius = o.r * HOLE_ROCK_GROW if o.kind == "rock" else HOLE_BOMB_RADIUS * u
        gr.make_hole(o.x, radius)

    #TODO:Update the ground to recover damaged areas.
    def recover_ground(self, dt):
        self.ground.update(dt)

    #TODO:Check whether the boss is still alive.
    def boss_alive(self):
        return self.boss is not None and self.boss.dying < 0

    #TODO:Get the level number of the next boss.
    def boss_level(self):
        return self.bosses_defeated + 1

    #TODO:Get the score cost required to attack the boss.
    def boss_attack_cost(self):
        return BOSS_ATTACK_COST

    #TODO:Get the position of a target object or the boss.
    def target_pos(self, target):
        if isinstance(target, str):
            return (self.boss.cx, self.boss.cy) if self.boss_alive() else None
        return (target.x, target.y) if target in self.obs else None

    #TODO:Calculate the distance between a point and the boss.
    def boss_dist(self, px, py):
        b = self.boss
        rx, ry = 130 * self.u, 50 * self.u
        n = math.hypot((px - b.cx) / rx, (py - b.cy) / ry)
        return max(0.0, (n - 1.0) * ry)

    #TODO:Find the nearest object to a given position.
    def nearest_target(self, ox, oy):
        best, best_d = None, 1e18
        for o in self.obs:
            if o.y > 0:
                d = math.hypot(o.x - ox, o.y - oy)
                if d < best_d:
                    best, best_d = o, d
        return best

    #TODO:Find the closest falling object of a specific type.
    def find_object(self, kind):
        best = None
        for o in self.obs:
            if o.kind == kind and o.y > 0 and not o.locked:
                if best is None or o.y > best.y:
                    best = o
        return best

    #TODO:Attack a bomb using the selected hand.
    def attack_bomb(self, hand):
        bomb = self.find_object("bomb")
        if bomb is None:
            return False
        self.cast_spell(bomb, hand)
        return True

    #TODO:Attack a rock using the selected hand.
    def attack_stone(self, hand):

        stone = self.find_object("rock")
        if stone is None:
            return False
        self.cast_spell(stone, hand)
        return True

    #TODO: LEFT pinch shoots a stone, RIGHT pinch shoots a bomb. Pinches can NEVER hurt the boss.
    def handle_pinch(self):
        gt = self.gt
        pinching = {n: bool(self.hs.pinches.get(n)) for n in HandTracker.NAMES}
        for hand in ("LEFT", "RIGHT"):
            if not pinching[hand] or self.prev_pinches.get(hand, False):
                continue                                          # only react when the pinch starts
            if gt - self.hand_cooldown[hand] < ATTACK_COOLDOWN:
                continue
            attacked = self.attack_stone("LEFT") if hand == "LEFT" else self.attack_bomb("RIGHT")
            if attacked:
                self.hand_cooldown[hand] = gt
            elif self.boss_alive():
                self.hand_cooldown[hand] = gt
                b = self.boss
                self.float_text("ONLY MAGIC HURTS THE BOSS!", b.cx, b.cy + 100 * self.u, (255, 120, 210))
        self.prev_pinches = pinching

    #TODO:Expand shockwaves and destroy objects that they reach.
    def update_waves(self, dt):
        u = self.u
        reach, height = SHOCKWAVE_RANGE * u, SHOCKWAVE_HEIGHT * u
        for wave in list(self.waves):
            k = (self.gt - wave.t0) / SHOCKWAVE_TIME
            front = reach * ease_out(k)
            top = wave.y - height
            for o in list(self.obs):
                if o.y > 0 and o.y >= top - o.r and abs(o.x - wave.x) <= front + o.r:
                    self.destroy_obs(o, "wave")              # a power kill: does not count toward the next power
            if k >= 1.0:
                self.waves.remove(wave)

    #TODO:Create and launch a spell toward the selected target.
    def cast_spell(self, target, hand, cost=0):
        u = self.u
        self.last_target, self.last_target_time = target, self.gt
        if not isinstance(target, str):
            target.locked = True
        tx, ty = self.wand_tip()
        pos = self.target_pos(target)
        dx, dy = pos[0] - tx, pos[1] - ty
        d = math.hypot(dx, dy) + 1e-6
        speed = SPELL_SPEED * u
        self.spells.append(Obj(x=tx, y=ty, vx=dx / d * speed, vy=dy / d * speed, speed=speed, r=SPELL_SIZE * u,
                               hit=SPELL_HIT_RADIUS * u, dist=0.0, trail=[(tx, ty)], target=target, hand=hand,
                               cost=cost))
        self.cast_anim = 1.0
        self.sfx.play("cast")
        self.face_dir = 1 if pos[0] >= self.sx else -1
        self.face_lock = self.gt + 0.7
        self.spark(tx, ty, 4, PINK, (80, 220), (0.12, 0.25), (2, 3))
        self.ring(tx, ty, 4 * u, 34 * u, 0.25, PINK, 4)

    #TODO:Move spells toward their targets and detect hits or when they go out of range.
    def update_spells(self, dt):
        u = self.u
        max_range = SPELL_RANGE * u
        for s in list(self.spells):
            x0, y0 = s.x, s.y
            pos = self.target_pos(s.target)
            if pos is not None:
                dx, dy = pos[0] - s.x, pos[1] - s.y
                d = math.hypot(dx, dy) + 1e-6
                s.vx, s.vy = dx / d * s.speed, dy / d * s.speed
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.dist += s.speed * dt
            s.trail.append((s.x, s.y))
            del s.trail[:-SPELL_TRAIL]
            if len(s.trail) % 3 == 0:
                self.emit(s.x, s.y, 0, 0, 0.12, PINK, 3 * u, 0.0, 0)
            gone = False
            if isinstance(s.target, str) and s.cost > 0 and self.boss_hit_path(x0, y0, s.x, s.y, s.hit):
                self.boss_hit(s.cost)
                gone = True
            if not gone:
                if pos is not None and not isinstance(s.target, str):
                    victims = [s.target]
                elif pos is None:
                    victims = list(self.obs)
                else:
                    victims = []
                for o in victims:
                    if o in self.obs and seg_dist(x0, y0, s.x, s.y, o.x, o.y) <= o.r + s.hit:
                        self.destroy_obs(o, "spell")
                        gone = True
                        break
            if not gone and (s.dist > max_range or s.x < 0 or s.x > self.w or s.y < 0 or s.y > self.h):
                gone = True
            if gone:
                self.spells.remove(s)
                if not isinstance(s.target, str):
                    s.target.locked = False

    #TODO:Check whether a spell's path hits the boss.
    def boss_hit_path(self, x0, y0, x1, y1, pad=0.0):
        b = self.boss
        if b is None or b.dying >= 0:
            return False
        rx, ry = 130 * self.u + pad, 50 * self.u + pad
        return seg_dist((x0 - b.cx) / rx, (y0 - b.cy) / ry, (x1 - b.cx) / rx, (y1 - b.cy) / ry, 0.0, 0.0) <= 1.0

    # Ingredient QR challenge helpers. QR payloads must match the printed ingredient name.
    def start_ingredient_challenge(self, kind="magic"):
        if self.challenge is not None:
            return
        count = 1 if kind == "recovery" else random.choice((2, 3))
        self.challenge_required = random.sample(INGREDIENTS, count)
        powers = [INGREDIENT_POWER[n] for n in self.challenge_required]
        self.challenge_power = max(powers, key=lambda p: (powers.count(p), -powers.index(p)))   # most common element
        self.challenge_index = 0
        self.challenge_got = []
        self.challenge_kind = kind
        self.challenge_timer = RECOVERY_TIME if kind == "recovery" else COMBO_TIME
        self.challenge = True
        self.last_qr_seen = ""
        self.challenge_message = "SCAN THE SHOWN INGREDIENT CARDS"
        self.challenge_message_until = self.gt + 2.0
        title = "ALIEN PARALYSIS: SCAN TO RECOVER" if kind == "recovery" else f"{KILLS_FOR_POWER} DESTROYED! SCAN TO CAST " + ELEMS[self.challenge_power][0]
        self.banner(title, (170, 255, 100) if kind == "recovery" else GOLD, 0.95, 2.0, 0)
        if kind == "magic":
            self.sfx.play("power_ready")

    #TODO:After 6 destroyed obstacles, start the ingredient scan (waits if a power / paralysis is running).
    def try_start_power(self):
        if (self.kill_count >= KILLS_FOR_POWER and self.challenge is None and not self.paralyzed and self.death_t0 is None
                and self.breath is None and self.bolt is None and not self.falling):
            self.kill_count = 0
            self.start_ingredient_challenge("magic")

    def process_ingredient_scan(self, frame, real_dt):
        if self.challenge is None:
            return
        value = self.key_scan                                    # keys 1-6 work like a scanned card
        self.key_scan = ""
        if not value and read_qr is not None:
            self.scan_tick += 1
            if self.scan_tick % SCAN_EVERY != 0:                 # QR detection is slow, so not every frame
                return
            try:
                value = read_qr(frame) or ""
            except Exception:
                value = ""
        value = value.strip()
        if not value:
            self.last_qr_seen = ""
            return
        if value == self.last_qr_seen:
            return
        self.last_qr_seen = value
        # Accept a plain ingredient name, or an INGREDIENT|name payload.
        normalized = value.split("|", 1)[-1].strip().casefold()
        match = next((n for n in INGREDIENTS if n.casefold() == normalized), None)
        if match is None:
            self.challenge_message = "THAT CARD IS NOT AN INGREDIENT"
            self.challenge_message_until = self.gt + 1.8
            self.sfx.play("scan_bad")
            return
        if match in self.challenge_got:
            self.challenge_message = f"{match.upper()} ALREADY SCANNED"
            self.challenge_message_until = self.gt + 1.5
            return
        if match in self.challenge_required:                     # any order is fine
            self.challenge_got.append(match)
            self.challenge_index = len(self.challenge_got)
            self.challenge_message = f"CORRECT: {match.upper()}"
            self.challenge_message_until = self.gt + 2.0
            self.sfx.play("scan_ok")
            self.spark(self.w * 0.5, self.top_h + 70 * self.u, 16, MINT, (80, 260), (0.2, 0.6), (2, 5))
            self.ring(self.w * 0.5, self.top_h + 70 * self.u, 8 * self.u, 60 * self.u, 0.35, MINT, 4)
            if self.challenge_index >= len(self.challenge_required):
                kind, power = self.challenge_kind, self.challenge_power
                self.challenge = None
                self.challenge_kind = None
                self.challenge_message = "COMBINATION COMPLETE!"
                self.challenge_message_until = self.gt + 3.0
                if kind == "recovery":
                    self.paralyzed = False
                    self.svx = 0.0
                    self.invuln_until = max(self.invuln_until, self.gt + 1.2)
                    self.sfx.play("cured")
                    self.banner("ALIEN PARALYSIS CURED!", MINT, 1.15, 2.0, 0)
                    self.ring(self.sx, self.ground.top - 35 * self.u, 15 * self.u, 130 * self.u, 0.55, MINT, 5)
                    self.spark(self.sx, self.ground.top - 35 * self.u, 32, MINT, (100, 400), (0.3, 0.8), (3, 6))
                else:
                    self.cast_ingredient_power(power)
            else:
                nxt = [n for n in self.challenge_required if n not in self.challenge_got][0]
                self.challenge_message = f"GOOD! NOW SCAN {nxt.upper()}"
                self.challenge_message_until = self.gt + 2.0
        else:
            self.challenge_message = f"WRONG INGREDIENT: {match.upper()} - SCAN THE SHOWN CARDS"
            self.challenge_message_until = self.gt + 1.8
            self.sfx.play("scan_bad")
            self.banner("WRONG INGREDIENT!", RED, 0.85, 1.1, 1)
            self.flash_until = self.now + 0.05

    def fail_challenge(self):
        kind = self.challenge_kind
        self.challenge = None
        self.challenge_kind = None
        self.challenge_message = "TIME UP - COMBO FAILED"
        self.challenge_message_until = self.gt + 2.5
        self.sfx.play("scan_bad")
        if kind == "recovery":
            self.paralyzed = True
            self.recovery_retry_at = self.gt + 1.5
            self.banner("STILL PARALYZED - TRY AGAIN", RED, 0.9, 1.7, 0)
        else:
            self.banner("MAGIC COMBO FAILED", RED, 0.95, 1.5, 0)

    def cast_ingredient_power(self, power):
        x, y = self.sx, self.ground.top - 35 * self.u
        col = ELEMS[power][1]
        self.banner("INGREDIENT MAGIC!", GOLD, 1.2, 2.0, 0)
        self.ring(x, y, 12 * self.u, 200 * self.u, 0.55, col, 7)
        self.spark(x, y, 40, col, (100, 480), (0.3, 1.0), (3, 7), grav=120)
        self.activate_power(power)                                   # fire / ice breath or lightning
        if self.boss_alive() and power not in ("fire", "ice"):      # fire / ice hurt the boss only when the ball lands
            self.boss_hit(cost=0, power=power)

    #TODO:Use the slime's elemental power (this replaces eating a ball): fire breath, ice breath or lightning.
    def activate_power(self, kind):
        self.sfx.play(kind)
        self.cast_anim = 1.0
        if kind == "lightning":
            self.start_lightning(self.nearest_target(self.sx, self.ground.top))
        elif kind == "shockwave":
            u, col = self.u, ELEMS["shockwave"][1]
            cx, cy = self.sx, self.ground.top - 30 * u
            self.waves.append(Obj(x=cx, y=self.ground.top, t0=self.gt, boss_done=False))
            self.banner("SHOCKWAVE!", col, 0.9, 1.3, 1)
            self.ring(cx, cy, 20 * u, 260 * u, 0.45, col, 6)
            self.ring(cx, cy, 10 * u, 180 * u, 0.35, WHITE, 3)
            self.spark(cx, cy, 20, col, (100, 380), (0.2, 0.5), (2, 4))
            self.flash_until = self.now + 0.06
        else:
            self.launch_ball(kind)
            self.fx[kind] = (self.gt, self.gt + FX_TIME)

    def alien_hit(self):
        if self.paralyzed or self.falling or self.gt < self.invuln_until:
            return
        self.paralyzed = True
        self.sfx.play("paralyzed")
        self.svx = 0.0
        self.challenge = None
        self.challenge_kind = None
        self.recovery_retry_at = self.gt + 0.6
        self.banner("ALIEN PARALYSIS! SCAN TO BREAK FREE", RED, 0.95, 2.0, 0)
        self.ring(self.sx, self.ground.top - 30 * self.u, 20 * self.u, 100 * self.u, 0.4, (255, 80, 180), 6)

    #TODO:Start a fire or ice breath attack from the slime's mouth.
    def start_breath(self, kind):
        ox, oy = self.mouth_xy()
        aim = self.breath_aim(ox, oy)
        self.breath = Obj(kind=kind, t0=self.gt, ang=math.atan2(aim[1] - oy, aim[0] - ox))
        self.banner(f"{ELEMS[kind][0]} BREATH!", ELEMS[kind][1], 0.9, 1.0, 1)

    #TODO:Choose where the slime's breath attack should aim.
    def breath_aim(self, ox, oy):

        lt = self.last_target
        pos = self.target_pos(lt) if (lt is not None and not isinstance(lt, str)) else None
        if pos is None:
            near = self.nearest_target(ox, oy)                       # aim at the closest stone / bomb
            pos = self.target_pos(near) if near is not None else None
        return pos if pos is not None else (ox + self.face_dir * 260 * self.u, oy - 200 * self.u)

    #TODO:Update the breath attack, create particles, and damage or freeze obstacles.
    def update_breath(self, dt):
        b = self.breath
        if b is None:
            return
        if self.gt - b.t0 > BREATH_MAX:
            self.breath = None
            return
        u = self.u
        ox, oy = self.mouth_xy()
        ax, ay = self.breath_aim(ox, oy)
        turn = (math.atan2(ay - oy, ax - ox) - b.ang + math.pi) % (2 * math.pi) - math.pi
        b.ang += turn * min(1.0, 10.0 * dt)
        length = clamp(math.hypot(ax - ox, ay - oy) + 30 * u, 220 * u, BREATH_RANGE * u)
        dx, dy = math.cos(b.ang), math.sin(b.ang)
        fire = b.kind == "fire"
        n = 25 * dt
        for _ in range(int(n) + (1 if random.random() < n - int(n) else 0)):
            speed = random.uniform(650, 900) * u
            side_x, side_y = -dy * random.uniform(-70, 70) * u, dx * random.uniform(-70, 70) * u
            life = min(0.9, length / speed) * random.uniform(0.7, 1.0)
            if fire:
                self.emit(ox, oy, dx * speed + side_x, dy * speed + side_y, life, ELEMS["fire"][1],
                          random.uniform(5, 10) * u, -60 * u, 6)
            else:
                shard = random.random() < 0.4
                col = (255, 235, 205) if shard else (255, 200, 90)
                self.emit(ox, oy, dx * speed + side_x, dy * speed + side_y, life, col,
                          random.uniform(2.5, 4.5) * u, 0.0, 4 if shard else 0)

        hx = ox + dx * (length + BREATH_HIT_EXTRA_LENGTH * u)
        hy = oy + dy * (length + BREATH_HIT_EXTRA_LENGTH * u)
        for o in list(self.obs):
            if seg_dist(ox, oy, hx, hy, o.x, o.y) <= o.r + (18 + BREATH_HIT_EXTRA_RADIUS) * u:
                if fire:
                    self.destroy_obs(o, "fire")
                else:
                    if self.gt >= o.freeze_until:
                        self.spark(o.x, o.y, 6, (255, 215, 140), (30, 120), (0.3, 0.6), (2, 4), kind=4)
                    o.freeze_until = self.gt + FREEZE_TIME

    #TODO: Throw a fireball or an ice ball from the wand. It flies at the boss (or the nearest rock / bomb).
    def launch_ball(self, kind):
        u = self.u
        tx, ty = self.wand_tip()
        target = "boss" if self.boss_alive() else self.nearest_target(self.sx, self.ground.top)
        pos = self.target_pos(target) if target is not None else None
        if pos is not None:
            ang = math.atan2(pos[1] - ty, pos[0] - tx)
            self.last_target, self.last_target_time = target, self.gt
            self.face_dir = 1 if pos[0] >= self.sx else -1
            self.face_lock = self.gt + 0.7
        else:
            ang = -math.pi / 2 + self.face_dir * 0.25
        speed = BALL_SPEED * u
        self.balls.append(Obj(kind=kind, x=tx, y=ty, vx=math.cos(ang) * speed, vy=math.sin(ang) * speed,
                              speed=speed, r=BALL_SIZE * u, target=target, trail=[(tx, ty)], age=0.0))
        name = "FIREBALL!" if kind == "fire" else "ICE BALL!"
        self.banner(name, ELEMS[kind][1], 0.9, 1.0, 1)
        self.ring(tx, ty, 6 * u, 60 * u, 0.3, ELEMS[kind][1], 5)
        self.spark(tx, ty, 14, ELEMS[kind][1], (80, 300), (0.2, 0.5), (2, 5))
        self.cast_anim = 1.0

    #TODO: Move the fireballs / ice balls toward their target and explode them on impact.
    def update_balls(self, dt):
        u = self.u
        for ball in list(self.balls):
            x0, y0 = ball.x, ball.y
            ball.age += dt
            if ball.target is None or self.target_pos(ball.target) is None:
                ball.target = "boss" if self.boss_alive() else self.nearest_target(ball.x, ball.y)
            pos = self.target_pos(ball.target) if ball.target is not None else None
            if pos is not None:
                dx, dy = pos[0] - ball.x, pos[1] - ball.y
                d = math.hypot(dx, dy) + 1e-6
                ball.vx, ball.vy = dx / d * ball.speed, dy / d * ball.speed
            ball.x += ball.vx * dt
            ball.y += ball.vy * dt
            ball.trail.append((ball.x, ball.y))
            del ball.trail[:-14]
            if ball.kind == "fire":
                self.emit(ball.x, ball.y, random.uniform(-40, 40) * u, random.uniform(-40, 40) * u, 0.35,
                          ELEMS["fire"][1], ball.r * 0.6, -60 * u, 6)
            else:
                self.emit(ball.x, ball.y, random.uniform(-40, 40) * u, random.uniform(-20, 60) * u, 0.5,
                          (255, 235, 205), ball.r * 0.2, 20 * u, 4)
            hit = False
            if isinstance(ball.target, str):
                hit = self.boss_hit_path(x0, y0, ball.x, ball.y, ball.r)
            elif ball.target is not None and ball.target in self.obs:
                o = ball.target
                hit = seg_dist(x0, y0, ball.x, ball.y, o.x, o.y) <= o.r + ball.r
            if hit:
                self.balls.remove(ball)
                self.ball_impact(ball)
            elif ball.age > 4.0 or ball.x < -60 or ball.x > self.w + 60 or ball.y < -60 or ball.y > self.h + 60:
                self.balls.remove(ball)

    #TODO: A fireball / ice ball lands: damage the boss, burn or freeze rocks and bombs nearby.
    def ball_impact(self, ball):
        u, x, y = self.u, ball.x, ball.y
        col = ELEMS[ball.kind][1]
        fire = ball.kind == "fire"
        if isinstance(ball.target, str) and self.boss_alive():
            self.boss_hit(cost=0, power=ball.kind)
        radius = (85 if fire else 120) * u
        for o in list(self.obs):
            if math.hypot(o.x - x, o.y - y) <= radius + o.r:
                if fire:
                    self.destroy_obs(o, "fire")
                else:
                    self.spark(o.x, o.y, 6, (255, 215, 140), (30, 120), (0.3, 0.6), (2, 4), kind=4)
                    o.freeze_until = self.gt + FREEZE_TIME
        self.ring(x, y, 8 * u, radius, 0.45, col, 7)
        self.ring(x, y, 4 * u, radius * 0.6, 0.3, WHITE, 3)
        if fire:
            self.spark(x, y, 30, col, (100, 420), (0.3, 0.8), (3, 7), grav=150)
            self.spark(x, y, 14, (60, 235, 255), (60, 260), (0.2, 0.5), (2, 5))
            self.spark(x, y, 6, (70, 70, 80), (30, 120), (0.6, 1.1), (5, 8), grav=-100, kind=3)
        else:
            self.spark(x, y, 24, (255, 238, 205), (100, 380), (0.4, 0.9), (3, 6), kind=4)
            self.spark(x, y, 16, col, (60, 260), (0.3, 0.7), (2, 5))
        self.flash_until = self.now + 0.06

    #TODO: Draw the fireballs / ice balls with a glowing trail.
    def draw_balls(self, img, glow):
        u = self.u
        for ball in self.balls:
            col = ELEMS[ball.kind][1]
            n = len(ball.trail)
            for i in range(n - 1):
                f = (i + 1) / n
                a, b = ip(*ball.trail[i]), ip(*ball.trail[i + 1])
                cv2.line(glow, a, b, scale_col(col, f), max(2, int(ball.r * 2 * f)), cv2.LINE_AA)
                cv2.line(img, a, b, scale_col(col, 0.8 * f), max(1, int(ball.r * 1.1 * f)), cv2.LINE_AA)
            c = ip(ball.x, ball.y)
            R = max(4, int(ball.r))
            flick = 1.0 + 0.15 * math.sin(ball.age * 40)
            if ball.kind == "fire":
                cv2.circle(glow, c, int(R * 2.6 * flick), scale_col(col, 0.8), -1, cv2.LINE_AA)
                for _ in range(3):
                    q = ip(ball.x + random.uniform(-R, R) * 0.7, ball.y + random.uniform(-R, R) * 0.7)
                    cv2.circle(glow, q, max(2, int(R * 0.6)), (40, 200, 255), -1, cv2.LINE_AA)
                cv2.circle(img, c, int(R * flick), (30, 110, 250), -1, cv2.LINE_AA)
                cv2.circle(img, c, int(R * 0.7), (60, 200, 255), -1, cv2.LINE_AA)
                cv2.circle(img, c, max(2, int(R * 0.35)), (215, 250, 255), -1, cv2.LINE_AA)
            else:
                cv2.circle(glow, c, int(R * 2.4 * flick), scale_col(col, 0.7), -1, cv2.LINE_AA)
                cv2.circle(img, c, R, (255, 200, 90), -1, cv2.LINE_AA)
                cv2.circle(img, c, R, WHITE, max(1, int(2 * u)), cv2.LINE_AA)
                for k in range(4):
                    a = ball.age * 6 + k * math.pi / 2
                    tip = (ball.x + math.cos(a) * R * 1.5, ball.y + math.sin(a) * R * 1.5)
                    side = (ball.x + math.cos(a + 0.4) * R * 0.7, ball.y + math.sin(a + 0.4) * R * 0.7)
                    side2 = (ball.x + math.cos(a - 0.4) * R * 0.7, ball.y + math.sin(a - 0.4) * R * 0.7)
                    cv2.fillPoly(img, [np.array([tip, side, side2], np.int32)], (255, 238, 205), cv2.LINE_AA)
                cv2.circle(img, c, max(2, int(R * 0.4)), WHITE, -1, cv2.LINE_AA)

    #TODO: The slime melts into a puddle in slow motion before the GAME OVER screen.
    def begin_death(self, now):
        u = self.u
        self.death_t0 = self.gt
        self.invuln_until = 1e9
        self.challenge = None
        self.challenge_kind = None
        self.paralyzed = False
        self.sfx.play("death")
        self.banner("YOU DIED...", RED, 1.5, 1.4, 0)
        self.ring(self.sx, self.ground.top - 30 * u, 10 * u, 200 * u, 0.8, (90, 220, 90), 8)
        self.spark(self.sx, self.ground.top - 30 * u, 40, (90, 220, 90), (60, 380), (0.5, 1.2), (3, 7), grav=500, kind=3)
        self.flash_until = now + 0.08

    def update_death(self, dt, now):
        u = self.u
        n = 30 * dt
        for _ in range(int(n) + (1 if random.random() < n - int(n) else 0)):
            self.emit(self.sx + random.uniform(-40, 40) * u, self.ground.top - random.uniform(0, 30) * u,
                      random.uniform(-60, 60) * u, -random.uniform(40, 180) * u, random.uniform(0.4, 0.9),
                      (90, 220, 90), random.uniform(3, 6) * u, 500 * u, 3)
        if self.gt - self.death_t0 > SLIME_DEATH_TIME:
            self.end_run(now)

    #TODO:Start a lightning attack and activate the speed boost.
    def start_lightning(self, first):
        tx, ty = self.wand_tip()
        self.bolt = Obj(x=tx, y=ty, target=first, hits=0, trail=[(tx, ty)], end_t=None)
        self.boost_until = self.gt + BOOST_TIME
        self.fx["lightning"] = (self.gt, self.boost_until)
        self.banner("LIGHTNING! SPEED BOOST", ELEMS["lightning"][1], 0.9, 1.3, 1)
        self.cast_anim = 1.0

    #TODO:Find the next obstacle for the lightning attack to hit.
    def bolt_next(self, b):
        best, best_d = None, 1e18
        for o in self.obs:
            if o.y > 0 and o is not b.target:
                d = math.hypot(o.x - b.x, o.y - b.y)
                if d < best_d:
                    best, best_d = o, d
        return best

    #TODO:Move the lightning bolt between targets and destroy obstacles it hits.
    def update_bolt(self, dt):
        b = self.bolt
        if b is None:
            return
        if b.end_t is not None:
            if self.gt - b.end_t > 0.35:
                self.bolt = None
            return
        u = self.u
        pos = self.target_pos(b.target)
        if pos is None:
            b.target = self.bolt_next(b)
            pos = self.target_pos(b.target) if b.target is not None else None
            if pos is None:
                b.end_t = self.gt
                return
        dx, dy = pos[0] - b.x, pos[1] - b.y
        d = math.hypot(dx, dy)
        step = LIGHTNING_SPEED * u * dt
        self.emit(b.x, b.y, random.uniform(-80, 80) * u, random.uniform(-80, 80) * u, 0.2, ELEMS["lightning"][1], 2.5 * u, 0.0, 0)
        if d > step:
            b.x += dx / d * step
            b.y += dy / d * step
            return
        b.x, b.y = pos
        b.trail.append((b.x, b.y))
        b.trail = b.trail[-7:]
        self.destroy_obs(b.target, "lightning")
        b.hits += 1
        nxt = self.bolt_next(b) if b.hits < LIGHTNING_BOUNCES else None
        if nxt is None:
            b.end_t = self.gt
        else:
            b.target = nxt

    #TODO:Spawn rocks and bombs at random positions and control their falling speed.
    def update_spawns(self, dt):
        u, w = self.u, self.w
        d = self.difficulty()
        rnd = min(self.bosses_defeated, ROUND_SPAWN_MAX)
        self.spawn_timer -= dt
        if self.spawn_timer > 0 or len(self.obs) >= 12 + rnd:
            return
        self.spawn_timer = max(SPAWN_INTERVAL_MIN, (1.9 - 1.1 * d) * random.uniform(0.8, 1.2)
                               / (1.0 + ROUND_SPAWN_GAIN * rnd))
        g = self.ground
        if random.random() < 0.6:
            x = self.sx + random.uniform(-220, 220) * u
        else:
            x = random.uniform(g.left, g.right)
        x = clamp(x, self.margin, w - self.margin)
        if random.random() < min(0.45, 0.10 + 0.20 * d + 0.02 * rnd):
            o = Obj(kind="bomb", r=15 * u)
        else:
            o = Obj(kind="rock", r=random.uniform(15, 22) * u)
        o.x, o.y = x, -40 * u
        o.vy = self.fall_speed() * random.uniform(0.9, 1.15)
        o.vx = clamp((self.sx - x) * 0.15, -100 * u, 100 * u) * random.uniform(0.4, 1.0)
        o.rot, o.spin = random.uniform(0, 6.28), random.uniform(-2.0, 2.0)
        o.freeze_until = 0.0
        o.locked = False
        o.damaged = False
        o.shape = [random.uniform(0.8, 1.1) for _ in range(9)]
        self.obs.append(o)

    #TODO:Move falling obstacles, check collisions, and remove objects that leave the screen.
    def update_obstacles(self, dt):
        u, gt, gr = self.u, self.gt, self.ground
        hit_y, hit_rx, hit_ry = self.slime_base_y() - 24 * u, 38 * u, 26 * u
        for o in list(self.obs):
            slow = FREEZE_SLOW if gt < o.freeze_until else 1.0
            o.x += o.vx * dt * slow
            o.y += o.vy * dt * slow
            o.rot += o.spin * dt * slow
            nx, ny = (o.x - self.sx) / (hit_rx + o.r * 0.8), (o.y - hit_y) / (hit_ry + o.r * 0.8)
            if nx * nx + ny * ny < 1.0:
                if o.kind == "bomb":
                    self.explode_bomb(o)
                else:
                    self.shatter(o)
                    self.lose_life("ROCK!")
                continue
            if o.y + o.r >= gr.top and gr.has_ground_at(o.x):
                self.create_ground_hole(o)
                if o.kind == "rock":
                    self.shatter(o)
                else:
                    self.explode_bomb(o)
            elif o.y > self.h + 60 * u or o.x < -80 * u or o.x > self.w + 80 * u:
                self.obs.remove(o)

    #TODO:Remove a rock and create its breaking particle effect.
    def shatter(self, o):
        self.sfx.play("stone")
        if o in self.obs:
            self.obs.remove(o)
        self.spark(o.x, o.y, 10, (130, 125, 140), (80, 260), (0.3, 0.7), (3, 5), grav=500, kind=3)

    #TODO:Remove an obstacle, award points, and show the correct destruction effect.
    def destroy_obs(self, o, how):
        if o not in self.obs:
            return
        self.obs.remove(o)
        self.sfx.play("stone" if o.kind == "rock" else "pop")
        self.add_points(POINTS_PER_KILL)
        if how == "spell":                                        # only YOUR attacks count (stones and bombs), never the powers
            self.kill_count = min(KILLS_FOR_POWER, self.kill_count + 1)
            if self.kill_count < KILLS_FOR_POWER:
                self.float_text(f"POWER {self.kill_count}/{KILLS_FOR_POWER}", o.x, o.y - 44 * self.u, (170, 255, 200))
        u = self.u
        self.float_text(f"+{POINTS_PER_KILL}", o.x, o.y - 20 * u, GOLD)
        if how == "fire":
            self.spark(o.x, o.y, 12, ELEMS["fire"][1], (80, 280), (0.2, 0.5), (3, 6))
            self.spark(o.x, o.y, 6, (60, 235, 255), (40, 180), (0.2, 0.4), (2, 4))
        elif how == "lightning":
            self.spark(o.x, o.y, 14, ELEMS["lightning"][1], (100, 360), (0.15, 0.35), (2, 4))
            self.ring(o.x, o.y, 6 * u, 36 * u, 0.25, ELEMS["lightning"][1], 3)
        else:
            self.spark(o.x, o.y, 10, (140, 135, 150), (80, 240), (0.3, 0.6), (3, 5), grav=500, kind=3)
            self.spark(o.x, o.y, 6, PINK, (60, 200), (0.15, 0.3), (2, 3))

    #TODO:Remove a bomb, create its explosion effects, and damage the slime if nearby.
    def explode_bomb(self, o):
        u = self.u
        self.sfx.play("explosion")
        if o in self.obs:
            self.obs.remove(o)
        bx, by = o.x, o.y
        self.spark(bx, by, 24, (0, 140, 255), (120, 400), (0.3, 0.7), (3, 6))
        self.spark(bx, by, 12, (0, 230, 255), (60, 260), (0.3, 0.6), (2, 5))
        self.spark(bx, by, 8, (60, 60, 70), (80, 220), (0.5, 0.9), (4, 6), grav=300, kind=3)
        self.ring(bx, by, 10 * u, BOMB_RADIUS * u, 0.4, (0, 170, 255), 5)
        self.flash_until = self.now + 0.06
        if math.hypot(self.sx - bx, (self.slime_base_y() - 24 * u) - by) < BOMB_RADIUS * u + 20 * u:
            self.lose_life("BOMB!")

    #TODO:Remove one life and show damage effects if the slime is not protected.
    def lose_life(self, text):
        u = self.u
        if self.falling or self.gt < self.invuln_until:
            return False
        self.lives -= 1
        self.invuln_until = self.gt + INVULN_TIME
        self.hurt_until = self.gt + 0.4
        self.banner(text + "  -1 LIFE", RED, 1.0, 1.3, 4)
        self.spark(self.sx, self.ground.top - 30 * u, 14, (90, 220, 90), (100, 300), (0.4, 0.8), (3, 5), grav=400, kind=3)
        self.sfx.play("hurt")
        return True

    #TODO:Create the boss and reset the score when it appears.
    def spawn_boss(self):
        if self.boss is not None:
            return
        u = self.u
        boss_hp = min(BOSS_HP_MAX, BOSS_HP + BOSS_HP_GAIN * self.bosses_defeated)
        self.boss = Obj(cx=self.w / 2, cy=self.top_h + 100 * u, hp=boss_hp, max_hp=boss_hp, dying=-1.0, strike_t=2.0, warns=[], bolts=[], alien_shots=[], alien_shot_t=1.8,
                        ph=random.uniform(0, 6.28), hit_flash=0.0, hit_color=WHITE, birth=self.gt)
        self.boss_ever = True
        self.score = 0
        self.banner("POINTS RESET TO 0", GOLD, 0.8, 2.8, 2)
        self.banner(f"ALIEN BOSS!  LEVEL {self.boss_level()}", RED, 1.2, 2.8, 0)
        self.banner("ONLY MAGIC CAN HURT IT - SCAN CARDS!", (255, 120, 210), 0.8, 3.2, 1)
        self.sfx.play("boss_appear")

    #TODO:Calculate the score needed to spawn the next boss.
    def boss_spawn_score(self):
        return BOSS_FIRST_SCORE + BOSS_SCORE_STEP * self.bosses_defeated

    #TODO:Calculate the time delay before the boss attacks again.
    def boss_strike_delay(self):
        base = max(BOSS_STRIKE_MIN, BOSS_STRIKE_BASE - BOSS_STRIKE_STEP * self.bosses_defeated)
        return max(BOSS_STRIKE_MIN, (base - 0.5 * self.difficulty()) * random.uniform(0.85, 1.15))

    #TODO:Update the boss, schedule its attacks, and check for lightning strikes.
    def update_boss(self, dt):
        u, gt = self.u, self.gt
        b = self.boss
        if b is None:
            if self.boss_spawn_at is None:
                if self.score >= self.boss_spawn_score():
                    self.boss_spawn_at = self.t + BOSS_WARN_TIME
                    self.banner("AN ALIEN SHIP IS APPROACHING...", (80, 200, 255), 1.0, BOSS_WARN_TIME, 0)
            elif self.t >= self.boss_spawn_at:
                self.boss_spawn_at = None
                self.spawn_boss()
            return
        if b.dying >= 0:
            k = clamp((gt - b.dying) / BOSS_DEATH_TIME, 0.0, 1.0)
            b.hit_flash = max(0.0, b.hit_flash - dt)
            ey = b.cy + k * k * 120 * u                          # the ship sinks while it dies
            n = (16 + 20 * k) * dt
            for _ in range(int(n) + (1 if random.random() < n - int(n) else 0)):
                px = b.cx + random.uniform(-100, 100) * u * (1 - 0.4 * k)
                py = ey + random.uniform(-30, 30) * u
                self.spark(px, py, 10, ELEMS["fire"][1], (80, 320), (0.3, 0.8), (3, 7), grav=200)
                self.spark(px, py, 5, (60, 235, 255), (60, 220), (0.2, 0.5), (2, 5))
                self.spark(px, py, 4, (70, 70, 80), (30, 120), (0.6, 1.2), (5, 9), grav=-120, kind=3)
                self.ring(px, py, 6 * u, 46 * u, 0.35, (60, 200, 255), 4)
                if random.random() < 0.35:
                    self.flash_until = self.now + 0.04
            if gt - b.dying > BOSS_DEATH_TIME:
                self.spark(b.cx, ey, 80, WHITE, (150, 650), (0.5, 1.4), (3, 8), grav=250)
                self.spark(b.cx, ey, 50, ELEMS["fire"][1], (100, 500), (0.5, 1.2), (4, 9), grav=200)
                self.ring(b.cx, ey, 20 * u, 400 * u, 0.9, WHITE, 10)
                self.ring(b.cx, ey, 10 * u, 280 * u, 0.7, GOLD, 6)
                self.flash_until = self.now + 0.1
                self.boss = None
            return
        b.cx = self.w / 2 + math.sin((gt - b.birth) * 0.45 + b.ph) * self.w * 0.30
        b.cy = self.top_h + 100 * u + math.sin(gt * 1.3) * 6 * u
        b.hit_flash = max(0.0, b.hit_flash - dt)
        n = 50 * dt
        for _ in range(int(n) + (1 if random.random() < n - int(n) else 0)):
            x, y, vy = b.cx + random.uniform(-115, 115) * u, b.cy + 36 * u, random.uniform(750, 950) * u
            self.emit(x, y, -60 * u, vy, max(0.1, (self.h - y) / vy), (235, 205, 160), 1, 0.0, 7)
        if self.paralyzed or self.challenge is not None:             # give the player time to scan
            b.strike_t = max(b.strike_t, 1.0)
            b.alien_shot_t = max(b.alien_shot_t, 1.0)
        b.strike_t -= dt
        if b.strike_t <= 0:
            tx = clamp(self.sx + random.uniform(-130, 130) * u, self.margin, self.w - self.margin)
            b.warns.append(Obj(x=tx, t0=gt, dur=1.2))
            b.strike_t = self.boss_strike_delay()
        for warn in list(b.warns):
            if gt - warn.t0 >= warn.dur:
                b.warns.remove(warn)
                gy = self.ground.top
                b.bolts.append(Obj(t0=gt, pts=jag(warn.x, b.cy + 30 * u, warn.x, gy, 9, 22 * u)))
                self.sfx.play("zap")
                self.flash_until = self.now + 0.08
                self.spark(warn.x, gy, 12, (40, 235, 255), (100, 340), (0.2, 0.5), (2, 4), arc=(-3.14, 0))
                self.ring(warn.x, gy, 10 * u, 60 * u, 0.3, (40, 235, 255), 4)
                if abs(self.sx - warn.x) < 46 * u:
                    self.lose_life("ZAPPED!")
        b.bolts = [x for x in b.bolts if gt - x.t0 < 0.28]
        b.alien_shot_t -= dt
        if b.alien_shot_t <= 0:
            sx, sy = b.cx, b.cy + 38 * u
            tx, ty = self.sx, self.slime_base_y() - 25 * u
            length = math.hypot(tx - sx, ty - sy) + 1e-6
            speed = ALIEN_SHOT_SPEED * u
            b.alien_shots.append(Obj(x=sx, y=sy, vx=(tx - sx) / length * speed,
                                      vy=(ty - sy) / length * speed, r=12 * u))
            b.alien_shot_t = ALIEN_SHOT_INTERVAL * random.uniform(0.8, 1.2)
        for shot in list(b.alien_shots):
            shot.x += shot.vx * dt
            shot.y += shot.vy * dt
            if math.hypot(shot.x - self.sx, shot.y - (self.slime_base_y() - 25 * u)) < 35 * u + shot.r:
                b.alien_shots.remove(shot)
                self.alien_hit()
            elif shot.y > self.h + 40 * u or shot.x < -30 * u or shot.x > self.w + 30 * u:
                b.alien_shots.remove(shot)

    #TODO: Damage the boss. Called ONLY when a scanned ingredient power is cast.
    def boss_hit(self, cost=0, power=None):
        b, u = self.boss, self.u
        if not self.boss_alive():
            return
        col = ELEMS[power][1] if power in ELEMS else (40, 235, 255)
        b.hp -= 1
        self.sfx.play("boss_hit")
        b.hit_flash = 0.3
        b.hit_color = col
        self.flash_until = self.now + 0.08
        self.ring(b.cx, b.cy, 10 * u, 130 * u, 0.45, col, 6)
        self.ring(b.cx, b.cy, 6 * u, 80 * u, 0.3, WHITE, 3)
        self.float_text(f"MAGIC HIT!  BOSS HP: {max(0, b.hp)}/{b.max_hp}", b.cx, b.cy + 76 * u, col)
        self.spark(b.cx, b.cy, 26, col, (120, 420), (0.3, 0.7), (2, 6))
        self.spark(b.cx, b.cy, 10, WHITE, (80, 300), (0.2, 0.4), (2, 4))
        if power in (None, "lightning"):
            sx = b.cx + random.uniform(-40, 40) * u
            self.boss_strikes.append(Obj(t0=self.gt, x=sx, y=b.cy,
                                         pts=jag(sx + random.uniform(-30, 30) * u, 0, sx, b.cy, 10, 26 * u),
                                         pts2=jag(sx + random.uniform(-30, 30) * u, 0, sx, b.cy, 8, 20 * u)))
        if b.hp <= 0:
            b.dying = self.gt
            self.sfx.play("boss_dead")
            b.warns.clear()
            b.bolts.clear()
            b.alien_shots.clear()
            self.bosses_defeated += 1
            self.lives = START_LIVES
            self.add_points(POINTS_BOSS)
            self.banner("BOSS DEFEATED!", MINT, 1.2, 2.2, 0)
            self.spark(b.cx, b.cy, 60, WHITE, (100, 520), (0.4, 1.2), (3, 7), grav=300, kind=3)
            self.ring(b.cx, b.cy, 20 * u, 260 * u, 0.8, MINT, 8)
            self.parts = [p for p in self.parts if p.kind != 7]
            if self.last_target == "boss":
                self.last_target = None

    #TODO:Select a random point on the face outline and return its outward direction.
    def oval_point(self, geom, upper=False):
        pts = geom.pts[OVAL_IDX]
        for _ in range(3):
            i = random.randrange(len(pts))
            if not upper or pts[i][1] < geom.center[1] + 0.1 * geom.fw:
                break
        p = pts[i]
        n = p - geom.center
        n = n / (np.linalg.norm(n) + 1e-6)
        return p, n

    #TODO:Create particle effects around the face based on active elemental powers.
    def emit_face_fx(self, dt):
        geom = self.geom
        levels = self.fx_levels()
        if geom is None or not levels:
            return
        u, fw = self.u, geom.fw
        share = 1.0 / math.sqrt(len(levels))

        #TODO:Calculate how many particles to create for an effect.
        def count(rate, level):
            n = rate * dt * level * share
            return int(n) + (1 if random.random() < n - int(n) else 0)

        for kind, level in levels.items():
            if kind == "fire":
                for _ in range(count(22, level)):
                    p, n = self.oval_point(geom, True)
                    q = p + n * fw * 0.02
                    self.emit(q[0], q[1], random.uniform(-30, 30) * u + n[0] * 40 * u, -random.uniform(100, 220) * u,
                              random.uniform(0.4, 0.8), ELEMS["fire"][1], fw * random.uniform(0.03, 0.06), -80 * u, 6)
            elif kind == "ice":
                for _ in range(count(16, level)):
                    p, n = self.oval_point(geom)
                    q = p + n * fw * 0.05
                    self.emit(q[0], q[1], n[0] * 40 * u + random.uniform(-25, 25) * u, n[1] * 40 * u + random.uniform(0, 40) * u,
                              random.uniform(0.8, 1.3), (255, 235, 205), fw * random.uniform(0.02, 0.035), 20 * u, 4)
            elif kind == "lightning":
                for _ in range(count(20, level)):
                    p, n = self.oval_point(geom)
                    speed = random.uniform(200, 420) * u
                    self.emit(p[0], p[1], n[0] * speed, n[1] * speed, random.uniform(0.2, 0.35), ELEMS["lightning"][1],
                              random.uniform(2, 3.5) * u, 0.0, 0)

    #TODO:Draw the visual effects of active elemental powers on the face.
    def draw_face_fx(self, img, glow):
        geom = self.geom
        levels = self.fx_levels()
        if geom is None or not levels or self.state != "PLAYING":
            return
        fw = geom.fw
        oval = geom.pts[OVAL_IDX]
        center = geom.center
        for kind, level in levels.items():
            if kind == "fire":
                col = ELEMS["fire"][1]
                cv2.polylines(glow, [oval.astype(np.int32)], True, scale_col(col, 0.95 * level), max(5, int(0.065 * fw)), cv2.LINE_AA)
                cv2.polylines(img, [oval.astype(np.int32)], True, scale_col(col, 0.8 * level), max(2, int(0.018 * fw)), cv2.LINE_AA)
                for e in (geom.el, geom.er):
                    cv2.circle(glow, ip(*e), max(3, int(0.07 * fw)), scale_col((30, 130, 255), level), -1, cv2.LINE_AA)
                    cv2.circle(glow, ip(*e), max(2, int(0.035 * fw)), scale_col((120, 240, 255), level), -1, cv2.LINE_AA)
            elif kind == "ice":
                col = ELEMS["ice"][1]
                fill_poly_alpha(img, oval, (255, 190, 80), 0.15 * level)
                cv2.polylines(glow, [oval.astype(np.int32)], True, scale_col(col, 1.0 * level), max(5, int(0.065 * fw)), cv2.LINE_AA)
                cv2.polylines(img, [oval.astype(np.int32)], True, scale_col(col, 0.9 * level), max(2, int(0.018 * fw)), cv2.LINE_AA)
                for e in (geom.el, geom.er):
                    cv2.circle(glow, ip(*e), max(3, int(0.06 * fw)), scale_col((255, 210, 120), level), -1, cv2.LINE_AA)
                for i in range(0, len(oval), 4):
                    p = oval[i]
                    out = (p - center) / (np.linalg.norm(p - center) + 1e-6)
                    length = fw * (0.07 + 0.06 * ((i * 37) % 5) / 5.0) * level
                    side = np.array([-out[1], out[0]])
                    crystal = np.array([p, p + out * length * 0.5 + side * fw * 0.022, p + out * length,
                                        p + out * length * 0.5 - side * fw * 0.022], np.int32)
                    cv2.fillPoly(img, [crystal], (255, 235, 190), cv2.LINE_AA)
                    cv2.polylines(img, [crystal], True, (255, 170, 60), 1, cv2.LINE_AA)
            elif kind == "lightning":
                col = ELEMS["lightning"][1]
                for e in (geom.el, geom.er):
                    cv2.circle(glow, ip(*e), max(3, int(0.07 * fw)), scale_col(col, level), -1, cv2.LINE_AA)
                    cv2.circle(img, ip(*e), max(2, int(0.03 * fw)), WHITE, -1, cv2.LINE_AA)
                for _ in range(4):
                    if random.random() < 0.7 * level:
                        p = oval[random.randrange(len(oval))]
                        out = (p - center) / (np.linalg.norm(p - center) + 1e-6)
                        ang = random.uniform(-0.7, 0.7)
                        ca, sa = math.cos(ang), math.sin(ang)
                        d = np.array([out[0] * ca - out[1] * sa, out[0] * sa + out[1] * ca])
                        q = p + d * fw * random.uniform(0.15, 0.38)
                        arc = jag(p[0], p[1], q[0], q[1], 4, fw * 0.04)
                        cv2.polylines(glow, [arc], False, col, max(2, int(0.025 * fw)), cv2.LINE_AA)
                        cv2.polylines(img, [arc], False, WHITE, 1, cv2.LINE_AA)
                if random.random() < 0.05 * level:
                    cv2.circle(glow, ip(*center), int(fw * 0.8), (50, 150, 180), -1, cv2.LINE_AA)


    #TODO:Draw particles with different shapes, colors, and fading effects.
    def draw_particles(self, img, glow):
        for p in self.parts:
            f = p.life / p.max_life
            x, y = p.x, p.y
            if p.kind == 3:
                r = max(1, int(p.size * (0.4 + 0.6 * f)))
                cv2.circle(img, ip(x, y), r + 1, (30, 24, 36), -1, cv2.LINE_AA)
                cv2.circle(img, ip(x, y), r, p.color, -1, cv2.LINE_AA)
            elif p.kind == 4:
                s = max(2, int(p.size * (0.5 + 0.5 * f)))
                shard = np.array([(x, y - s * 1.5), (x + s, y), (x, y + s * 1.5), (x - s, y)], np.int32)
                cv2.fillPoly(img, [shard], (255, 238, 205), cv2.LINE_AA)
                cv2.polylines(img, [shard], True, (255, 170, 60), 1, cv2.LINE_AA)
            elif p.kind == 6:
                col = (60, 235, 255) if f > 0.6 else (30, 150, 255) if f > 0.3 else (25, 60, 215)
                cv2.circle(glow, ip(x, y), max(1, int(p.size * (0.4 + 0.6 * f))), scale_col(col, min(1.0, f * 1.6)), -1, cv2.LINE_AA)
            elif p.kind == 7:
                cv2.line(img, ip(x, y), ip(x - p.vx * 0.025, y - p.vy * 0.025), p.color, 1, cv2.LINE_AA)
            else:
                cv2.circle(glow, ip(x, y), max(1, int(p.size * (0.4 + 0.6 * f))), scale_col(p.color, min(1.0, f * 1.3)), -1, cv2.LINE_AA)

    #TODO:Draw a power-up with its element color and matching symbol.
    def draw_pu(self, img, glow, kind, x, y, r):
        col = ELEMS[kind][1]
        c = ip(x, y)
        R = max(4, int(r))
        if glow is not None:
            cv2.circle(glow, c, int(R * 1.5), scale_col(col, 0.30), -1, cv2.LINE_AA)
        cv2.circle(img, c, R, scale_col(col, 0.45), -1, cv2.LINE_AA)
        cv2.circle(img, c, max(2, R - 2), col, -1, cv2.LINE_AA)
        cv2.ellipse(img, (c[0] - int(R * 0.33), c[1] - int(R * 0.42)), (max(1, int(R * 0.24)), max(1, int(R * 0.14))),
                    -35, 0, 360, mix_white(col, 0.65), -1, cv2.LINE_AA)
        cv2.circle(img, c, R, WHITE, 1, cv2.LINE_AA)

        #TODO:Convert the element symbol points into drawing coordinates.
        def shape(pts):
            return np.array([(x + px * R, y + py * R) for px, py in pts], np.int32)

        if kind == "fire":
            cv2.fillPoly(img, [shape([(0, -0.7), (0.35, -0.15), (0.28, 0.45), (0, 0.62), (-0.28, 0.45), (-0.35, -0.15)])], (200, 245, 255), cv2.LINE_AA)
        elif kind == "ice":
            for a in (0, 60, 120):
                dx, dy = math.cos(math.radians(a)) * 0.62, math.sin(math.radians(a)) * 0.62
                cv2.line(img, ip(x - dx * R, y - dy * R), ip(x + dx * R, y + dy * R), WHITE, max(1, R // 7), cv2.LINE_AA)
        elif kind == "shockwave":
            for rr in (0.28, 0.58):
                cv2.circle(img, c, max(1, int(R * rr)), WHITE, max(1, R // 7), cv2.LINE_AA)
        elif kind == "lightning":
            cv2.fillPoly(img, [shape([(0.12, -0.72), (-0.38, 0.12), (-0.02, 0.12), (-0.16, 0.72), (0.4, -0.18), (0.05, -0.18)])], WHITE, cv2.LINE_AA)

    #TODO:Add screen effects when the slime is hurt, the game ends, or a flash occurs.
    def draw_overlays(self, frame, now):
        gt = self.gt
        a = 0.0
        if self.state == "PLAYING" and gt < self.hurt_until:
            a = 0.3 * (self.hurt_until - gt) / 0.4
        if self.state == "GAME_OVER":
            a = max(a, 0.25 * max(0.0, 1 - (now - self.over_t0) / 1.0))
        if a > 0.01:
            frame[:] = cv2.addWeighted(frame, 1 - a, self.red, a, 0)
        if now < self.flash_until:
            frame[:] = cv2.convertScaleAbs(frame, alpha=1.0, beta=int(60 * (self.flash_until - now) / 0.1))

    #TODO:Draw the game world, including the slime, boss, objects, spells, and effects.
    def render_world(self, frame, glow, now):
        u = self.u
        frame[:] = cv2.addWeighted(cv2.convertScaleAbs(frame, alpha=0.92), 1.0, self.tint, 0.10, 0)
        if self.boss is not None:
            frame[:] = cv2.convertScaleAbs(frame, alpha=0.82)
        geom = self.geom
        if geom is not None and self.show_mesh:
            for a, b in FACE_CONTOURS:
                cv2.line(frame, tuple(geom.pts[a].astype(int)), tuple(geom.pts[b].astype(int)), (255, 255, 0), 1, cv2.LINE_AA)
        if geom is not None:
            self.draw_face_fx(frame, glow)
        if self.boss is not None:
            self.draw_boss(frame, glow, now)
        if self.falling:
            self.draw_slime(frame, glow, now)
        self.ground.draw(frame)
        self.draw_warnings(frame, now)
        for o in self.obs:
            if o.kind == "rock":
                self.draw_rock(frame, o)
            else:
                self.draw_bomb(frame, glow, o, now)
        if not self.falling:
            self.draw_slime(frame, glow, now)
        self.draw_wand(frame, glow, now)
        for s in self.spells:
            self.draw_spell(frame, glow, s)
        self.draw_bolt(frame, glow)
        self.draw_balls(frame, glow)
        self.draw_targets(frame, glow, now)
        if self.boss is not None:
            for shot in getattr(self.boss, "alien_shots", []):
                center = ip(shot.x, shot.y)
                cv2.circle(glow, center, int(shot.r * 2.2), (255, 80, 190), -1, cv2.LINE_AA)
                cv2.circle(frame, center, int(shot.r), (255, 90, 210), -1, cv2.LINE_AA)
                cv2.circle(frame, center, max(2, int(shot.r * 0.4)), WHITE, -1, cv2.LINE_AA)
            for bolt in self.boss.bolts:
                f = (self.gt - bolt.t0) / 0.28
                cv2.polylines(glow, [bolt.pts], False, scale_col((40, 235, 255), 1 - f), int(10 * u), cv2.LINE_AA)
                cv2.polylines(frame, [bolt.pts], False, scale_col(WHITE, 1 - 0.5 * f), max(2, int(4 * u)), cv2.LINE_AA)
        self.draw_boss_strikes(frame, glow)
        self.draw_waves(frame, glow)
        self.draw_particles(frame, glow)
        for r in self.rings:
            fr = r.age / r.dur
            radius = r.r0 + (r.r1 - r.r0) * ease_out(fr)
            cv2.circle(glow, ip(r.x, r.y), max(1, int(radius)), scale_col(r.color, 1 - fr),
                       max(1, int(r.thick * u * (1 - 0.5 * fr))), cv2.LINE_AA)

    #TODO:Draw the boss's lightning strikes and remove expired strikes.
    def draw_boss_strikes(self, img, glow):
        u = self.u
        col = ELEMS["lightning"][1]
        keep = []
        for st in self.boss_strikes:
            age = self.gt - st.t0
            if age >= BOSS_STRIKE_TIME:
                continue
            keep.append(st)
            fade = 1.0 - age / BOSS_STRIKE_TIME
            if int(age * 40) % 2 == 0 or age < 0.15:
                cv2.polylines(glow, [st.pts], False, scale_col(col, fade), max(8, int(18 * u)), cv2.LINE_AA)
                cv2.polylines(img, [st.pts], False, scale_col(col, fade), max(3, int(7 * u)), cv2.LINE_AA)
                cv2.polylines(img, [st.pts], False, scale_col(WHITE, fade), max(1, int(3 * u)), cv2.LINE_AA)
                cv2.polylines(glow, [st.pts2], False, scale_col(col, 0.7 * fade), max(5, int(10 * u)), cv2.LINE_AA)
                cv2.polylines(img, [st.pts2], False, scale_col(WHITE, 0.8 * fade), max(1, int(2 * u)), cv2.LINE_AA)
            cv2.circle(glow, ip(st.x, st.y), int((30 + 40 * (1 - fade)) * u), scale_col(col, 0.8 * fade), -1, cv2.LINE_AA)
            cv2.circle(img, ip(st.x, st.y), max(2, int(10 * u * fade)), WHITE, -1, cv2.LINE_AA)
        self.boss_strikes = keep

    #TODO:Draw the slime character and show its current movement, face, and damage state.
    def draw_slime(self, img, glow, now):
        u = self.u
        if self.state == "PLAYING" and not self.falling and self.death_t0 is None and self.gt < self.invuln_until and int(now * 14) % 2:
            return
        x, base_y = self.sx, self.slime_base_y()
        vn = clamp(self.svx / (SLIME_SPEED * u), -1, 1)
        squash = 1.0 + 0.05 * math.sin(now * 5) + 0.10 * abs(vn)
        hw, hh = 40 * u * squash, 46 * u / squash
        if self.death_t0 is not None:                              # melt into a puddle
            dk = clamp((self.gt - self.death_t0) / SLIME_DEATH_TIME, 0.0, 1.0)
            hw *= 1.0 + 0.7 * dk
            hh *= 1.0 - 0.85 * dk
        ts = np.linspace(math.pi, 0, 24)
        dome = [(x + math.cos(t) * hw + vn * 7 * u * math.sin(t), base_y - math.sin(t) * hh) for t in ts]
        body_shape = np.array(dome + [(x + hw, base_y), (x - hw, base_y)], np.int32)
        body, edge = (110, 235, 120), (50, 150, 50)
        hurt = (self.gt < self.hurt_until and self.state == "PLAYING") or self.falling or self.death_t0 is not None
        if hurt:
            body = (110, 110, 240)
        if self.boosting():
            cv2.polylines(glow, [body_shape], True, ELEMS["lightning"][1], max(4, int(7 * u)), cv2.LINE_AA)
            if random.random() < 0.6:
                a = random.uniform(0, math.pi)
                p0 = (x + math.cos(a) * hw, base_y - math.sin(a) * hh)
                q = (p0[0] + random.uniform(-18, 18) * u, p0[1] - random.uniform(6, 22) * u)
                cv2.polylines(glow, [jag(p0[0], p0[1], q[0], q[1], 3, 5 * u)], False, ELEMS["lightning"][1], 3, cv2.LINE_AA)
        cv2.fillPoly(img, [body_shape], body, cv2.LINE_AA)
        cv2.polylines(img, [body_shape], True, edge, max(2, int(3 * u)), cv2.LINE_AA)
        cv2.ellipse(img, ip(x - hw * 0.35, base_y - hh * 0.65), (int(hw * 0.2), int(hh * 0.1)), -30, 0, 360, (225, 255, 230), -1, cv2.LINE_AA)
        look = self.face_dir * 3 * u + vn * 3 * u
        for side in (-1, 1):
            ec = ip(x + side * hw * 0.38, base_y - hh * 0.42)
            cv2.circle(img, ec, int(8 * u), WHITE, -1, cv2.LINE_AA)
            cv2.circle(img, ec, int(8 * u), (50, 40, 50), 1, cv2.LINE_AA)
            cv2.circle(img, (ec[0] + int(look), ec[1] + (int(2 * u) if hurt else 0)), int(4 * u), (50, 40, 50), -1, cv2.LINE_AA)
        my = base_y - hh * 0.26
        if self.falling:
            cv2.ellipse(img, ip(x, my), (int(7 * u), int(10 * u)), 0, 0, 360, (30, 20, 40), -1, cv2.LINE_AA)
        elif self.mouth_amt > 0.15:
            cv2.ellipse(img, ip(x, my), (int((10 - 3 * self.mouth_amt) * u), int((3 + 9 * self.mouth_amt) * u)), 0, 0, 360, (30, 20, 40), -1, cv2.LINE_AA)
        elif hurt or (self.lives == 1 and self.state == "PLAYING"):
            cv2.ellipse(img, ip(x, base_y - hh * 0.12), (int(8 * u), int(4 * u)), 0, 200, 340, (50, 40, 50), max(2, int(2 * u)), cv2.LINE_AA)
        else:
            cv2.ellipse(img, ip(x, my), (int(10 * u), int(7 * u)), 0, 20, 160, (50, 40, 50), max(2, int(2 * u)), cv2.LINE_AA)

    #TODO:Draw the wand and its glowing tip, including the active power color.
    def draw_wand(self, img, glow, now):
        u = self.u
        if self.state == "READY":
            return
        bx, by = self.wand_base()
        ang = self.wand_angle() + math.sin(now * 3) * 0.05 + self.cast_anim * math.sin(self.cast_anim * 18) * 0.35
        length = 40 * u - self.cast_anim * 5 * u
        tip = (bx + math.cos(ang) * length, by + math.sin(ang) * length)
        cv2.line(img, ip(bx, by), ip(*tip), (20, 30, 50), max(4, int(6 * u)), cv2.LINE_AA)
        cv2.line(img, ip(bx, by), ip(*tip), (60, 110, 170), max(2, int(3.5 * u)), cv2.LINE_AA)
        mid = (bx + math.cos(ang) * length * 0.2, by + math.sin(ang) * length * 0.2)
        cv2.circle(img, ip(*mid), max(2, int(3 * u)), GOLD, -1, cv2.LINE_AA)
        glow_level = 0.4 + 0.2 * math.sin(now * 6) + 1.2 * self.cast_anim
        col = PINK
        if self.challenge is not None:
            col = ELEMS[self.challenge_power][1] if self.challenge_kind == "magic" else (255, 80, 190)
        elif self.breath is not None:
            col = ELEMS[self.breath.kind][1]
        elif self.balls:
            col = ELEMS[self.balls[0].kind][1]
        elif self.boosting():
            col = ELEMS["lightning"][1]
        cv2.circle(glow, ip(*tip), int((9 + 8 * self.cast_anim) * u), scale_col(col, min(1.0, glow_level)), -1, cv2.LINE_AA)
        R = (5 + 3 * self.cast_anim) * u
        star = []
        for i in range(8):
            r = R if i % 2 == 0 else R * 0.45
            a = ang + i * math.pi / 4
            star.append((tip[0] + math.cos(a) * r, tip[1] + math.sin(a) * r))
        cv2.fillPoly(img, [np.array(star, np.int32)], mix_white(col, 0.5), cv2.LINE_AA)
        cv2.polylines(img, [np.array(star, np.int32)], True, WHITE, 1, cv2.LINE_AA)

    #TODO:Draw a spell projectile and its trail.
    def draw_spell(self, img, glow, s):
        if len(s.trail) > 1:
            pts = np.array(s.trail, dtype=np.int32)
            cv2.polylines(img, [pts], False, PINK, max(2, int(s.r)), cv2.LINE_AA)
        c = ip(s.x, s.y)
        cv2.circle(glow, c, int(s.r * 1.8), PINK, -1, cv2.LINE_AA)
        cv2.circle(img, c, int(s.r), PINK, -1, cv2.LINE_AA)
        cv2.circle(img, c, max(1, int(s.r * 0.45)), WHITE, -1, cv2.LINE_AA)

    #TODO:Draw the lightning bolt and its fading trail.
    def draw_bolt(self, img, glow):
        b = self.bolt
        if b is None:
            return
        u = self.u
        col = ELEMS["lightning"][1]
        fade = 1.0 if b.end_t is None else max(0.0, 1 - (self.gt - b.end_t) / 0.35)
        pts = b.trail + ([(b.x, b.y)] if b.end_t is None else [])
        for i in range(len(pts) - 1):
            seg = jag(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 6, 8 * u)
            cv2.polylines(glow, [seg], False, scale_col(col, fade), max(3, int(7 * u)), cv2.LINE_AA)
            cv2.polylines(img, [seg], False, scale_col(WHITE, fade), max(1, int(2 * u)), cv2.LINE_AA)
        if b.end_t is None:
            cv2.circle(glow, ip(b.x, b.y), int(14 * u), (60, 220, 255), -1, cv2.LINE_AA)
            cv2.circle(img, ip(b.x, b.y), int(5 * u), WHITE, -1, cv2.LINE_AA)

    #TODO:Highlight spell targets so the player can see which objects can be hit.
    def draw_targets(self, img, glow, now):
        u = self.u
        targets = [s.target for s in self.spells]
        if self.last_target is not None and self.gt - self.last_target_time < TARGET_GLOW_TIME:
            targets.append(self.last_target)
        seen = []
        for t in targets:
            if any(t is q for q in seen):
                continue
            seen.append(t)
            pos = self.target_pos(t)
            if pos is None:
                continue
            r = int(34 * u) if isinstance(t, str) else int(t.r + 8 * u)
            c = ip(*pos)
            pulse = 0.6 + 0.4 * math.sin(now * 10)
            cv2.circle(glow, c, r + int(4 * u), scale_col((120, 120, 255), pulse), max(4, int(8 * u)), cv2.LINE_AA)
            cv2.circle(img, c, r, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.circle(img, c, r, (90, 90, 255), 2, cv2.LINE_AA)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cv2.line(img, (c[0] + dx * (r - int(4 * u)), c[1] + dy * (r - int(4 * u))),
                         (c[0] + dx * (r + int(7 * u)), c[1] + dy * (r + int(7 * u))), (60, 60, 255), 2, cv2.LINE_AA)

    #TODO:Draw shockwaves spreading out from their starting points.
    def draw_waves(self, img, glow):
        u = self.u
        reach = SHOCKWAVE_RANGE * u
        for wave in self.waves:
            progress = clamp((self.gt - wave.t0) / SHOCKWAVE_TIME, 0.0, 1.0)
            distance = reach * ease_out(progress)
            fade = 1.0 - progress
            y = int(wave.y - 5 * u)
            origin = (int(wave.x), y)
            for side in (-1, 1):
                x = int(wave.x + side * distance)
                front = (x, y)
                cv2.line(glow, origin, front, scale_col(GOLD, 0.55 * fade), max(8, int(18 * u)), cv2.LINE_AA)
                cv2.line(img, origin, front, scale_col(GOLD, fade), max(2, int(5 * u)), cv2.LINE_AA)
                cv2.line(glow, (x, y - int(48 * u)), front, scale_col(WHITE, 0.9 * fade), max(4, int(8 * u)), cv2.LINE_AA)
                cv2.line(img, (x, y - int(48 * u)), front, scale_col(WHITE, fade), max(2, int(3 * u)), cv2.LINE_AA)
                rr = max(3, int((10 + 8 * (1.0 - fade)) * u))
                cv2.circle(glow, front, rr * 2, scale_col(GOLD, 0.9 * fade), -1, cv2.LINE_AA)
                cv2.circle(img, front, rr, WHITE, -1, cv2.LINE_AA)
                cv2.circle(img, front, rr + max(2, int(5 * u)), GOLD, max(1, int(2 * u)), cv2.LINE_AA)
            origin_r = int((12 + 38 * progress) * u)
            cv2.circle(glow, origin, max(2, origin_r), scale_col(GOLD, 0.75 * fade), max(3, int(8 * u)), cv2.LINE_AA)
            cv2.circle(img, origin, max(2, origin_r), WHITE, max(1, int(2 * u)), cv2.LINE_AA)

    #TODO:Draw a frozen effect over an object.
    def frost(self, img, poly, c, r):
        fill_poly_alpha(img, poly, (255, 190, 70), 0.55)
        cv2.polylines(img, [np.asarray(poly).astype(np.int32)], True, WHITE, 2, cv2.LINE_AA)
        for a in (0, 60, 120):
            dx, dy = math.cos(math.radians(a)) * r * 0.6, math.sin(math.radians(a)) * r * 0.6
            cv2.line(img, ip(c[0] - dx, c[1] - dy), ip(c[0] + dx, c[1] + dy), WHITE, 1, cv2.LINE_AA)

    #TODO:Draw a rock obstacle and show its frozen state when needed.
    def draw_rock(self, img, o):
        u = self.u
        shape = np.array([(o.x + math.cos(o.rot + i * 6.2832 / 9) * o.r * o.shape[i],
                           o.y + math.sin(o.rot + i * 6.2832 / 9) * o.r * o.shape[i]) for i in range(9)], np.int32)
        cv2.fillPoly(img, [shape], (118, 112, 125), cv2.LINE_AA)
        cv2.polylines(img, [shape], True, (55, 50, 62), max(2, int(2 * u)), cv2.LINE_AA)
        cv2.circle(img, ip(o.x - o.r * 0.28, o.y - o.r * 0.3), max(2, int(o.r * 0.3)), (150, 145, 158), -1, cv2.LINE_AA)
        if self.gt < o.freeze_until:
            self.frost(img, shape, (o.x, o.y), o.r)

    #TODO:Draw a bomb obstacle with its fuse, warning symbol, glow, and frozen effect.
    def draw_bomb(self, img, glow, o, now):
        u = self.u
        r = o.r
        c = ip(o.x, o.y)
        pulse = 0.5 + 0.5 * math.sin(now * 10 + o.rot)
        cv2.circle(glow, c, int(r * (1.7 + 0.3 * pulse)), (0, 0, int(70 + 80 * pulse)), -1, cv2.LINE_AA)
        cv2.circle(img, c, int(r), (35, 30, 38), -1, cv2.LINE_AA)
        cv2.circle(img, c, int(r), (90, 80, 100), max(2, int(2 * u)), cv2.LINE_AA)
        cv2.ellipse(img, (c[0] - int(r * 0.35), c[1] - int(r * 0.4)), (int(r * 0.25), int(r * 0.14)), -35, 0, 360, (120, 110, 130), -1, cv2.LINE_AA)
        cap = (c[0], c[1] - int(r * 0.95))
        cv2.rectangle(img, (cap[0] - int(r * 0.3), cap[1] - int(r * 0.18)), (cap[0] + int(r * 0.3), cap[1] + int(r * 0.12)), (110, 110, 120), -1)
        fuse_end = (cap[0] + int(r * 0.5), cap[1] - int(r * 0.7))
        cv2.line(img, cap, fuse_end, (60, 120, 170), max(2, int(2 * u)), cv2.LINE_AA)
        cv2.circle(glow, fuse_end, int(r * 0.45 * (0.6 + 0.4 * math.sin(now * 25 + o.rot)) + 2), (0, 200, 255), -1, cv2.LINE_AA)
        s = r * 0.5
        tri = np.array([(c[0], c[1] - s * 0.9), (c[0] - s, c[1] + s * 0.7), (c[0] + s, c[1] + s * 0.7)], np.int32)
        cv2.fillPoly(img, [tri], (0, int(180 + 50 * pulse), 255), cv2.LINE_AA)
        cv2.polylines(img, [tri], True, (0, 0, 120), max(1, int(2 * u)), cv2.LINE_AA)
        if self.gt < o.freeze_until:
            self.frost(img, ellipse_points(o.x, o.y, r * 1.15, r * 1.15, 24), (o.x, o.y), r)

    # Draw the Alien Boss: a metallic UFO with a glass dome, a watching alien pilot, and glowing effects.
    def draw_boss(self, img, glow, now):
        u, b = self.u, self.boss
        dying = b.dying >= 0
        k = clamp((self.gt - b.dying) / BOSS_DEATH_TIME, 0.0, 1.0) if dying else 0.0
        s = u * (1.0 - 0.65 * k)
        cx, cy = b.cx, b.cy
        if dying:                                                  # shake and sink while dying
            cx += random.uniform(-1, 1) * (1 - k) * 10 * u
            cy += k * k * 120 * u
        flash = clamp(b.hit_flash / 0.3, 0.0, 1.0)
        fcol = getattr(b, "hit_color", WHITE)
        pulse = 0.5 + 0.5 * math.sin(now * 5)

        def tint(col):
            t = max(flash, 0.7 * k)
            tgt = WHITE if dying else fcol
            return tuple(int(col[i] + (tgt[i] - col[i]) * t) for i in range(3))

        def E(c, ax, ay, col, thick=-1, a0=0, a1=360, target=img):
            cv2.ellipse(target, ip(*c), (max(1, int(ax)), max(1, int(ay))), 0, a0, a1, col, thick, cv2.LINE_AA)

        # glow under the ship + thruster
        E((cx, cy + 34 * s), 90 * s, 16 * s, scale_col((120, 255, 180), 0.35 + 0.3 * pulse), -1, target=glow)
        E((cx, cy + 30 * s), 42 * s, 8 * s, scale_col((255, 210, 90), 0.6 + 0.4 * pulse), -1, target=glow)
        if flash > 0:
            E((cx, cy + 6 * s), 140 * s, 50 * s, scale_col(fcol, 0.8 * flash), -1, target=glow)

        if dying:
            E((cx, cy + 10 * s), 150 * s, 55 * s, scale_col((40, 120, 255), 0.5 + 0.5 * math.sin(now * 30)), -1, target=glow)

        # antennae with pulsing orbs
        for side in (-1, 1):
            base = ip(cx + side * 40 * s, cy - 40 * s)
            tip = ip(cx + side * 64 * s, cy - 82 * s + math.sin(now * 4 + side) * 3 * s)
            cv2.line(img, base, tip, (50, 60, 55), max(4, int(7 * s)), cv2.LINE_AA)
            cv2.line(img, base, tip, (150, 190, 160), max(2, int(3 * s)), cv2.LINE_AA)
            cv2.circle(glow, tip, int((13 + 5 * pulse) * s), (255, 90, 220), -1, cv2.LINE_AA)
            cv2.circle(img, tip, max(3, int(7 * s)), tint((255, 120, 235)), -1, cv2.LINE_AA)
            cv2.circle(img, tip, max(1, int(3 * s)), WHITE, -1, cv2.LINE_AA)

        # metallic saucer hull (stacked ellipses fake a gradient)
        E((cx, cy + 20 * s), 72 * s, 18 * s, tint((40, 45, 42)))
        bands = [((38, 44, 40), 1.00), ((70, 82, 76), 0.95), ((110, 128, 118), 0.87),
                 ((158, 178, 166), 0.76), ((205, 225, 212), 0.60)]
        for i, (col, f) in enumerate(bands):
            E((cx, cy + (10 - i * 2.5) * s), 118 * s * f, 31 * s * f, tint(col))
        E((cx, cy + 8 * s), 118 * s, 31 * s, (20, 25, 22), max(2, int(3 * s)))
        cv2.ellipse(img, ip(cx, cy + 8 * s), (int(100 * s), int(24 * s)), 0, 200, 250, (240, 255, 245), max(1, int(2 * s)), cv2.LINE_AA)

        # alien pilot inside the dome
        if not dying:
            E((cx, cy - 14 * s), 27 * s, 31 * s, (40, 120, 50))
            E((cx, cy - 15 * s), 25 * s, 29 * s, tint((85, 215, 100)))
            E((cx - 8 * s, cy - 30 * s), 8 * s, 5 * s, (190, 255, 200))
            look = clamp((self.sx - cx) / 250.0, -1.0, 1.0) * 3.5 * s
            for side in (-1, 1):
                ex, ey = cx + side * 13 * s, cy - 14 * s
                eye = np.array([(ex - side * 9 * s, ey - 7 * s), (ex + side * 11 * s, ey - 1 * s),
                                (ex + side * 6 * s, ey + 9 * s), (ex - side * 6 * s, ey + 5 * s)], np.int32)
                cv2.fillPoly(img, [eye], (25, 10, 30), cv2.LINE_AA)
                cv2.circle(glow, ip(ex + look, ey + 1 * s), int(8 * s), scale_col((255, 60, 220), 0.5 + 0.5 * pulse), -1, cv2.LINE_AA)
                cv2.circle(img, ip(ex + look, ey + 1 * s), max(2, int(3.2 * s)), (255, 90, 230), -1, cv2.LINE_AA)
                cv2.circle(img, ip(ex + look - 1 * s, ey - 1 * s), max(1, int(1.3 * s)), WHITE, -1, cv2.LINE_AA)
            cv2.ellipse(img, ip(cx, cy + 2 * s), (int(7 * s), int(3 * s)), 0, 0, 180, (20, 50, 25), max(1, int(2 * s)), cv2.LINE_AA)

        # glass dome
        t = np.linspace(math.pi, 2 * math.pi, 28)
        dome = np.array([(cx + math.cos(a) * 56 * s, cy - 4 * s + math.sin(a) * 52 * s) for a in t], np.int32)
        fill_poly_alpha(img, dome, (240, 225, 140), 0.28)
        cv2.polylines(img, [dome], False, (255, 245, 200), max(1, int(2 * s)), cv2.LINE_AA)
        cv2.ellipse(img, ip(cx - 22 * s, cy - 34 * s), (int(14 * s), int(7 * s)), -35, 0, 360, (255, 255, 255), -1, cv2.LINE_AA)

        if dying:
            return

        # spinning rim lights
        palette = [(0, 255, 255), (255, 90, 230), (90, 255, 130)]
        for i in range(12):
            a = now * 1.6 + i * 6.2832 / 12
            if math.sin(a) < -0.25:
                continue
            lx, ly = cx + math.cos(a) * 104 * s, cy + 10 * s + math.sin(a) * 23 * s
            col = palette[(i + int(now * 4)) % 3]
            cv2.circle(glow, ip(lx, ly), max(3, int(8 * s)), col, -1, cv2.LINE_AA)
            cv2.circle(img, ip(lx, ly), max(2, int(3.5 * s)), mix_white(col, 0.7), -1, cv2.LINE_AA)

        # orbiting energy ring
        spin = (now * 140) % 360
        E((cx, cy + 10 * s), 128 * s, 35 * s, (255, 120, 220), max(2, int(3 * s)), spin, spin + 90, glow)
        E((cx, cy + 10 * s), 128 * s, 35 * s, (120, 255, 200), max(2, int(3 * s)), spin + 180, spin + 270, glow)

        # crackling sparks on the hull
        if random.random() < 0.3:
            a0, a1 = random.uniform(0, math.pi), random.uniform(0, math.pi)
            p0 = (cx + math.cos(a0) * 100 * s, cy + 10 * s + math.sin(a0) * 22 * s)
            p1 = (cx + math.cos(a1) * 100 * s, cy + 10 * s + math.sin(a1) * 22 * s)
            arc = jag(p0[0], p0[1], p1[0], p1[1], 5, 8 * s)
            cv2.polylines(glow, [arc], False, (255, 200, 120), max(2, int(4 * s)), cv2.LINE_AA)
            cv2.polylines(img, [arc], False, WHITE, 1, cv2.LINE_AA)

        # glowing health bar
        bar_w, bar_h = 160 * u, 10 * u
        x0, y0 = cx - bar_w / 2, cy - 98 * u
        max_hp = max(1, int(getattr(b, "max_hp", BOSS_HP)))
        seg = bar_w / max_hp
        for i in range(max_hp):
            bx = x0 + i * seg
            alive = i < b.hp
            col = (90, 90, 255) if alive else (60, 60, 60)
            if alive:
                cv2.rectangle(glow, ip(bx + 1, y0 - 2), ip(bx + seg - 2, y0 + bar_h + 2), (60, 60, 200), -1)
            cv2.rectangle(img, ip(bx + 1, y0), ip(bx + seg - 2, y0 + bar_h), col, -1)
            cv2.rectangle(img, ip(bx + 1, y0), ip(bx + seg - 2, y0 + bar_h), WHITE, 1)
        put_text(img, "ALIEN  (MAGIC ONLY)", int(cx), int(y0 - 8 * u), 0.42 * u, MINT, 1, "center")

    #TODO:Show warning markers for the boss's upcoming attacks.
    def draw_warnings(self, img, now):
        u, b = self.u, self.boss
        if b is None or b.dying >= 0:
            return
        gy = self.ground.top
        for warn in b.warns:
            f = (self.gt - warn.t0) / warn.dur
            pulse = 0.5 + 0.5 * math.sin(now * (12 + 20 * f))
            for i in range(14):
                y0 = b.cy + 50 * u + i * (gy - b.cy - 50 * u) / 14
                cv2.line(img, ip(warn.x, y0), ip(warn.x, y0 + 8 * u), (60, 200, 255), 1, cv2.LINE_AA)
            R = 46 * u
            fill_poly_alpha(img, ellipse_points(warn.x, gy, R, R * 0.35, 30), (40, 220, 255), 0.15 + 0.3 * pulse * f)
            cv2.ellipse(img, ip(warn.x, gy), (int(R), int(R * 0.35)), 0, 0, 360, (40, 200, 255), 2, cv2.LINE_AA)
            tri = np.array([(warn.x, gy - 52 * u), (warn.x - 13 * u, gy - 27 * u), (warn.x + 13 * u, gy - 27 * u)], np.int32)
            cv2.fillPoly(img, [tri], (0, int(180 + 70 * pulse), 255), cv2.LINE_AA)
            cv2.polylines(img, [tri], True, (0, 0, 140), 2, cv2.LINE_AA)
            put_text(img, "!", int(warn.x), int(gy - 31 * u), 0.5 * u, (0, 0, 120), 2, "center", outline=False)

    #TODO:Draw the hand cursors and highlight when both hands are pinching.
    def draw_cursors(self, frame, hs):
        u = self.u
        names = HandTracker.NAMES
        for n, p in hs.pointers.items():
            c = ip(float(p[0]), float(p[1]))
            if hs.pinches.get(n):
                cv2.circle(frame, c, int(16 * u), (0, 0, 0), -1, cv2.LINE_AA)
                cv2.circle(frame, c, int(12 * u), MINT, 2, cv2.LINE_AA)
            else:
                cv2.circle(frame, c, int(10 * u), CYAN, 2, cv2.LINE_AA)
            put_text(frame, "L" if n == "LEFT" else "R", c[0], c[1] - int(24 * u), 0.5 * u, WHITE, 1, "center")

    #TODO:Draw the game interface, including countdown, messages, banners, and pause screen.
    def draw_ui(self, frame, now):
        u, w, h = self.u, self.w, self.h
        if self.state == "READY":
            self.draw_ready(frame, now)
        elif self.state != "GAME_OVER":
            self.draw_hud(frame, now)
        if self.state == "COUNTDOWN":
            el = now - self.cd_t0
            put_text(frame, "GET READY!", w // 2, int(h * 0.30), 1.0 * u, (0, 255, 120), 3, "center")
            if el < COUNTDOWN_SECONDS:
                n = COUNTDOWN_SECONDS - int(el)
                frac = el - int(el)
                put_text(frame, str(n), w // 2, h // 2 + int(90 * u), (7.0 - 1.6 * frac) * u, GOLD, int(12 * u), "center")
            else:
                put_text(frame, "GO!", w // 2, h // 2 + int(80 * u), 5 * u, (0, 255, 120), int(10 * u), "center")
        elif self.state == "PLAYING" and not self.face_ok:
            put_text(frame, "SHOW YOUR FACE TO THE CAMERA", w // 2, h // 2, 1.1 * u, RED, 3, "center")
        elif self.state == "GAME_OVER":
            self.draw_game_over(frame, now)
        for b in self.banners:
            k = ease_back(b.age / 0.2)
            put_text(frame, b.text, w // 2, int(h * 0.36) + int(b.slot * 52 * u), b.scale * u * (0.5 + 0.5 * k), b.color,
                     3 if b.scale > 1.1 else 2, "center")
        for f in self.floats:
            put_text(frame, f.text, f.x, f.y, 0.7 * u, f.color, 2, "center")
        if self.challenge is not None:
            x0, y0 = int(w * 0.25), int(self.top_h + 48 * u)
            x1, y1 = int(w * 0.75), int(y0 + (92 + len(self.challenge_required) * 28) * u)
            draw_panel(frame, x0, y0, x1, y1, 0.72)
            magic = self.challenge_kind != "recovery"
            title = ("SCAN TO CAST " + ELEMS[self.challenge_power][0] + " POWER") if magic else "RECOVERY INGREDIENTS"
            put_text(frame, title, w // 2, y0 + int(28 * u), 0.62 * u, ELEMS[self.challenge_power][1] if magic else (255, 120, 210), 2, "center")
            for i, ingredient in enumerate(self.challenge_required):
                done = ingredient in self.challenge_got
                col = MINT if done else WHITE
                row_y = y0 + int((60 + i * 28) * u)
                label = ("DONE: " if done else "SCAN: ") + ingredient.upper()
                put_text(frame, label, w // 2, row_y, 0.5 * u, col, 2, "center")
                if magic:
                    self.draw_pu(frame, None, INGREDIENT_POWER[ingredient], x0 + int(40 * u), row_y - int(6 * u), 9 * u)
                if done:
                    cx0 = x1 - int(40 * u)
                    cv2.line(frame, (cx0 - int(8 * u), row_y - int(6 * u)), (cx0 - int(2 * u), row_y), MINT, max(2, int(3 * u)), cv2.LINE_AA)
                    cv2.line(frame, (cx0 - int(2 * u), row_y), (cx0 + int(10 * u), row_y - int(14 * u)), MINT, max(2, int(3 * u)), cv2.LINE_AA)
            remaining = max(0.0, self.challenge_timer)
            frac = clamp(remaining / (RECOVERY_TIME if not magic else COMBO_TIME), 0.0, 1.0)
            bar_y = y1 - int(24 * u)
            cv2.rectangle(frame, (x0 + int(20 * u), bar_y), (x1 - int(20 * u), bar_y + int(8 * u)), (60, 60, 60), -1)
            cv2.rectangle(frame, (x0 + int(20 * u), bar_y), (x0 + int(20 * u) + int((x1 - x0 - 40 * u) * frac), bar_y + int(8 * u)),
                          (0, 220, 90) if frac > 0.5 else (0, 200, 255) if frac > 0.25 else (60, 60, 255), -1)
            put_text(frame, f"TIME LEFT: {remaining:04.1f}s  |  SHOW QR CARD TO CAMERA (or keys 1-6)", w // 2, y1 - int(6 * u), 0.4 * u, (0, 230, 255), 1, "center")
        elif self.paralyzed and self.state == "PLAYING":
            put_text(frame, "PARALYZED BY ALIEN - SCAN INGREDIENT TO RECOVER", w // 2, int(h * 0.25), 0.62 * u, RED, 2, "center")
        if self.challenge_message and self.gt < self.challenge_message_until:
            put_text(frame, self.challenge_message, w // 2, int(h * 0.82), 0.55 * u, MINT, 2, "center")
        if self.paralyzed and self.state == "PLAYING":
            # visible electric/purple paralysis bands around the slime
            sy = int(self.slime_base_y() - 25 * u)
            for j in range(3):
                yy = sy - int((j - 1) * 18 * u)
                cv2.ellipse(frame, ip(self.sx, yy), (int(42 * u), int(18 * u)), 0, 0, 360, (255, 70, 190), max(2, int(3 * u)), cv2.LINE_AA)
        if self.paused:
            draw_panel(frame, 0, self.top_h, w, h, 0.55)
            put_text(frame, "PAUSED", w // 2, h // 2, 2.2 * u, GOLD, 5, "center")
            put_text(frame, "press P to resume", w // 2, h // 2 + int(50 * u), 0.8 * u, WHITE, 2, "center")

    #TODO:Draw the starting screen and explain the basic controls.
    def draw_ready(self, frame, now):
        u, w, h = self.u, self.w, self.h
        draw_panel(frame, 0, 0, w, int(220 * u), 0.55)
        put_text(frame, "SLIME ELEMENTAL WAND", w // 2, int(84 * u), 1.9 * u, (120, 255, 150), 5, "center")
        put_text(frame, "SCAN INGREDIENTS - CAST POWER", w // 2, int(130 * u), 1.1 * u, PINK, 3, "center")
        pulse = 0.5 + 0.5 * math.sin(now * 4)
        put_text(frame, "SCAN YOUR PLAYER CARD TO START!", w // 2, int(188 * u), 1.2 * u, (0, int(190 + 65 * pulse), 255), 3, "center")
        cy = int(h * 0.36)
        if self.id_message and now < self.id_message_until:
            put_text(frame, self.id_message, w // 2, cy, 0.8 * u, MINT, 2, "center")
        else:
            put_text(frame, "Hold your player card QR in front of the camera", w // 2, cy, 0.7 * u, (0, 200, 255), 2, "center")
        by = int(h * 0.44)
        draw_panel(frame, int(w * 0.05), by, int(w * 0.95), by + int(250 * u), 0.55)
        lines = ["Scan your PLAYER CARD to start the game (and again to play after GAME OVER).",
                 "Move the slime by turning or tilting your head. Pinch to shoot stones and bombs.",
                 "Destroy stones and bombs in the air with one hit, or they will break gaps in the ground.",
                 "Avoid falling into the gaps!",
                 "Destroy 6 stones or bombs, then SCAN the shown cards: FIRE, ICE, LIGHTNING or SHOCKWAVE.",
                 "The Alien Boss can ONLY be hurt by magic: fire and ice become balls that fly at it!",
                 "You have 3 lives."]
        for i, t in enumerate(lines):
            put_text(frame, t, w // 2, by + int((30 + i * 31) * u), 0.43 * u, (235, 235, 235), 1, "center")

    #TODO:Display the player's score, lives, active element, survival time, and attack cooldowns.
    def draw_hud(self, frame, now):
        u, w = self.u, self.w
        draw_panel(frame, 0, 0, w, self.top_h, 0.5)
        y1 = int(28 * u)
        put_text(frame, f"POINTS: {int(self.score)}", int(12 * u), y1, 0.58 * u, WHITE, 2)
        for i in range(START_LIVES):
            draw_heart(frame, int(190 * u + i * 30 * u), int(y1 - 9 * u), 14 * u, RED if i < self.lives else (70, 70, 70))
        if self.paralyzed:
            power_text, pcol = "POWER: PARALYZED", (255, 80, 190)
        elif self.challenge is not None:
            power_text, pcol = "POWER: SCAN THE CARDS!", GOLD
        elif self.kill_count >= KILLS_FOR_POWER:
            power_text, pcol = "POWER READY!", GOLD
        else:
            power_text, pcol = f"POWER: {self.kill_count}/{KILLS_FOR_POWER} DESTROYED", MINT
        put_text(frame, power_text, int(330 * u), y1, 0.5 * u, pcol, 1)
        active_text, col = "ACTIVE: none", (170, 170, 170)
        if self.balls:
            bk = self.balls[0].kind
            active_text, col = ("ACTIVE: FIREBALL" if bk == "fire" else "ACTIVE: ICE BALL"), ELEMS[bk][1]
        elif self.breath is not None:
            active_text, col = f"ACTIVE: {ELEMS[self.breath.kind][0]} BREATH", ELEMS[self.breath.kind][1]
        elif self.bolt is not None or self.boosting():
            active_text, col = f"ACTIVE: LIGHTNING {max(0.0, self.boost_until - self.gt):.1f}s", ELEMS["lightning"][1]
        put_text(frame, active_text, int(540 * u), y1, 0.5 * u, col, 1)
        gr = self.ground
        put_text(frame, f"GROUND {int(gr.width_frac() * 100)}%", int(800 * u), y1, 0.5 * u,
                 (120, 190, 255) if gr.width_frac() > 0.5 else RED, 1)
        minutes, seconds = divmod(int(self.survival_t), 60)
        put_text(frame, f"SURVIVAL {minutes:02d}:{seconds:02d}", w - int(12 * u), y1, 0.5 * u, MINT, 1, "right")
        y2 = self.top_h + int(22 * u)
        put_text(frame, f"PLAYER: {self.player_id or '--'}", w // 2, y2, 0.55 * u, MINT, 1, "center")
        if self.bolt is not None and self.bolt.end_t is None:
            left = LIGHTNING_BOUNCES - self.bolt.hits
            put_text(frame, f"BOUNCES LEFT: {left}/{LIGHTNING_BOUNCES}", int(12 * u), y2, 0.6 * u, ELEMS["lightning"][1], 2)
        self.draw_hand_cooldowns(frame, y2)
        self.draw_power_meter(frame)

    #TODO:Display cooldown bars for the left and right hand attacks.
    def draw_hand_cooldowns(self, frame, y):
        u = self.u
        x = int(12 * u)
        if self.bolt is not None and self.bolt.end_t is None:
            y += int(26 * u)
        for n in HandTracker.NAMES:
            frac = clamp((self.gt - self.hand_cooldown[n]) / ATTACK_COOLDOWN, 0.0, 1.0)
            label = "L STONE" if n == "LEFT" else "R BOMB"
            put_text(frame, label, x, y, 0.45 * u, WHITE, 1)
            bar_x, bar_w = x + int(90 * u), int(70 * u)
            cv2.rectangle(frame, (bar_x, y - int(10 * u)), (bar_x + bar_w, y), (60, 60, 60), -1)
            cv2.rectangle(frame, (bar_x, y - int(10 * u)), (bar_x + int(bar_w * frac), y), (0, 255, 120) if frac >= 1 else GOLD, -1)
            y += int(22 * u)

    #TODO:Show how many obstacles were destroyed toward the next scan power (ring fills up to 6).
    def draw_power_meter(self, frame):
        u, w = self.u, self.w
        ready = self.kill_count >= KILLS_FOR_POWER
        frac = self.kill_count / KILLS_FOR_POWER
        c = (w - int(30 * u), self.top_h + int(30 * u))
        col = GOLD if ready else (0, 255, 120) if frac >= 0.5 else (200, 200, 200)
        draw_progress_ring(frame, c, int(14 * u), frac, col, max(2, int(4 * u)))
        put_text(frame, "SCAN POWER", c[0] - int(24 * u), c[1] - int(4 * u), 0.4 * u, WHITE, 1, "right")
        put_text(frame, "READY!" if ready else f"{self.kill_count}/{KILLS_FOR_POWER} DESTROYED", c[0] - int(24 * u), c[1] + int(12 * u),
                 0.45 * u, col, 1, "right")

    #TODO:Draw the game-over screen with player ID, survival time and replay instructions.
    def draw_game_over(self, frame, now):
        u, w, h = self.u, self.w, self.h
        k = ease_out((now - self.over_t0 - 0.4) / 0.6)
        if k <= 0:
            return
        draw_panel(frame, 0, self.top_h, w, h, 0.5 * k)
        y = int(h * 0.22)
        put_text(frame, "GAME OVER", w // 2, y, 2.2 * u, (120, 120, 255), 5, "center")
        put_text(frame, f"PLAYER: {self.player_id or '--'}", w // 2, y + int(60 * u), 1.0 * u, MINT, 3, "center")
        m, s = divmod(int(self.survival_t), 60)
        put_text(frame, f"TIME: {m:02d}:{s:02d}", w // 2, y + int(115 * u), 1.2 * u, GOLD, 3, "center")
        if now - self.over_t0 > 1.2:
            pulse = 0.5 + 0.5 * math.sin(now * 4)
            put_text(frame, "SCAN YOUR PLAYER CARD TO PLAY AGAIN", w // 2, int(h * 0.55), 1.0 * u, (0, int(190 + 65 * pulse), 255), 3, "center")
            if self.id_message and now < self.id_message_until:
                put_text(frame, self.id_message, w // 2, int(h * 0.62), 0.7 * u, MINT, 2, "center")
            by = int(h * 0.68)
            draw_panel(frame, int(w * 0.15), by, int(w * 0.85), by + int(110 * u), 0.6)
            for i, t in enumerate(["1. Remove the card from the camera, then show your PLAYER CARD QR again.",
                                   "2. The game restarts with a 3-2-1 countdown.",
                                   "3. Your player ID stays on screen while you play."]):
                put_text(frame, t, w // 2, by + int((30 + i * 30) * u), 0.5 * u, (235, 235, 235), 1, "center")

    #TODO:Show hand pinch states, mouth status, face direction, and FPS for debugging.
    def draw_status_line(self, frame, hs, geom, fps):
        u, w, h = self.u, self.w, self.h
        yaw = f"{geom.yaw:+.2f}" if geom is not None else "--"
        left_r = f"{hs.ratios['LEFT']:.2f}" if "LEFT" in hs.ratios else "--"
        right_r = f"{hs.ratios['RIGHT']:.2f}" if "RIGHT" in hs.ratios else "--"
        put_text(frame, f"LEFT PINCH->STONE {int(bool(hs.pinches.get('LEFT')))}  RIGHT PINCH->BOMB {int(bool(hs.pinches.get('RIGHT')))}  "
                 f"L r={left_r} R r={right_r}  FPS {fps:4.1f}  MOUTH {'OPEN' if self.mouth_open else 'shut'} "
                 f"r={self.mouth_ratio:.2f}/{MOUTH_ON:.2f}  YAW {yaw}",
                 int(10 * u), h - int(6 * u), 0.4 * u, (255, 255, 0), 1)
        put_text(frame, "[N] test scan [P] pause [H] hand [G] mesh [Q] quit", w - int(10 * u), h - int(6 * u), 0.38 * u, (230, 230, 230), 1, "right")


#TODO:Open the webcam and set its resolution and buffer size.
def open_camera():
    if isinstance(CAM_SOURCE, int):
        cap = cv2.VideoCapture(CAM_SOURCE, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(CAM_SOURCE)
        if not cap.isOpened():
            cap = cv2.VideoCapture(CAM_SOURCE)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    else:
        cap = cv2.VideoCapture(CAM_SOURCE)
    return cap if cap.isOpened() else None


#TODO:Run the main game loop, process camera frames, track hands and face, and handle keyboard input.
def main():
    cap = open_camera()
    if cap is None:
        print("Could not open the webcam. Check CAM_SOURCE, that no other app is using the camera,")
        print("and that camera permission is allowed for your terminal / Python.")
        sys.exit(1)
    ok, frame = cap.read()
    if not ok:
        print("Camera opened but returned no frames.")
        cap.release()
        sys.exit(1)
    h, w = frame.shape[:2]
    proc_w = PROC_W
    proc_h = int(round(h * proc_w / w))

    hand_tracker, face_tracker = HandTracker(), FaceTracker()
    game = Game(w, h)
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    fps, prev, frame_count, bad_reads = 0.0, time.monotonic(), 0, 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                bad_reads += 1
                if bad_reads > 30:
                    print("Lost the camera feed.")
                    break
                continue
            bad_reads = 0
            frame = cv2.flip(frame, 1)
            if frame.shape[1] != w or frame.shape[0] != h:
                frame = cv2.resize(frame, (w, h))
            now = time.monotonic()
            dt = min(now - prev, 0.05)
            prev = now
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / max(dt, 1e-3))

            #TODO:Resize the frame and convert it to RGB for hand and face tracking.
            small = cv2.resize(frame, (proc_w, proc_h), interpolation=cv2.INTER_AREA)
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            try:
                hand_state = hand_tracker.process(rgb, w, h, now)
            except Exception:
                hand_state = HandState()
            try:
                face_pts = face_tracker.process(rgb, w, h, now)
            except Exception:
                face_pts = None

            #TODO:Update the game using the tracking results and display the output frame.
            try:
                out = game.step(frame, hand_state, face_pts, face_tracker.raw, now, dt, fps)
            except Exception as err:
                print("frame error:", repr(err))
                out = frame
            cv2.imshow(WINDOW_NAME, out)

            if frame_count == 5:
                force_window_focus(WINDOW_NAME)
            frame_count += 1

            #TODO:Read keyboard input and stop the game when Q or Escape is pressed.
            key = cv2.waitKey(1) & 0xFF
            ch = chr(key).lower() if key != 255 else ""
            if ch == "q" or key == 27:
                break
            if key != 255:
                game.on_key(ch, key, time.monotonic())

            #TODO:Stop the loop if the game window is closed.
            try:
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                break
    except KeyboardInterrupt:
        pass
    finally:
        #TODO:Release the webcam, close trackers, and destroy all OpenCV windows.
        cap.release()
        hand_tracker.close()
        face_tracker.close()
        cv2.destroyAllWindows()


#TODO:Start the game when this Python file is run directly.
if __name__ == "__main__":
    main()