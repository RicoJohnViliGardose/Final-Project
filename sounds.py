"""Generated sound effects + looping background music for SLIME ELEMENTAL WAND.
No audio files needed. Install:  pip install pygame
If pygame is missing, every call silently does nothing and the game still runs."""
import numpy as np

try:
    import pygame
except ImportError:
    pygame = None

SR = 22050


def _f(midi):
    return 440.0 * 2 ** ((midi - 69) / 12.0)


def _t(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def _env(n, attack=0.004, release=0.1):
    e = np.ones(n, np.float32)
    a = min(n, max(1, int(attack * SR)))
    r = min(n, max(1, int(release * SR)))
    e[:a] = np.linspace(0, 1, a)
    e[n - r:] *= np.linspace(1, 0, r)
    return e


def _wave(ph, kind):
    if kind == "square":
        return np.sign(np.sin(ph)) * 0.6
    if kind == "saw":
        return (2 * ((ph / (2 * np.pi)) % 1.0) - 1) * 0.6
    if kind == "tri":
        return (2 / np.pi) * np.arcsin(np.sin(ph))
    return np.sin(ph)


def tone(freq, dur, kind="sine", vol=0.5, release=0.1, vibrato=0.0):
    t = _t(dur)
    ph = 2 * np.pi * freq * t
    if vibrato:
        ph = ph + vibrato * np.sin(2 * np.pi * 6 * t)
    return (_wave(ph, kind) * vol * _env(len(t), 0.004, release)).astype(np.float32)


def sweep(f0, f1, dur, kind="sine", vol=0.5, release=0.1):
    t = _t(dur)
    f = f0 + (f1 - f0) * (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (_wave(ph, kind) * vol * _env(len(t), 0.004, release)).astype(np.float32)


def noise(dur, vol=0.5, smooth=1, release=0.15):
    n = int(dur * SR)
    x = np.random.uniform(-1, 1, n).astype(np.float32)
    if smooth > 1:
        x = np.convolve(x, np.ones(smooth, np.float32) / smooth, mode="same") * min(3.0, smooth ** 0.5)
    return (x * vol * _env(n, 0.003, release)).astype(np.float32)


def mix(parts, length=None):
    """parts = [(offset_seconds, array), ...]"""
    total = max(int(o * SR) + len(a) for o, a in parts)
    if length is not None:
        total = int(length * SR)
    out = np.zeros(total, np.float32)
    for o, a in parts:
        s = int(o * SR)
        if s >= total:
            continue
        e = min(total, s + len(a))
        out[s:e] += a[:e - s]
    return out


def arp(notes, gap, dur, kind="square", vol=0.25, release=0.12):
    return mix([(i * gap, tone(n, dur, kind, vol, release)) for i, n in enumerate(notes)])


def _music():
    bpm = 128
    step = 60.0 / bpm / 2
    chords = [[57, 60, 64], [53, 57, 60], [60, 64, 67], [55, 59, 62]]   # Am F C G
    pattern = [0, 1, 2, 1, 0, 1, 2, 1]
    parts = []
    for ci, ch in enumerate(chords):
        for k in range(8):
            t0 = (ci * 8 + k) * step
            parts.append((t0, tone(_f(ch[pattern[k]] + 12), step * 0.9, "square", 0.09, 0.05)))
            if k % 2 == 0:
                parts.append((t0, tone(_f(ch[0] - 24), step * 1.8, "tri", 0.30, 0.08)))
            parts.append((t0 + step * 0.5, noise(0.03, 0.07, 1, 0.02)))
            if k in (0, 3, 6):
                parts.append((t0, tone(_f(ch[(k // 3) % 3] + 24), step * 1.5, "sine", 0.08, 0.1)))
    m = mix(parts, length=32 * step)
    return m / (np.abs(m).max() + 1e-6) * 0.8


class SoundFX:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.music = None
        self.music_ch = None
        self._mv = -1.0
        if pygame is None:
            print("Sound disabled. Install it with:  pip install pygame")
            return
        try:
            pygame.mixer.init(SR, -16, 2, 512, allowedchanges=0)
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(1)                 # channel 0 is only for the music
            self._build()
            self.ok = True
        except Exception as err:
            print("Sound disabled:", err)

    @staticmethod
    def _snd(mono, vol=1.0):
        mono = np.clip(mono, -1.0, 1.0)
        pcm = (mono * 32767 * vol).astype(np.int16)
        return pygame.mixer.Sound(buffer=np.column_stack((pcm, pcm)).tobytes())

    def _build(self):
        S = {}
        S["cast"] = mix([(0, sweep(700, 1500, 0.14, "sine", 0.35)), (0.04, tone(1800, 0.08, "sine", 0.15))])
        S["stone"] = mix([(0, noise(0.22, 0.6, 6, 0.2)), (0, sweep(180, 70, 0.2, "sine", 0.5))])
        S["pop"] = mix([(0, sweep(600, 120, 0.25, "square", 0.3, 0.2)), (0, noise(0.2, 0.5, 3))])
        S["explosion"] = mix([(0, noise(0.6, 0.8, 12, 0.5)), (0, sweep(140, 35, 0.55, "sine", 0.8, 0.4))])
        S["hurt"] = mix([(0, sweep(420, 110, 0.3, "square", 0.35, 0.15)), (0, noise(0.1, 0.3, 2))])
        S["death"] = mix([(0, sweep(520, 45, 1.0, "saw", 0.4, 0.5)), (0, noise(0.8, 0.3, 20, 0.6))])
        S["fall"] = sweep(700, 80, 0.8, "sine", 0.4, 0.3)
        S["crack"] = mix([(0, noise(0.18, 0.5, 4, 0.15)), (0, sweep(120, 60, 0.15, "sine", 0.5))])
        S["fire"] = mix([(0, noise(0.7, 0.7, 8, 0.5)), (0, sweep(200, 500, 0.6, "saw", 0.12, 0.4))])
        S["ice"] = arp([1568, 2093, 2637, 3136], 0.05, 0.3, "sine", 0.25, 0.25)
        S["lightning"] = mix([(0, noise(0.5, 0.6, 1, 0.4)), (0, sweep(2200, 200, 0.35, "saw", 0.3, 0.2))])
        S["shockwave"] = mix([(0, sweep(60, 200, 0.2, "sine", 0.8, 0.1)), (0.18, sweep(200, 50, 0.45, "sine", 0.7, 0.35)),
                              (0.1, noise(0.4, 0.4, 10, 0.3))])
        S["scan_ok"] = mix([(0, tone(880, 0.1, "square", 0.25)), (0.1, tone(1320, 0.18, "square", 0.25))])
        S["scan_bad"] = sweep(220, 110, 0.3, "saw", 0.35, 0.15)
        S["power_ready"] = arp([523, 659, 784, 1047], 0.08, 0.2, "square", 0.22)
        S["start"] = arp([392, 523, 659, 784, 1047], 0.07, 0.2, "square", 0.25)
        S["beep"] = tone(660, 0.15, "square", 0.3)
        S["go"] = tone(1320, 0.45, "square", 0.35, 0.3)
        S["gameover"] = arp([392, 330, 262, 196], 0.25, 0.3, "tri", 0.4, 0.2)
        S["boss_appear"] = mix([(0, sweep(120, 60, 1.0, "saw", 0.4, 0.4)), (0, tone(90, 1.0, "square", 0.2, 0.4, 4.0))])
        S["boss_hit"] = mix([(0, noise(0.2, 0.5, 3)), (0, sweep(900, 300, 0.2, "square", 0.3, 0.1))])
        S["boss_dead"] = mix([(0, noise(1.4, 0.8, 14, 1.0)), (0, sweep(200, 30, 1.3, "saw", 0.5, 0.9))])
        S["zap"] = mix([(0, noise(0.25, 0.6, 1, 0.2)), (0, sweep(2500, 300, 0.2, "saw", 0.25, 0.1))])
        S["paralyzed"] = mix([(0, tone(70, 0.5, "saw", 0.35, 0.2)), (0, sweep(1200, 300, 0.4, "square", 0.2, 0.2))])
        S["cured"] = arp([523, 659, 784, 1047, 1319], 0.07, 0.2, "sine", 0.3, 0.2)
        self.sounds = {k: self._snd(v, 0.8) for k, v in S.items()}
        self.music = self._snd(_music(), 1.0)

    def play(self, name):
        if not self.ok:
            return
        try:
            s = self.sounds.get(name)
            if s is not None:
                s.play()
        except Exception:
            pass

    def start_music(self):
        if not self.ok:
            return
        try:
            self.music_ch = pygame.mixer.Channel(0)
            self.music_ch.play(self.music, loops=-1)
            self.music_ch.set_volume(0.25)
        except Exception:
            self.music_ch = None

    def set_music(self, vol):
        if self.music_ch is not None and abs(vol - self._mv) > 0.005:
            self._mv = vol
            try:
                self.music_ch.set_volume(vol)
            except Exception:
                pass