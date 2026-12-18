import pygame
import random
import math
import sys
import struct
import array as _array

# ---------------------------
# ตั้งค่าเสียงก่อนเริ่ม pygame
# pre_init กำหนด: sample rate 44100 Hz, 16-bit signed, mono, buffer 512 samples
# ต้องเรียกก่อน pygame.init() เพื่อให้ mixer ใช้ค่าที่กำหนดได้ถูกต้อง
# ---------------------------
pygame.mixer.pre_init(44100, -16, 1, 512)
pygame.init()

pygame.display.set_caption("Trash Catcher")  # ชื่อที่แสดงบน title bar ของหน้าต่าง

# ---------------------------
# ระบบสร้างเสียงด้วย Python ล้วน (ไม่ต้องใช้ numpy)
# แปลงลิสต์ตัวเลข float (-1.0 ถึง 1.0) ให้เป็น pygame.Sound
# ---------------------------
def _make_sound(samples):
    # แปลงค่า float แต่ละตัวเป็น 16-bit signed integer (ช่วง -32767 ถึง 32767)
    # แล้วแปลงเป็น bytes เพื่อส่งให้ pygame.mixer.Sound อ่าน
    data = _array.array('h', [max(-32767, min(32767, int(s * 32767))) for s in samples])
    return pygame.mixer.Sound(buffer=data.tobytes())

SR = 44100  # อัตราตัวอย่างเสียง (samples per second) มาตรฐาน CD quality

def _env(i, n, attack=0.01, release=0.3):
    """
    Envelope ควบคุมความดังของเสียงตามเวลา (แบบ ADSR อย่างง่าย)
    i      = sample ปัจจุบัน
    n      = จำนวน sample ทั้งหมด
    attack = สัดส่วนเวลาที่เสียงค่อยๆ ดังขึ้น (0.0 - 1.0)
    release= สัดส่วนเวลาที่เสียงค่อยๆ เบาลงตอนท้าย
    คืนค่าตัวคูณ 0.0-1.0 สำหรับ sample นั้น
    """
    a = int(n * attack)    # จำนวน sample ช่วง attack
    r = int(n * release)   # จำนวน sample ช่วง release
    if i < a:              return i / a                  # กำลังดังขึ้น
    elif i > n - r:        return max(0, (n - i) / r)   # กำลังเบาลง
    return 1.0                                           # ดังเต็มที่ (sustain)

def _collect_sound():
    """
    เสียงเก็บขยะทั่วไป: อาร์เปจจิโอ 3 โน้ตขึ้น (C5 E5 G5)
    ให้ความรู้สึกสดชื่น มีฟองอากาศ pop เล็กน้อย
    """
    sr = SR; out = []
    notes = [523, 659, 784]    # ความถี่โน้ต C5, E5, G5 (Hz)
    seg = int(sr * 0.055)      # ความยาวแต่ละโน้ต ~55ms
    for freq in notes:
        for i in range(seg):
            t = i / sr
            e = _env(i, seg, 0.05, 0.4)
            # รวม 3 harmonics: โน้ตหลัก + octave + 5th harmonic
            s = (0.4 * math.sin(2*math.pi*freq*t) +
                 0.12 * math.sin(2*math.pi*freq*2*t) +
                 0.06 * math.sin(2*math.pi*freq*3*t))
            # เพิ่ม "bubble pop": เสียงสูงที่หายไปเร็วมาก (exponential decay)
            bubble = 0.15 * math.sin(2*math.pi*(freq*2)*t) * math.exp(-t*60)
            out.append(s * e + bubble)
    return out

def _rare_sound():
    """
    เสียงเก็บขยะหายาก: อาร์เปจจิโอ 4 โน้ต พร้อม shimmer กระพริบ
    ให้ความรู้สึกพิเศษ แวววาว (E5 G5 B5 E6)
    """
    sr = SR; out = []
    notes = [659, 784, 988, 1319]  # E5, G5, B5, E6 ขึ้นสูงกว่า collect ปกติ
    seg = int(sr * 0.07)           # แต่ละโน้ตยาว ~70ms
    for k, freq in enumerate(notes):
        for i in range(seg):
            t = i / sr
            e = _env(i, seg, 0.03, 0.5)
            # shimmer = vibrato ที่ความถี่ 4x พร้อม FM modulation เล็กน้อย
            shimmer = 0.08 * math.sin(2*math.pi*freq*4*t + math.sin(t*30)*0.5)
            s = (0.38 * math.sin(2*math.pi*freq*t) +
                 0.15 * math.sin(2*math.pi*freq*2*t) + shimmer)
            out.append(s * e)
    # ต่อด้วย "tail sparkle": เสียงสูงค่อยๆ จางหาย เหมือนประกายแสง
    tail_n = int(sr * 0.12)
    for i in range(tail_n):
        t = i / sr
        e = math.exp(-t * 12)   # decay เร็ว
        s = 0.25 * math.sin(2*math.pi*1319*t) * e
        out.append(s)
    return out

def _ouch_sound():
    """
    เสียงโดนปลาปักเป้า: เสียง "zap" ลดระดับลงอย่างรวดเร็ว
    ให้ความรู้สึกเจ็บปวด แบบ retro arcade
    """
    sr = SR; n = int(sr * 0.35); out = []  # ยาว 0.35 วินาที
    for i in range(n):
        t = i / sr
        # ความถี่ลดลงเร็วมาก: 380Hz ลงไปเกือบ 0 ภายในเสี้ยววินาที
        freq = 380 * math.exp(-t * 7)
        e = math.exp(-t * 5)              # envelope หายเร็ว
        raw  = math.sin(2*math.pi*freq*t)               # คลื่นหลัก
        buzz = math.sin(2*math.pi*freq*2.5*t) * 0.3    # เสียง "buzz" กึ่ง square wave
        # "thud": เสียงกระแทกต่ำ 80Hz หายภายใน ~50ms
        thud = 0.4 * math.sin(2*math.pi*80*t) * math.exp(-t*20)
        out.append((0.5 * raw + buzz + thud) * e)
    return out

def _powerup_sound():
    """
    เสียงเก็บ power-up: เพลงแฟนฟาร์ 5 โน้ตขึ้น (คล้าย 1-Up คลาสสิก)
    ให้ความรู้สึกได้รับรางวัลพิเศษ
    """
    sr = SR; out = []
    notes = [330, 392, 494, 659, 880]          # E4 G4 B4 E5 A5
    durs  = [0.07, 0.07, 0.07, 0.07, 0.18]     # โน้ตสุดท้ายยาวกว่าเพื่อเน้น
    for freq, dur in zip(notes, durs):
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            e = _env(i, n, 0.04, 0.3)
            # 3 harmonics ให้เสียงอิ่มขึ้น
            s = (0.35 * math.sin(2*math.pi*freq*t) +
                 0.15 * math.sin(2*math.pi*freq*2*t) +
                 0.08 * math.sin(2*math.pi*freq*3*t))
            out.append(s * e)
    return out

def _gameover_sound():
    """
    เสียง game over: อาร์เปจจิโอลงแบบ chromatic ให้ความรู้สึกหดหู่
    โน้ตสุดท้ายยาวพร้อม sub-octave rumble เพื่อให้ดูดรามาติก
    """
    sr = SR; out = []
    # ลงจาก C5 ไป A3 ผ่าน chromatic scale
    notes = [523, 466, 415, 370, 330, 294, 220]
    durs  = [0.18, 0.15, 0.15, 0.15, 0.15, 0.15, 0.50]
    for freq, dur in zip(notes, durs):
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            e = _env(i, n, 0.02, 0.4)
            s = (0.38 * math.sin(2*math.pi*freq*t) +
                 0.12 * math.sin(2*math.pi*freq*0.5*t))  # sub-octave ให้เสียงหนักขึ้น
            out.append(s * e)
    return out

def _bgm_loop(dur=6.0):
    """
    เพลง BGM วนซ้ำ: groove ใต้น้ำสนุกสนาน
    ประกอบด้วย bass pulse + melody + sparkle ความถี่สูง + hi-hat จำลอง
    Chord progression: Am - F - C - G (tempo ~118 BPM)
    """
    sr = SR; n = int(sr * dur); out = []
    bpm = 118
    beat = 60 / bpm                # ความยาว 1 beat ในวินาที
    # เบสแต่ละ chord (2 beat ต่อ chord): A2, F2, C3, G2
    bass_notes = [110, 87, 131, 98]
    # scale สำหรับ melody (A minor scale ตลอด 2 octave)
    melody_scale = [220, 247, 261, 294, 330, 349, 392, 440]

    for i in range(n):
        t = i / sr
        bar_pos   = (t / beat) % 8          # ตำแหน่งใน loop 8-beat
        chord_idx = int(bar_pos / 2) % 4    # chord เปลี่ยนทุก 2 beat

        # เบส: ใช้ abs(sin) ทำให้ดังเต็มทุก beat (bouncy pulse)
        bass_freq  = bass_notes[chord_idx]
        bass_pulse = 0.5 + 0.5 * abs(math.sin(math.pi * t / beat))
        bass  = 0.22 * math.sin(2*math.pi*bass_freq*t) * bass_pulse
        bass += 0.08 * math.sin(2*math.pi*bass_freq*2*t) * bass_pulse  # octave เบสเสริม

        # melody: สุ่มโน้ตจาก scale ตามเวลา พร้อม vibrato เล็กน้อย
        mel_idx  = int(t * 3.1) % len(melody_scale)
        mel_freq = melody_scale[mel_idx]
        mel_env  = 0.5 + 0.5 * math.sin(2*math.pi*0.5*t)  # ดัง-เบา ช้าๆ
        melody   = 0.10 * math.sin(2*math.pi*mel_freq*t + math.sin(t*2)*0.3) * mel_env

        # sparkle: เสียงสูง 880Hz / 1100Hz กระพริบไม่สม่ำเสมอ เหมือนฟองน้ำ
        sparkle  = 0.05 * math.sin(2*math.pi*880*t)  * (0.5 + 0.5*math.sin(t*7.3))
        sparkle += 0.04 * math.sin(2*math.pi*1100*t) * (0.5 + 0.5*math.sin(t*5.1))

        # hi-hat จำลอง: เสียงสูงมาก 4000Hz ดังสั้นทุก half-beat
        hihat_phase = (t * bpm / 60) % 0.5
        hihat = 0.04 * math.sin(2*math.pi*4000*t) * math.exp(-hihat_phase * 30)

        # รวมทุกชั้นเสียง และ clamp ไม่ให้เกิน 0.9 (ป้องกัน clipping)
        sample = bass + melody + sparkle + hihat
        out.append(max(-0.9, min(0.9, sample)))

    return out

# ---------------------------
# สร้าง Sound objects จากฟังก์ชันสร้างเสียงด้านบน
# เรียกครั้งเดียวตอนเริ่มโปรแกรม เพื่อไม่ต้องสร้างซ้ำระหว่างเล่น
# ---------------------------
SND_COLLECT  = _make_sound(_collect_sound())   # เสียงเก็บขยะปกติ
SND_RARE     = _make_sound(_rare_sound())      # เสียงเก็บขยะหายาก
SND_OUCH     = _make_sound(_ouch_sound())      # เสียงโดนปลาปักเป้า
SND_POWERUP  = _make_sound(_powerup_sound())   # เสียงเก็บ power-up
SND_GAMEOVER = _make_sound(_gameover_sound())  # เสียง game over
SND_BGM      = _make_sound(_bgm_loop(6.0))     # เพลงพื้นหลัง (loop 6 วินาที)

# ---------------------------
# ปรับระดับเสียงแต่ละชนิด (0.0 = เงียบ, 1.0 = เต็ม)
# BGM ต่ำสุดเพื่อไม่บดบัง sound effects
# ---------------------------
SND_COLLECT.set_volume(0.75)
SND_RARE.set_volume(0.90)
SND_OUCH.set_volume(0.85)
SND_POWERUP.set_volume(0.80)
SND_GAMEOVER.set_volume(0.80)
SND_BGM.set_volume(0.45)

# ขนาดหน้าต่างเกม (pixel)
WIDTH, HEIGHT = 900, 650
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock  = pygame.time.Clock()   # ใช้จำกัด FPS ให้สม่ำเสมอ
FPS    = 60                    # เป้าหมาย 60 เฟรมต่อวินาที

# ขนาดโลกเกม (ใหญ่กว่าหน้าต่างมาก นักดำน้ำเดินทางไปข้างหน้าได้เรื่อยๆ)
WORLD_W = 12000   # กว้างมากในแนวนอน เกมดำเนินไปทางขวา
WORLD_H = 2000    # สูงกว่าหน้าจอ ดำน้ำขึ้น-ลงได้

# ---- พาเลทสี ----
OCEAN_DEEP = (8,   18,  35)   # สีน้ำทะเลลึก (เกือบดำ-น้ำเงิน)
OCEAN_MID  = (12,  60, 110)   # สีน้ำทะเลกลางๆ
OCEAN_SURF = (20, 100, 160)   # สีน้ำทะเลตื้น (สว่างกว่า)
SEAFOAM    = (60, 210, 190)   # สีฟองทะเล (เขียว-ฟ้า สดใส)
SAND       = (230, 195, 100)  # สีทราย
DANGER     = (255,  70,  70)  # สีแดง ใช้แสดงอันตราย / ชีวิตที่หมดแล้ว
WHITE      = (255, 255, 255)
YELLOW     = (255, 210,   0)  # สีทอง ใช้กับคะแนน, combo
GREEN      = (  0, 220, 110)  # สีเขียว ใช้กับคะแนนปกติ
BLACK      = (  0,   0,   0)
GRAY       = (140, 140, 140)
ORANGE     = (255, 140,  40)  # สีส้ม ใช้กับ x2 bonus
CORAL_R    = (210,  80,  60)  # สีปะการังแดง
CORAL_P    = (200,  80, 160)  # สีปะการังชมพู

def load_font(size, bold=False):
    """
    โหลดฟ้อนต์น่ารักโดยลองชื่อตามลำดับ
    ถ้าไม่มีฟ้อนต์ไหนเลย ใช้ฟ้อนต์ default ของ pygame แทน
    """
    for name in ["comic sans ms","comicsansms","fredoka one","nunito","quicksand","verdana","trebuchet ms","arial rounded mt bold"]:
        try: return pygame.font.SysFont(name, size, bold=bold)
        except: pass
    return pygame.font.Font(None, size)

# ---- ฟ้อนต์ที่ใช้ในเกม ----
F_TITLE = load_font(56, bold=True)  # หัวข้อใหญ่ (ชื่อเกม, GAME OVER)
F_MED   = load_font(30, bold=True)  # ข้อความกลาง (grade, combo)
F_BODY  = load_font(22)             # ข้อความทั่วไป (คำอธิบาย, stats)
F_SMALL = load_font(17)             # ข้อความเล็ก (label, HUD เสริม)
F_HUD   = load_font(24, bold=True)  # ตัวเลขใน HUD (คะแนน, เวลา)


# ── ฟังก์ชันวาดขยะแต่ละชนิด ─────────────────────────────────────────────────
# ทุกฟังก์ชันรับ: surf=surface ที่วาด, cx/cy=ตำแหน่งกลาง, col=สีหลัก, a=alpha
# ใช้เทคนิค dk (dark color) สำหรับเงา และ hi (highlight) สำหรับแสงสะท้อน

def draw_bottle(surf, cx, cy, col, a=255):
    """วาดขวดน้ำพลาสติก: ลำตัวรีๆ + คอขวด + ไฮไลท์ด้านข้าง"""
    c  = (*col, a)
    dk = (max(0,col[0]-70), max(0,col[1]-70), max(0,col[2]-70), a)   # สีเข้มกว่า 70
    hi = (min(255,col[0]+90), min(255,col[1]+90), min(255,col[2]+90), min(255,a))
    pygame.draw.ellipse(surf,c,(cx-10,cy-20,20,36))         # ลำตัวหลัก
    pygame.draw.rect(surf,c,(cx-6,cy-32,12,14),border_radius=3)   # คอขวด
    pygame.draw.rect(surf,dk,(cx-6,cy-32,12,5),border_radius=3)   # ฝาขวด (เข้มกว่า)
    pygame.draw.ellipse(surf,dk,(cx-10,cy+12,20,8))         # เงาก้นขวด
    pygame.draw.line(surf,hi,(cx-5,cy-16),(cx-5,cy+8),2)    # ไฮไลท์แนวตั้ง
    lbl=F_SMALL.render("WATER",True,(*dk[:3],min(a,160)))
    lbl=pygame.transform.scale(lbl,(24,8))                   # ย่อ label ให้เล็กติดขวด
    surf.blit(lbl,(cx-12,cy-6))

def draw_can(surf, cx, cy, col, a=255):
    """วาดกระป๋องโซดา: ทรงกระบอก + ฝาโค้ง + เส้นไฮไลท์"""
    c=(*col,a); dk=(max(0,col[0]-60),max(0,col[1]-60),max(0,col[2]-60),a)
    hi=(min(255,col[0]+100),min(255,col[1]+100),min(255,col[2]+100),min(255,a))
    pygame.draw.rect(surf,c,(cx-11,cy-20,22,38),border_radius=5)    # ลำตัว
    pygame.draw.ellipse(surf,dk,(cx-11,cy-24,22,10))                # ฝาบน (ให้ดู 3D)
    pygame.draw.ellipse(surf,dk,(cx-11,cy+14,22,10))                # ก้นกระป๋อง (3D)
    pygame.draw.line(surf,hi,(cx-7,cy-16),(cx-7,cy+12),2)           # ไฮไลท์
    pygame.draw.rect(surf,(60,60,60,a),(cx-5,cy-22,10,5),border_radius=2)  # แถบดึงเปิด

def draw_bag(surf, cx, cy, col, a=255):
    """วาดถุงพลาสติก: รูปทรงห้าเหลี่ยม + หูถุงโค้ง"""
    c=(*col,a); dk=(max(0,col[0]-70),max(0,col[1]-60),max(0,col[2]-50),a)
    pts=[(cx,cy-28),(cx+15,cy-12),(cx+13,cy+16),(cx-13,cy+16),(cx-15,cy-12)]
    pygame.draw.polygon(surf,c,pts); pygame.draw.polygon(surf,dk,pts,2)  # ถุง + ขอบ
    pygame.draw.arc(surf,dk,(cx-9,cy-34,18,16),0,math.pi,2)   # หูถุงโค้งด้านบน
    pygame.draw.line(surf,dk,(cx-5,cy-4),(cx+5,cy-4),1)       # เส้นรอยรัด
    pygame.draw.line(surf,dk,(cx,cy-4),(cx,cy+12),1)           # เส้นแนวตั้งกลางถุง
    ts=F_SMALL.render("BAG",True,(*dk[:3],min(a,140)))
    ts=pygame.transform.scale(ts,(24,9)); surf.blit(ts,(cx-12,cy-2))

def draw_foam(surf, cx, cy, col, a=255):
    """วาดแผ่นโฟม: สี่เหลี่ยมมนๆ + เส้นแนวตั้งแสดงรอยบุ๋ม"""
    c=(*col,a); dk=(max(0,col[0]-50),max(0,col[1]-50),max(0,col[2]-50),a)
    pygame.draw.rect(surf,c,(cx-22,cy-12,44,24),border_radius=9)    # ตัวโฟม
    pygame.draw.rect(surf,dk,(cx-22,cy-12,44,24),2,border_radius=9) # ขอบโฟม
    for i in(-10,0,10): pygame.draw.line(surf,dk,(cx+i,cy-8),(cx+i,cy+8),1)  # รอยร่อง
    ts=F_SMALL.render("FOAM",True,(*dk[:3],min(a,150)))
    ts=pygame.transform.scale(ts,(30,9)); surf.blit(ts,(cx-15,cy-5))

def draw_straw(surf, cx, cy, col, a=255):
    """วาดหลอดพลาสติก: แท่งยาวมนๆ + ไฮไลท์ด้านข้าง"""
    c=(*col,a); dk=(max(0,col[0]-70),max(0,col[1]-70),max(0,col[2]-70),a)
    hi=(min(255,col[0]+90),min(255,col[1]+90),min(255,col[2]+90),min(255,a))
    pygame.draw.rect(surf,c,(cx-5,cy-28,10,56),border_radius=5)     # ลำตัวหลอด
    pygame.draw.rect(surf,dk,(cx-5,cy-28,10,56),1,border_radius=5)  # ขอบ
    pygame.draw.line(surf,hi,(cx-2,cy-24),(cx-2,cy+22),2)           # เส้นแสงสะท้อน

def draw_box(surf, cx, cy, col, a=255):
    """วาดกล่องนม: สี่เหลี่ยม + เส้นพับ + patch สีแดง (ฉลาก)"""
    c=(*col,a); dk=(max(0,col[0]-60),max(0,col[1]-60),max(0,col[2]-60),a)
    hi=(min(255,col[0]+70),min(255,col[1]+70),min(255,col[2]+70),min(255,a))
    pygame.draw.rect(surf,c,(cx-13,cy-24,26,42),border_radius=3)    # กล่องหลัก
    pygame.draw.rect(surf,dk,(cx-13,cy-24,26,42),2,border_radius=3) # ขอบ
    pygame.draw.line(surf,dk,(cx,cy-24),(cx,cy+18),1)               # เส้นพับกลาง
    pygame.draw.rect(surf,hi,(cx-11,cy-22,9,10),border_radius=2)    # ส่วนหัวสว่าง
    pygame.draw.rect(surf,(200,60,60,min(a,200)),(cx-10,cy-2,20,8),border_radius=2)  # ฉลากแดง

# ---- ตาราง TRASH_DEFS: กำหนดขยะแต่ละชนิด ----
# fn=ฟังก์ชันวาด, col=สีหลัก, pts=คะแนนพื้นฐาน, name=ชื่อ, rare=ของหายากไหม
# ของหายาก (rare=True) มีกรอบสีทองกระพริบ และให้ 20 pts
TRASH_DEFS = [
    {"fn":draw_bottle,"col":(140,205,245),"pts":10,"name":"Bottle",    "rare":False},
    {"fn":draw_can,   "col":(215,110, 45),"pts":20,"name":"Can",       "rare":True},
    {"fn":draw_bag,   "col":(175,175,235),"pts":10,"name":"Plastic Bag","rare":False},
    {"fn":draw_straw, "col":(245,110,110),"pts":10,"name":"Straw",     "rare":False},
    {"fn":draw_foam,  "col":(230,230,230),"pts":10,"name":"Foam",      "rare":False},
    {"fn":draw_box,   "col":(245,225,155),"pts":20,"name":"Milk Carton","rare":True},
]
# TRASH_POOL: pool สำหรับสุ่ม spawn
# ของทั่วไปมี 4 ชุด, ของหายากมี 1 ชุด → โอกาสออกของหายาก ~20%
TRASH_POOL = [t for t in TRASH_DEFS for _ in range(1 if t["rare"] else 4)]


def draw_diver(surface, x, y, facing_right=True, dead=False, blink=False):
    """
    วาดนักดำน้ำบน surface หลัก
    - blink=True: ไม่วาดเลย (blink effect ตอนโดนตี)
    - dead=True: เปลี่ยนสูทเป็นสีแดง + วาด X บนหน้ากาก
    - facing_right: กำหนดทิศทาง (False = flip รูปตามแนวนอน)
    วาดลงใน surface ชั่วคราวขนาด sz*4 x sz*4 ก่อน แล้ว blit ลง surface หลัก
    """
    if blink: return  # ช่วงกระพริบ = ไม่แสดงตัว
    sz=28; s=pygame.Surface((sz*4,sz*4),pygame.SRCALPHA)  # Surface ชั่วคราวพื้นหลังใส
    cx,cy=sz*2,sz*2   # จุดกึ่งกลางของ surface ชั่วคราว
    suit=(40,130,200) if not dead else (170,55,55)  # สีสูท: ปกติ=น้ำเงิน, ตาย=แดง
    mask=(190,225,255)   # สีหน้ากาก (ฟ้าอ่อน)
    tank=(155,160,180)   # สีถังออกซิเจน (เทา)
    fin=(18,85,135)      # สีตีนกบ (น้ำเงินเข้ม)
    tx=cx+11 if facing_right else cx-11   # ตำแหน่งถังออกซิเจน (ด้านหลัง)
    pygame.draw.rect(s,tank,(tx-5,cy-8,9,22),border_radius=4)        # ถังออกซิเจน
    pygame.draw.ellipse(s,suit,(cx-13,cy-13,26,32))                   # ลำตัว
    ax=cx-13 if facing_right else cx+13   # จุดต้นแขน
    bx=cx-24 if facing_right else cx+24   # ปลายแขน
    pygame.draw.line(s,suit,(ax,cy-2),(bx,cy+12),5)                   # แขนหน้า
    pygame.draw.line(s,suit,(-ax+cx*2,cy-2),(-bx+cx*2,cy+14),5)      # แขนหลัง
    pygame.draw.line(s,suit,(cx-5,cy+19),(cx-9,cy+31),5)              # ขาซ้าย
    pygame.draw.line(s,suit,(cx+5,cy+19),(cx+11,cy+31),5)             # ขาขวา
    pygame.draw.ellipse(s,fin,(cx-15,cy+29,13,6))                     # ตีนกบซ้าย
    pygame.draw.ellipse(s,fin,(cx+6,cy+29,16,6))                      # ตีนกบขวา
    pygame.draw.circle(s,suit,(cx,cy-19),14)                          # หัว
    pygame.draw.ellipse(s,mask,(cx-11,cy-30,22,18))                   # หน้ากากดำน้ำ
    pygame.draw.ellipse(s,(*SEAFOAM,140),(cx-9,cy-29,18,14))          # กระจกหน้ากาก (ใส)
    if dead:
        # วาด X สีแดงบนหน้ากาก เพื่อแสดงว่าตาย
        pygame.draw.line(s,(255,80,80,220),(cx-8,cy-30),(cx+8,cy-16),3)
        pygame.draw.line(s,(255,80,80,220),(cx+8,cy-30),(cx-8,cy-16),3)
    if not facing_right: s=pygame.transform.flip(s,True,False)  # กลับซ้าย-ขวา
    surface.blit(s,(x-sz*2,y-sz*2))  # วางลง surface หลักโดยให้จุดกึ่งกลางตรงกับ x,y


def draw_pufferfish(surface, x, y, puffed=False, facing_right=True):
    """
    วาดปลาปักเป้า
    - puffed=True: ตัวใหญ่ขึ้น หนาม 12 อัน ปากแบน
    - puffed=False: ปกติ หนาม 8 อัน ปากยิ้ม
    facing_right กำหนดทิศตาและปาก
    """
    r=30 if puffed else 20   # รัศมีตัวปลา
    s=pygame.Surface((r*3+10,r*3+10),pygame.SRCALPHA)
    cx=cy=r+r//2+5            # จุดกึ่งกลางใน surface ชั่วคราว
    col=(255,200,55)    # สีตัวปลา (เหลือง)
    dk=(195,135,15)     # สีเข้มสำหรับขอบและรายละเอียด
    sp_col=(255,160,20) # สีหนาม
    sp_tip=(255,80,80)  # ปลายหนาม (แดง)
    pygame.draw.circle(s,col,(cx,cy),r)      # ตัวปลากลม
    pygame.draw.circle(s,dk,(cx,cy),r,2)     # ขอบตัวปลา
    # วาดหนามรอบตัว
    for i in range(12 if puffed else 8):
        ang=math.radians(i*360/(12 if puffed else 8))
        sx=cx+int(math.cos(ang)*r); sy=cy+int(math.sin(ang)*r)    # โคนหนาม
        ex=cx+int(math.cos(ang)*(r+(10 if puffed else 6)))         # ปลายหนาม
        ey=cy+int(math.sin(ang)*(r+(10 if puffed else 6)))
        pygame.draw.line(s,sp_col,(sx,sy),(ex,ey),3)               # เส้นหนาม
        pygame.draw.circle(s,sp_tip,(ex,ey),4 if puffed else 3)    # จุดแหลมปลายหนาม
    pygame.draw.ellipse(s,(255,235,140,180),(cx-r//2,cy,r,r//2))   # ท้องสีอ่อน
    ey_x=cx+(r//2 if facing_right else -r//2)   # ตำแหน่งตาตามทิศทาง
    pygame.draw.circle(s,(30,30,30),(ey_x,cy-4),5)                 # ลูกตา (ดำ)
    pygame.draw.circle(s,WHITE,(ey_x+1,cy-5),2)                    # แวว (ขาว)
    mx2=cx+((r-3) if facing_right else -(r-3))
    # ปาก: puffed=แบน(arc บน), ปกติ=ยิ้ม(arc ล่าง)
    if puffed: pygame.draw.arc(s,dk,(mx2-6,cy+2,12,8),math.pi,0 if facing_right else math.pi*2,2)
    else:      pygame.draw.arc(s,dk,(mx2-5,cy,10,7),0,math.pi,2)
    if not facing_right: s=pygame.transform.flip(s,True,False)
    surface.blit(s,(x-cx,y-cy))


# ── รายละเอียดฉากหลัง static (หิน ปะการัง สาหร่าย ดอกไม้ทะเล) ───────────────
# สร้าง 400 ชิ้น ตลอดความกว้างโลก
# ใช้ random.Random(42) เพื่อให้ได้ layout เดิมทุกครั้ง (seed คงที่)
BG_DETAILS = []
rng=random.Random(42)
for _ in range(400):
    # เลือกชนิดสิ่งของ: หินมีสัดส่วนมากกว่า (3 ใน 7)
    kind=rng.choice(["rock","rock","rock","tall_coral","branch_coral","kelp","anemone"])
    wx=rng.randint(0,WORLD_W)             # ตำแหน่ง X แบบสุ่มตลอดโลก
    # วางอยู่แถว seabed (ช่วงล่างสุดของโลก)
    wy_world=rng.randint(WORLD_H-130,WORLD_H-20)
    sz=rng.randint(10,30)                 # ขนาดของสิ่งของ
    # กำหนดสีตามชนิด
    if kind in("tall_coral","anemone"):
        col=(rng.randint(180,255),rng.randint(40,100),rng.randint(60,140))   # ชมพู-แดง
    elif kind=="branch_coral":
        col=(rng.randint(160,220),rng.randint(70,130),rng.randint(40,80))    # ส้ม-น้ำตาล
    elif kind=="kelp":
        col=(rng.randint(20,70),rng.randint(130,200),rng.randint(40,100))    # เขียว
    else:
        col=(rng.randint(50,110),rng.randint(70,130),rng.randint(70,110))    # เทา-น้ำเงิน (หิน)
    BG_DETAILS.append((kind,wx,wy_world,sz,col))


def draw_ocean_bg(surface, cam_x, cam_y, wo):
    """
    วาดฉากหลังใต้น้ำแบบสมบูรณ์ ประกอบด้วย:
    1. Gradient ตามความลึก (ยิ่งลึกยิ่งมืด)
    2. แสงแดดส่องผ่านน้ำ (parallax light rays)
    3. พื้นทะเล (seabed) แสดงเมื่อกล้องใกล้ก้นโลก
    4. รายละเอียดฉากหลัง (หิน ปะการัง สาหร่าย ดอกไม้ทะเล)
    5. ตัวเลขระยะทาง/ความลึก ที่มุมล่าง
    cam_x, cam_y = พิกัดกล้องใน world space
    wo = wave_offset สำหรับ animate คลื่น
    """
    # ---- 1. Gradient สีน้ำ ----
    # แต่ละแถวพิกเซลผสมสีระหว่าง OCEAN_DEEP (ก้น) กับ OCEAN_SURF (บน) ตามตำแหน่งโลก
    depth_t = cam_y / WORLD_H
    for i in range(HEIGHT):
        t = (cam_y + i) / WORLD_H   # สัดส่วนความลึกของแถวนั้น (0=บน, 1=ล่าง)
        t = max(0, min(1, t))        # clamp ให้อยู่ใน [0,1]
        r = int(OCEAN_DEEP[0]*(1-t) + OCEAN_SURF[0]*t)
        g = int(OCEAN_DEEP[1]*(1-t) + OCEAN_SURF[1]*t)
        b = int(OCEAN_DEEP[2]*(1-t) + OCEAN_SURF[2]*t)
        pygame.draw.line(surface,(r,g,b),(0,i),(WIDTH,i))

    # ---- 2. Parallax light rays (แสงแดดส่องผ่านน้ำ) ----
    ws=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)
    # 3 ชั้น: ใกล้ (parallax เร็ว) ไกล (parallax ช้า)
    # yf=ความสูงฐาน, al=ความทึบ, sp=ความเร็วคลื่น, par=ค่า parallax
    for yf,al,sp,par in [(0.25,12,1.0,0.3),(0.5,8,0.6,0.55),(0.75,5,0.4,0.75)]:
        pts=[(0,HEIGHT)]
        for x in range(0,WIDTH+10,8):
            # คลื่นแสง: ใช้ sin สร้างรูปคลื่นเคลื่อนที่ตาม wave_offset (wo)
            y=int(HEIGHT*yf + math.sin((x+cam_x*par)*0.012 + wo*sp)*10)
            pts.append((x,y))
        pts.append((WIDTH,HEIGHT))
        pygame.draw.polygon(ws,(255,255,255,al),pts)  # ขาวบางๆ คือแสง
    surface.blit(ws,(0,0))

    # ---- 3. พื้นทะเล ----
    seabed_wy = WORLD_H           # พิกัด Y ของพื้นทะเลในโลก
    seabed_sy = seabed_wy - cam_y # แปลงเป็นพิกัด Y บนหน้าจอ
    if seabed_sy < HEIGHT + 60:   # แสดงเฉพาะเมื่อมองเห็น
        sy = int(seabed_sy)
        if sy < HEIGHT:
            pygame.draw.rect(surface,(14,38,62),(0,sy,WIDTH,HEIGHT-sy+2))   # พื้นสีเข้ม
            pygame.draw.line(surface,(25,65,95),(0,sy),(WIDTH,sy),3)        # เส้นขอบพื้น

    # ---- 4. รายละเอียด BG (หิน ปะการัง ฯลฯ) ----
    for kind,wx,wy_world,sz,col in BG_DETAILS:
        sx = wx - cam_x      # แปลงพิกัดโลก ไปหน้าจอ
        sy = wy_world - cam_y
        # Frustum culling: ข้ามวัตถุที่อยู่นอกจอ (ประหยัด CPU)
        if sx < -60 or sx > WIDTH+60 or sy < -80 or sy > HEIGHT+40: continue
        ix,iy=int(sx),int(sy)
        if kind=="rock":
            # หินทรงรี + ไฮไลท์มุมบนซ้าย
            pygame.draw.ellipse(surface,col,(ix-sz,iy-sz//2,sz*2,sz))
            pygame.draw.ellipse(surface,(min(255,col[0]+30),min(255,col[1]+20),min(255,col[2]+20)),(ix-sz+3,iy-sz//2+2,sz,sz//2))
        elif kind=="tall_coral":
            # ปะการังสูง: ก้านตั้ง + กิ่งย่อย 3 คู่ + จุดกลม
            h=sz*2+10
            pygame.draw.line(surface,col,(ix,iy),(ix,iy-h),4)
            for j in range(3):
                ay=iy-h//4*(j+1)
                for sign in(-1,1):
                    ex2=ix+sign*(sz//2+j*4); ey2=ay-8
                    pygame.draw.line(surface,col,(ix,ay),(ex2,ey2),3)
                    pygame.draw.circle(surface,(min(255,col[0]+40),col[1],col[2]),(ex2,ey2),5)
        elif kind=="branch_coral":
            # ปะการังกิ่ง: วาดด้วย recursive fractal branching
            def branch(x,y,ang,depth,length):
                if depth==0 or length<4: return
                ex2=x+int(math.cos(ang)*length); ey2=y+int(math.sin(ang)*length)
                pygame.draw.line(surface,col,(int(x),int(y)),(ex2,ey2),max(1,depth))
                branch(ex2,ey2,ang-0.5,depth-1,length*0.65)   # กิ่งซ้าย
                branch(ex2,ey2,ang+0.5,depth-1,length*0.65)   # กิ่งขวา
            branch(ix,iy,-math.pi/2,4,sz)  # เริ่มจากรากชี้ขึ้น (-pi/2)
        elif kind=="kelp":
            # สาหร่ายเคลป์: 4 เส้น แกว่งตาม wave_offset ทำให้ดูมีชีวิต
            for j in range(4):
                ox=ix+(j-1)*5
                for seg in range(6):
                    sy1=iy-seg*11; sy2=iy-(seg+1)*11
                    # แกว่งตาม sin(seg + wo) ทำให้ดูเป็นคลื่น
                    ox2=ox+int(math.sin((seg+wo*0.6)*1.1)*6)
                    pygame.draw.line(surface,col,(ox,sy1),(ox2,sy2),3)
        else:  # anemone (ดอกไม้ทะเล)
            # 8 เส้นออกรัศมี แต่ละอันหมุนตาม wave_offset ทำให้ดูโบกสะบัด
            for j in range(8):
                ang=math.radians(j*45+wo*20)
                ex2=ix+int(math.cos(ang)*sz); ey2=iy+int(math.sin(ang)*sz)
                pygame.draw.line(surface,col,(ix,iy),(ex2,ey2),2)
                pygame.draw.circle(surface,(min(255,col[0]+60),col[1],col[2]),(ex2,ey2),4)

    # ---- 5. แสดงระยะทางและความลึก ----
    dist_m  = int(cam_x/10)   # แปลง world unit เป็นเมตร (1 เมตร = 10 pixel)
    depth_m = int(cam_y/5)    # ความลึก (1 เมตร = 5 pixel)
    dt=F_SMALL.render(f"DIST {dist_m}m  |  DEPTH {depth_m}m",True,(100,130,150))
    surface.blit(dt,(WIDTH//2-dt.get_width()//2,HEIGHT-36))


# ── Game objects (คลาสวัตถุในเกม) ──────────────────────────────────────────
class Bubble:
    """
    ฟองอากาศตกแต่ง: ลอยขึ้นช้าๆ แกว่งซ้ายขวา
    เมื่อออกไปด้านบนก็ re-spawn ใหม่ด้านล่าง
    ฟองแต่ละอันมีขนาด ความเร็ว และ alpha ต่างกัน เพื่อให้ดูธรรมชาติ
    """
    def __init__(self):
        self.wx=random.uniform(0,WORLD_W)          # ตำแหน่ง X ในโลก (สุ่มทั้งโลก)
        self.wy=random.uniform(WORLD_H//2,WORLD_H) # เริ่มจากครึ่งล่างของโลก
        self.r=random.randint(2,10)                # รัศมีฟอง
        self.speed=random.uniform(0.3,1.2)         # ความเร็วลอยขึ้น (pixel/frame)
        self.wobble=random.uniform(0,math.pi*2)    # เฟสเริ่มต้นของการแกว่ง
        self.alpha=random.randint(25,90)           # ความโปร่งใส (ต่ำ = เกือบใส)
    def update(self):
        self.wy -= self.speed         # ลอยขึ้น
        self.wobble += 0.03           # หมุนเฟสแกว่งช้าๆ
        self.wx += math.sin(self.wobble)*0.5  # แกว่งซ้าย-ขวาเล็กน้อย
        if self.wy < -20:
            # ออกด้านบนแล้ว teleport กลับมาด้านล่าง (วน loop)
            self.wx=random.uniform(0,WORLD_W); self.wy=WORLD_H+10
    def draw(self,surface,cam_x,cam_y):
        sx=self.wx-cam_x; sy=self.wy-cam_y  # แปลงพิกัดโลก ไปหน้าจอ
        if sx<-20 or sx>WIDTH+20 or sy<-20 or sy>HEIGHT+20: return  # culling
        s=pygame.Surface((self.r*2+2,self.r*2+2),pygame.SRCALPHA)
        # วาดวงกลม 2 ชั้น: วงในทึบ + ขอบสว่างกว่าเล็กน้อย (เส้น 1px)
        pygame.draw.circle(s,(255,255,255,self.alpha),(self.r+1,self.r+1),self.r)
        pygame.draw.circle(s,(255,255,255,min(self.alpha+50,255)),(self.r+1,self.r+1),self.r,1)
        surface.blit(s,(int(sx)-self.r-1,int(sy)-self.r-1))


class Trash:
    """
    ขยะลอยน้ำ: target หลักที่ผู้เล่นต้องคลิกเพื่อเก็บ
    แต่ละชิ้นลอยตัว (bob) และค่อยๆ จางหายเมื่อถึง lifetime
    เมื่อเมาส์ hover จะแสดงวงไฮไลท์และชื่อขยะ
    """
    def __init__(self, cam_x, cam_y):
        t=random.choice(TRASH_POOL)  # สุ่มชนิดขยะจาก weighted pool
        self.fn=t["fn"]; self.col=t["col"]
        self.pts=t["pts"]; self.name=t["name"]; self.rare=t["rare"]
        # spawn ข้างขวาของกล้อง (นอกจอ) เพื่อเลื่อนเข้าสู่จอ
        self.wx=float(cam_x + WIDTH + random.randint(80,600))
        self.wy=float(cam_y + random.randint(80, HEIGHT-80))
        self.wy=max(80,min(WORLD_H-80,self.wy))  # clamp ให้อยู่ในโลก
        self.bob=random.uniform(0,math.pi*2)     # เฟสเริ่มต้นการลอยตัว
        self.bs=random.uniform(0.02,0.04)        # ความเร็วลอยตัว
        self.drift_x=random.uniform(-0.3,0.3)    # การเคลื่อนที่แบบสุ่มแนวนอน
        self.drift_y=random.uniform(-0.1,0.1)    # การเคลื่อนที่แบบสุ่มแนวตั้ง
        self.alpha=255; self.age=0               # ความทึบ + อายุปัจจุบัน
        self.life=random.randint(600,900)        # อายุสูงสุด (frame) ก่อนเริ่มจางหาย
        self.dying=False; self.die_t=0; self.r=26  # สถานะกำลังตาย + รัศมี hitbox
    def update(self):
        self.bob += self.bs                         # หมุนเฟสลอยตัว
        self.wx  += self.drift_x*0.2               # เคลื่อนที่ช้าๆ
        self.wy  += self.drift_y*0.15
        self.age += 1
        if self.age > self.life: self.dying=True   # เกินอายุ เริ่มจาง
        if self.dying:
            self.die_t+=1; self.alpha=max(0,255-self.die_t*12)  # จาง 12 ต่อ frame
        return self.alpha>0  # คืน False เมื่อหายไปสนิท (ลบออกจาก list)
    def by(self): return self.wy+math.sin(self.bob)*5  # Y ที่รวม bob effect
    def sx(self,cam_x): return self.wx-cam_x           # X บนหน้าจอ
    def sy(self,cam_y): return self.by()-cam_y          # Y บนหน้าจอ (รวม bob)
    def draw(self,surface,cam_x,cam_y):
        bx=self.sx(cam_x); by=self.sy(cam_y)
        if bx<-70 or bx>WIDTH+70 or by<-70 or by>HEIGHT+70: return  # culling
        s=pygame.Surface((90,90),pygame.SRCALPHA); s.set_alpha(self.alpha)
        self.fn(s,45,45,self.col)           # วาดรูปขยะตรงกลาง surface ชั่วคราว
        surface.blit(s,(int(bx)-45,int(by)-45))
        # วงแสง (glow ring) สีทองสำหรับของหายาก: pulse ตาม sin(bob)
        if self.rare:
            gs=pygame.Surface((80,80),pygame.SRCALPHA)
            ga=int(80+40*math.sin(self.bob*2))  # alpha กระพริบ 80-120
            pygame.draw.circle(gs,(*YELLOW,ga),(40,40),38,2)
            surface.blit(gs,(int(bx)-40,int(by)-40))
        # ตรวจสอบ hover แสดงวงไฮไลท์และชื่อ
        mx,my=pygame.mouse.get_pos()
        if math.hypot(mx-bx,my-by)<self.r+14:
            hs=pygame.Surface((74,74),pygame.SRCALPHA)
            pygame.draw.circle(hs,(*YELLOW,55),(37,37),34)    # วงสีทองบางๆ
            pygame.draw.circle(hs,(*YELLOW,170),(37,37),34,2) # ขอบวงสว่าง
            surface.blit(hs,(int(bx)-37,int(by)-37))
            lb=F_SMALL.render(self.name,True,YELLOW)           # ชื่อขยะ
            surface.blit(lb,(int(bx)-lb.get_width()//2,int(by)-52))
            if self.rare:
                rb=F_SMALL.render("★ 20 pts",True,YELLOW)     # แสดงคะแนนพิเศษ
                surface.blit(rb,(int(bx)-rb.get_width()//2,int(by)-68))


class Pufferfish:
    """
    ปลาปักเป้า: ศัตรูหลักในเกม เคลื่อนที่เร็ว ไล่ตามนักดำน้ำเมื่ออยู่ใกล้
    โดนตี 1 ครั้ง = เสียชีวิต 1 ดวง (มี immunity 3 วินาทีหลังโดนตี)
    เมื่ออยู่ใกล้นักดำน้ำจะ "puff up": ตัวใหญ่ขึ้น หนามมากขึ้น hitbox กว้างขึ้น
    """
    def __init__(self, cam_x, cam_y):
        # spawn จากขอบใดขอบหนึ่งของหน้าจอ (0=ซ้าย, 1=ขวา, 2=บน, 3=ล่าง)
        side=random.randint(0,3)
        if side==0:   self.wx=float(cam_x-90);        self.wy=float(cam_y+random.randint(80,HEIGHT-80))
        elif side==1: self.wx=float(cam_x+WIDTH+90);  self.wy=float(cam_y+random.randint(80,HEIGHT-80))
        elif side==2: self.wx=float(cam_x+random.randint(0,WIDTH)); self.wy=float(cam_y-90)
        else:         self.wx=float(cam_x+random.randint(0,WIDTH)); self.wy=float(cam_y+HEIGHT+90)
        # กำหนดความเร็วและทิศทางเริ่มต้นแบบสุ่ม (3-5.5 pixel/frame)
        spd=random.uniform(3.0,5.5)
        ang=random.uniform(0,math.pi*2)
        self.vx=math.cos(ang)*spd; self.vy=math.sin(ang)*spd
        self.bob=random.uniform(0,math.pi*2)  # เฟสลอยตัว
        self.puffed=False; self.puff_t=0; self.r=28  # สถานะพองตัว + รัศมี hitbox
        self.turn_t=random.randint(60,180)   # จำนวน frame ก่อนเปลี่ยนทิศทางแบบสุ่ม
        self.turn_cd=self.turn_t             # countdown ปัจจุบัน

    def update(self, diver_sx, diver_y, cam_x, cam_y):
        """
        อัปเดตตำแหน่งปลาทุก frame
        ถ้าอยู่ห่างจากนักดำน้ำ < 250px: บังคับหัวเลี้ยวหา (steering force)
        ถ้าอยู่ไกลกว่า: เปลี่ยนทิศทางสุ่มตามจังหวะ turn_t
        คืน False เมื่อออกนอกกล้อง 400px (ลบออกจาก list)
        """
        self.bob+=0.04
        # แปลงพิกัดนักดำน้ำ (screen space) ไป world space
        diver_wx=cam_x+diver_sx; diver_wy=cam_y+diver_y
        dist=math.hypot(diver_wx-self.wx, diver_wy-self.wy)
        if dist<250:
            # ไล่ตามนักดำน้ำ: เพิ่ม velocity ในทิศทางนักดำน้ำ (cap ที่ 6)
            dx=(diver_wx-self.wx); dy=(diver_wy-self.wy)
            spd=math.hypot(self.vx,self.vy)
            self.vx+=(dx/dist)*0.4; self.vy+=(dy/dist)*0.4
            spd2=math.hypot(self.vx,self.vy)
            if spd2>6: self.vx*=6/spd2; self.vy*=6/spd2  # clamp ความเร็วสูงสุด
        else:
            # เคลื่อนที่สุ่ม: นับ countdown เมื่อถึง 0 เปลี่ยนทิศทางใหม่
            self.turn_cd-=1
            if self.turn_cd<=0:
                self.turn_cd=self.turn_t
                ang=random.uniform(0,math.pi*2)
                spd=random.uniform(3.0,5.5)
                self.vx=math.cos(ang)*spd; self.vy=math.sin(ang)*spd
        self.wx+=self.vx; self.wy+=self.vy  # ขยับตำแหน่ง
        # ตรวจสอบ puff: ถ้านักดำน้ำใกล้ < 140px (screen space) พองตัว
        sx=self.wx-cam_x; sy=self.wy-cam_y
        if math.hypot(diver_sx-sx, diver_y-sy)<140:
            self.puffed=True; self.puff_t+=1
        else:
            self.puffed=False; self.puff_t=max(0,self.puff_t-2)  # ค่อยยุบลง
        # ยังมีชีวิตอยู่ตราบใดที่อยู่ในรัศมี 400px จากกล้อง
        return -400<self.wx-cam_x<WIDTH+400 and -400<self.wy-cam_y<HEIGHT+400

    def by_s(self,cam_y): return self.wy-cam_y+math.sin(self.bob)*4  # Y หน้าจอ + bob

    def draw(self,surface,cam_x,cam_y):
        sx=self.wx-cam_x; sy=self.by_s(cam_y)
        if sx<-60 or sx>WIDTH+60 or sy<-60 or sy>HEIGHT+60: return
        if self.puffed:
            # วาดวงอันตรายสีแดงกระพริบรอบปลาตอนพอง
            wr=int(36+10*math.sin(self.puff_t*0.15))   # รัศมีวง pulse ตาม sin
            ws2=pygame.Surface((wr*2+4,wr*2+4),pygame.SRCALPHA)
            wa=min(200,int(100+80*math.sin(self.puff_t*0.12)))  # alpha กระพริบ
            pygame.draw.circle(ws2,(*DANGER,wa),(wr+2,wr+2),wr,3)
            surface.blit(ws2,(int(sx)-wr-2,int(sy)-wr-2))
        draw_pufferfish(surface,int(sx),int(sy),self.puffed,self.vx>=0)  # vx>=0 = หันขวา

    def hit(self,diver_sx,diver_y,cam_x,cam_y):
        """ตรวจการชน: hitbox ปกติ หรือ +10 ตอนพองตัว"""
        sx=self.wx-cam_x; sy=self.by_s(cam_y)
        er=(self.r+10) if self.puffed else self.r  # hitbox ใหญ่ขึ้นตอนพอง
        return math.hypot(diver_sx-sx,diver_y-sy)<er


class PowerUp:
    """
    ไอเท็มเสริม: ลอยอยู่ในน้ำ ผู้เล่นคลิกเพื่อรับ มี 3 ชนิด:
    - NET (+0 pts)  : ดักจับขยะอัตโนมัติในรัศมี 90px นาน 5 วินาที
    - +50 (instant) : เพิ่มคะแนนทันที 50 คะแนน
    - x2 (timed)   : คูณคะแนน x2 นาน 4 วินาที
    ไอเท็มค่อยๆ จางหายเมื่อใกล้ครบ lifetime (480 frame ~8 วินาที)
    """
    TYPES=[
        {"sym":"NET","col":SEAFOAM,"dur":300},   # NET: ระยะเวลา 300 frame (~5 วินาที)
        {"sym":"+50","col":YELLOW,"dur":0},       # +50: ใช้ทันที ไม่มีระยะเวลา
        {"sym":"x2","col":ORANGE,"dur":240},      # x2: ระยะเวลา 240 frame (~4 วินาที)
    ]
    def __init__(self,cam_x,cam_y):
        t=random.choice(self.TYPES)
        self.sym=t["sym"]; self.col=t["col"]; self.dur=t["dur"]
        # spawn นอกจอด้านขวา (200-800px จากขอบขวา)
        self.wx=float(cam_x+random.randint(200,WIDTH+400))
        self.wy=float(cam_y+random.randint(100,HEIGHT-100))
        self.r=20                    # รัศมีไอเท็ม
        self.glow=0; self.gd=1       # ค่า glow (0-100) + ทิศทาง pulse
        self.age=0; self.life=480    # อายุปัจจุบัน + อายุสูงสุด
        self.alpha=255               # ความทึบเริ่มต้น
    def update(self):
        # glow pulse: เพิ่ม/ลด glow ทีละ 4 และกลับทิศเมื่อถึงขอบ
        self.glow+=self.gd*4
        if self.glow>=100 or self.glow<=0: self.gd*=-1
        self.age+=1
        # ช่วงสุดท้าย 80 frame: fade out (alpha ลดลงตามสัดส่วน)
        if self.age>self.life-80:
            self.alpha=max(0,int((self.life-self.age)/80*255))
        return self.age<self.life  # คืน False เมื่อหมดอายุ
    def sx(self,cam_x): return self.wx-cam_x
    def sy(self,cam_y): return self.wy-cam_y
    def draw(self,surface,cam_x,cam_y):
        bx=self.sx(cam_x); by=self.sy(cam_y)
        if bx<-40 or bx>WIDTH+40 or by<-40 or by>HEIGHT+40: return
        # วาด glow รัศมีใหญ่ก่อน (เบลอๆ นุ่มๆ)
        ga=int(self.glow*self.alpha/255)  # alpha ของ glow ผันตาม alpha ไอเท็ม
        gs=pygame.Surface((self.r*4+4,self.r*4+4),pygame.SRCALPHA)
        pygame.draw.circle(gs,(*self.col,ga),(self.r*2+2,self.r*2+2),self.r*2)
        surface.blit(gs,(int(bx)-self.r*2-2,int(by)-self.r*2-2))
        # วาดวงกลมหลัก + ขอบสว่าง
        bs2=pygame.Surface((self.r*2+2,self.r*2+2),pygame.SRCALPHA)
        pygame.draw.circle(bs2,(*self.col,self.alpha),(self.r+1,self.r+1),self.r)
        pygame.draw.circle(bs2,(255,255,255,min(self.alpha,180)),(self.r+1,self.r+1),self.r,2)
        surface.blit(bs2,(int(bx)-self.r-1,int(by)-self.r-1))
        # ข้อความสัญลักษณ์ (NET, +50, x2)
        tt=F_SMALL.render(self.sym,True,BLACK)
        surface.blit(tt,(int(bx)-tt.get_width()//2,int(by)-tt.get_height()//2))


class ScorePopup:
    """
    ป้ายคะแนนชั่วคราว: ลอยขึ้นและจางหายใน 55 frame (~0.9 วินาที)
    ใช้แสดงคะแนนที่ได้, OUCH!, Super Net!, x2 PTS! ฯลฯ
    """
    def __init__(self,x,y,text,col=GREEN):
        self.x=float(x); self.y=float(y)
        self.text=text; self.col=col
        self.alpha=255; self.life=55  # อายุ 55 frame
    def update(self):
        self.y   -= 1.8          # ลอยขึ้น 1.8 pixel/frame
        self.alpha -= 255/self.life  # ค่อยๆ จาง
        self.life -= 1
        return self.life>0       # ยังมีชีวิตอยู่ไหม
    def draw(self,surface):
        t=F_MED.render(self.text,True,self.col)
        # ต้องใช้ surface ชั่วคราวเพื่อปรับ alpha ได้ (F_MED.render ไม่รองรับ alpha โดยตรง)
        s=pygame.Surface(t.get_size(),pygame.SRCALPHA)
        s.blit(t,(0,0)); s.set_alpha(int(max(0,self.alpha)))
        surface.blit(s,(int(self.x)-t.get_width()//2,int(self.y)))


# ── ฝูงปลาตกแต่ง ─────────────────────────────────────────────────────────────
class FishSchool:
    """
    ฝูงปลาเล็กที่ว่ายผ่านจอ: ไม่มีผลต่อ gameplay แค่ตกแต่งให้สวยงาม
    แต่ละฝูงมีปลา 8-18 ตัว สีจาก PALETTES สุ่ม ว่ายซ้ายหรือขวาก็ได้
    ปลาแต่ละตัวแกว่งเล็กน้อยตาม sin wave ทำให้ดูมีชีวิต
    """
    PALETTES = [
        [(255,160,40),(255,220,80)],    # ส้ม-เหลือง
        [(80,200,255),(40,120,255)],    # ฟ้า
        [(255,100,180),(255,180,220)],  # ชมพู
        [(100,230,130),(60,180,80)],    # เขียว
        [(220,100,255),(160,60,200)],   # ม่วง
    ]
    def __init__(self, cam_x, cam_y):
        self.go_right = random.choice([True,False])
        # spawn นอกจอ (ซ้ายหรือขวา ขึ้นกับทิศทาง)
        start_x = cam_x + (-120 if self.go_right else WIDTH+120)
        self.wx  = float(start_x)
        self.wy  = float(cam_y + random.randint(80, HEIGHT-80))
        self.spd = random.uniform(1.2, 2.4)          # ความเร็วฝูงปลา
        self.palette = random.choice(self.PALETTES)  # เลือกชุดสี
        n = random.randint(8, 18)                    # จำนวนปลา
        # offset ของปลาแต่ละตัวเทียบกับจุดกลางฝูง (กระจายแบบสุ่ม)
        self.offsets   = [(random.uniform(-60,60), random.uniform(-35,35)) for _ in range(n)]
        self.phases    = [random.uniform(0, math.pi*2) for _ in range(n)]  # เฟสแกว่งตัว
        self.phase_spd = [random.uniform(0.06,0.12)  for _ in range(n)]   # ความเร็วแกว่ง
        self.sz        = [random.randint(5,10)        for _ in range(n)]   # ขนาดปลา
        self.age = 0; self.life = random.randint(600,1200)  # อายุฝูงปลา

    def update(self, cam_x, cam_y):
        """เลื่อนฝูงปลา + อัปเดตเฟส + ลบออกเมื่อว่ายออกนอกกล้อง"""
        if self.go_right: self.wx += self.spd
        else:             self.wx -= self.spd
        for i in range(len(self.phases)):
            self.phases[i] += self.phase_spd[i]  # ปลาแต่ละตัวแกว่งต่างจังหวะ
        self.age += 1
        # ลบเมื่อว่ายออกนอกขอบกล้อง 200px
        if self.go_right: return self.wx - cam_x < WIDTH + 200
        else:             return self.wx - cam_x > -200

    def draw(self, surface, cam_x, cam_y):
        cx = self.wx - cam_x  # ตำแหน่งกลางฝูงบนหน้าจอ
        cy = self.wy - cam_y
        if cx < -200 or cx > WIDTH+200 or cy < -100 or cy > HEIGHT+100:
            return  # culling ทั้งฝูงพร้อมกัน
        c1,c2 = self.palette
        for i,(ox,oy) in enumerate(self.offsets):
            # แกว่งปลาแต่ละตัวแบบ independent
            fx = cx + ox + math.sin(self.phases[i]*0.7)*8  # แกว่งแนวนอนเล็กน้อย
            fy = cy + oy + math.sin(self.phases[i])*5       # แกว่งแนวตั้ง
            sz = self.sz[i]
            col = c1 if i%2==0 else c2   # สลับสีระหว่าง 2 สีของ palette
            pts_x = 1 if self.go_right else -1  # ตัวคูณทิศทาง
            # ลำตัวปลา: สามเหลี่ยมหัวแหลมไปทางว่าย
            body = [
                (int(fx + sz*pts_x), int(fy)),            # จมูก
                (int(fx - sz*pts_x), int(fy - sz//2)),    # หลัง
                (int(fx - sz*pts_x), int(fy + sz//2)),    # ท้อง
            ]
            pygame.draw.polygon(surface, col, body)
            # หาง: สามเหลี่ยมอีกอันต่อจากก้น
            tail = [
                (int(fx - sz*pts_x),   int(fy)),
                (int(fx - sz*2*pts_x), int(fy - sz//2 - 2)),
                (int(fx - sz*2*pts_x), int(fy + sz//2 + 2)),
            ]
            tail_col = (max(0,col[0]-40), max(0,col[1]-40), min(255,col[2]+20))  # หางสีเข้มกว่า
            pygame.draw.polygon(surface, tail_col, tail)
            # ตา: จุดกลมเล็กๆ
            eye_x = int(fx + (sz//2)*pts_x)
            pygame.draw.circle(surface, (20,20,30), (eye_x, int(fy)-1), max(1,sz//4))


# ── HUD (Heads-Up Display) ────────────────────────────────────────────────────
def draw_hud(surface,score,collected,time_left,combo,net_on,x2_on,lives):
    """
    วาด UI แถบด้านบน ประกอบด้วย:
    - กล่องคะแนน (SCORE) ซ้าย
    - กล่องเวลา (TIME) กลาง: เปลี่ยนสีแดงเมื่อเหลือ 10 วินาที
    - กล่องจำนวนขยะ (COLLECTED) ขวา
    - หัวใจแสดงชีวิต 3 ดวง: แดง=มี, เทาเข้ม=หมดแล้ว
    - COMBO multiplier (แสดงเมื่อ combo > 1)
    - badge สถานะ NET ACTIVE และ x2 PTS
    """
    # แถบพื้นหลัง HUD
    pygame.draw.rect(surface,(*OCEAN_DEEP,235),(0,0,WIDTH,62))
    pygame.draw.line(surface,(*SEAFOAM,75),(0,62),(WIDTH,62),1)  # เส้นขอบล่าง

    def box(x,y,w,h,label,val,col):
        """วาดกล่องข้อมูลใน HUD: label บน (เล็ก) + ค่า val ล่าง (ใหญ่)"""
        bs=pygame.Surface((w,h),pygame.SRCALPHA)
        pygame.draw.rect(bs,(255,255,255,14),(0,0,w,h),border_radius=8)   # พื้นกล่องขาวโปร่ง
        pygame.draw.rect(bs,(*col,65),(0,0,w,h),1,border_radius=8)        # ขอบกล่อง
        surface.blit(bs,(x,y))
        lb=F_SMALL.render(label,True,(150,150,155))   # label สีเทา
        vb=F_HUD.render(val,True,col)                 # ค่าตัวเลขสีสด
        surface.blit(lb,(x+w//2-lb.get_width()//2,y+4))
        surface.blit(vb,(x+w//2-vb.get_width()//2,y+22))

    box(8,6,145,50,"SCORE",str(score),SEAFOAM)
    tc=DANGER if time_left<=10 else SAND   # สีเวลา: แดงเมื่อวิกฤต
    box(WIDTH//2-68,6,136,50,"TIME",str(time_left),tc)
    box(WIDTH-153,6,145,50,"COLLECTED",str(collected),SEAFOAM)

    # วาดหัวใจแสดงชีวิตด้วย pygame (ไม่ใช้ Unicode เพราะฟ้อนต์บางตัว render ไม่ได้)
    def draw_heart(surf, cx, cy, size, col):
        """
        วาดรูปหัวใจโดยใช้วงกลม 2 อัน (บนซ้าย + บนขวา) + polygon สามเหลี่ยมด้านล่าง
        cx, cy = ตำแหน่งกลางของหัวใจ
        size   = ขนาดโดยรวม
        col    = สี (แดง = ชีวิตที่เหลือ, เทาเข้ม = ชีวิตที่หมดแล้ว)
        """
        s2=pygame.Surface((size*3+4,size*3+4),pygame.SRCALPHA)
        r=size//2   # รัศมีของแต่ละวงกลม
        pygame.draw.circle(s2,col,(r+1,r+1),r)       # วงกลมบนซ้าย
        pygame.draw.circle(s2,col,(r*3+3,r+1),r)     # วงกลมบนขวา
        # สามเหลี่ยมครอบด้านล่าง เชื่อมวงกลม 2 อันให้เป็นรูปหัวใจ
        pts=[(1,r),(r*2+2,r*3+2),(r*4+3,r),(r*2+2,r+4)]
        pygame.draw.polygon(s2,col,pts)
        surf.blit(s2,(cx-r*2-2,cy-r-2))

    for i in range(3):
        col=DANGER if i<lives else (55,55,70)  # แดง=ยังมีชีวิต, เทาเข้ม=หายแล้ว
        draw_heart(surface,WIDTH//2+96+i*32,28,12,col)

    # แสดง COMBO multiplier ใต้ HUD เมื่อ combo สูงกว่า 1
    if combo>1:
        ct=F_MED.render(f"COMBO  x{combo}",True,YELLOW)
        surface.blit(ct,(WIDTH//2-ct.get_width()//2,68))
    py=68 if combo<=1 else 96   # เลื่อน badge ลงถ้ามี combo text

    # badge สถานะ power-up ที่กำลังใช้งาน
    tags=[]
    if net_on: tags.append(("NET ACTIVE",SEAFOAM))
    if x2_on:  tags.append(("x2 PTS",ORANGE))
    for i,(tag,col) in enumerate(tags):
        tg=F_SMALL.render(f"[ {tag} ]",True,col)
        surface.blit(tg,(8,py+i*20))


def draw_start(surface,wo,bubbles,anim):
    """
    วาดหน้าจอ start screen ประกอบด้วย:
    - ฉากหลังใต้น้ำ + ฟองอากาศ
    - กรอบ panel กึ่งโปร่งใส
    - ชื่อเกม TRASH CATCHER + คำบรรยาย
    - นักดำน้ำ bob ขึ้นลง
    - ตารางคำอธิบายวิธีเล่น 4 แถว
    - ปุ่ม START (pulse สีฟ้าเขียว)
    wo   = wave_offset สำหรับ animate ฉากหลัง
    anim = frame counter สำหรับ animate นักดำน้ำและปุ่ม
    """
    draw_ocean_bg(surface,0,WORLD_H//2,wo)               # ฉากหลังที่ระดับกลางโลก
    for b in bubbles: b.draw(surface,0,WORLD_H//2)       # ฟองอากาศ
    # กรอบ panel กลางจอ
    p=pygame.Surface((600,420),pygame.SRCALPHA)
    pygame.draw.rect(p,(8,18,35,215),(0,0,600,420),border_radius=18)   # พื้นหลังเข้ม
    pygame.draw.rect(p,(*SEAFOAM,90),(0,0,600,420),1,border_radius=18) # ขอบ panel
    surface.blit(p,(WIDTH//2-300,HEIGHT//2-210))
    # ชื่อเกมและคำบรรยาย
    t1=F_TITLE.render("TRASH CATCHER",True,SEAFOAM)
    t2=F_BODY.render("Collect trash  —  Avoid dangers",True,(155,205,228))
    surface.blit(t1,(WIDTH//2-t1.get_width()//2,HEIGHT//2-200))
    surface.blit(t2,(WIDTH//2-t2.get_width()//2,HEIGHT//2-143))
    # นักดำน้ำ bob: แกว่งขึ้นลง ±8px ตาม sin(anim)
    bob=math.sin(anim*0.05)*8
    draw_diver(surface,WIDTH//2,int(HEIGHT//2-55+bob))
    # ตารางคำอธิบายวิธีเล่น: keyword สีฟ้า + คำอธิบาย สีขาวนวล
    rows=[
        ("MOUSE",  "Steer the diver in all directions"),
        ("CLICK",  "Click trash to collect"),
        ("PUFFER", "Pufferfish — 1 life  (fast & aggressive!)"),
        ("LIVES",  "3 lives total"),
    ]
    for i,(k,v) in enumerate(rows):
        ks=F_SMALL.render(k,True,SEAFOAM)
        vs=F_SMALL.render(v,True,(200,215,232))
        bx=WIDTH//2-210
        surface.blit(ks,(bx,HEIGHT//2+8+i*24))
        surface.blit(vs,(bx+90,HEIGHT//2+8+i*24))
    # ปุ่ม START: pulse สีโดยใช้ sin(anim)
    pulse=int(math.sin(anim*0.08)*18)                       # ค่า pulse ±18
    bc=tuple(min(255,c+pulse) for c in SEAFOAM)             # สีสว่างขึ้น-ลง
    bs=pygame.Surface((195,46),pygame.SRCALPHA)
    pygame.draw.rect(bs,(*bc,220),(0,0,195,46),border_radius=23)  # ปุ่มโค้งมน
    surface.blit(bs,(WIDTH//2-97,HEIGHT//2+130))
    bt=F_MED.render("START",True,OCEAN_DEEP)               # ข้อความปุ่ม
    surface.blit(bt,(WIDTH//2-bt.get_width()//2,HEIGHT//2+138))


def draw_gameover(surface,wo,bubbles,score,collected,max_combo,pups,anim,death_cause=""):
    """
    วาดหน้าจอ game over / time's up:
    - death_cause="puffer": ขอบกรอบแดง, หัวข้อ GAME OVER + ข้อความ Stung
    - หมดเวลา: ขอบกรอบฟ้า, หัวข้อ TIME'S UP!
    แสดงคะแนนรวม, grade (ตามช่วงคะแนน), สถิติ 3 รายการ, และปุ่ม 2 ปุ่ม
    """
    draw_ocean_bg(surface,0,WORLD_H//2,wo)
    for b in bubbles: b.draw(surface,0,WORLD_H//2)
    # กรอบ panel
    p=pygame.Surface((540,490),pygame.SRCALPHA)
    pygame.draw.rect(p,(8,18,35,218),(0,0,540,490),border_radius=20)
    if death_cause == "puffer":
        pygame.draw.rect(p,(*DANGER,140),(0,0,540,490),2,border_radius=20)  # ขอบแดง
    else:
        pygame.draw.rect(p,(*SEAFOAM,95),(0,0,540,490),1,border_radius=20)  # ขอบฟ้า
    surface.blit(p,(WIDTH//2-270,HEIGHT//2-245))
    # หัวข้อและข้อความย่อย
    if death_cause=="puffer": tc=DANGER; tt="GAME OVER"; st="Stung by a pufferfish!"
    else:                      tc=SAND;   tt="TIME'S UP!"; st=""
    t=F_TITLE.render(tt,True,tc)
    surface.blit(t,(WIDTH//2-t.get_width()//2,HEIGHT//2-233))
    if st:
        s2=F_MED.render(st,True,ORANGE)
        surface.blit(s2,(WIDTH//2-s2.get_width()//2,HEIGHT//2-178))
    # คะแนนสุดท้าย (ตัวใหญ่ + label เล็กๆ ด้านล่าง)
    sv=F_TITLE.render(str(score),True,SEAFOAM)
    surface.blit(sv,(WIDTH//2-sv.get_width()//2,HEIGHT//2-130))
    sl=F_BODY.render("FINAL SCORE",True,(155,155,160))
    surface.blit(sl,(WIDTH//2-sl.get_width()//2,HEIGHT//2-75))
    # Grade ตามช่วงคะแนน
    if   score>=500: grade="Ocean Champion!"
    elif score>=300: grade="Expert Diver"
    elif score>=150: grade="Eco Warrior"
    elif score>=80:  grade="Getting There"
    else:            grade="Keep Trying"
    gv=F_MED.render(grade,True,YELLOW)
    surface.blit(gv,(WIDTH//2-gv.get_width()//2,HEIGHT//2-35))
    # สถิติ 3 รายการ
    stats=[f"Trash Collected:  {collected}",f"Best Combo:  x{max_combo}",f"Power-ups Used:  {pups}"]
    for i,s3 in enumerate(stats):
        sv2=F_BODY.render(s3,True,(200,215,235))
        surface.blit(sv2,(WIDTH//2-sv2.get_width()//2,HEIGHT//2+18+i*34))
    # ปุ่ม 2 ปุ่ม: Play Again (pulse) + Quit
    pulse=int(math.sin(anim*0.1)*15)
    for idx,(label,col) in enumerate([("R  Play Again",SEAFOAM),("ESC  Quit",(155,160,175))]):
        bx=WIDTH//2-192+idx*210
        bc=tuple(min(255,c+pulse) for c in col) if idx==0 else col  # pulse เฉพาะปุ่มแรก
        bs=pygame.Surface((170,46),pygame.SRCALPHA)
        pygame.draw.rect(bs,(*bc,210),(0,0,170,46),border_radius=23)
        surface.blit(bs,(bx,HEIGHT//2+155))
        bt=F_BODY.render(label,True,OCEAN_DEEP if idx==0 else WHITE)
        surface.blit(bt,(bx+85-bt.get_width()//2,HEIGHT//2+164))


# ── Main game loop (ลูปหลักของเกม) ─────────────────────────────────────────
def game_loop():
    """
    ฟังก์ชันหลักที่รันตลอดชีวิตของ 1 รอบเกม
    จัดการ state machine 3 สถานะ: start -> playing -> gameover
    เมื่อผู้เล่นกด R ที่ gameover จะเรียก game_loop() ใหม่ (recursive restart)
    """
    # ---- ตัวแปรสถานะเกม ----
    state="start"        # สถานะปัจจุบัน: "start" | "playing" | "gameover"
    score=0              # คะแนนรวม
    collected=0          # จำนวนขยะที่เก็บได้
    time_left=60         # เวลาที่เหลือ (วินาที) แสดงใน HUD
    combo=1              # ตัวคูณ combo ปัจจุบัน (1-5)
    max_combo=1          # combo สูงสุดตลอดรอบ (สำหรับสถิติ)
    combo_timer=0        # countdown combo (เมื่อถึง 0 reset combo)
    consecutive=0        # จำนวนขยะที่เก็บติดต่อกันโดยไม่หยุด
    pups_used=0          # จำนวน power-up ที่ใช้ (สำหรับสถิติ)
    net_active=0         # frame ที่ NET ยังใช้งานอยู่ (0 = ไม่ active)
    x2_active=0          # frame ที่ x2 ยังใช้งานอยู่ (0 = ไม่ active)
    lives=3              # ชีวิตที่เหลือ
    death_cause=""       # สาเหตุการตาย ("puffer" หรือ "" = หมดเวลา)
    invincible=0         # frame ที่ยัง invincible (blink effect)
    hit_cd=0             # cooldown หลังโดนตี: countdown จาก 180 ถึง 0

    # ---- ตัวแปรตำแหน่ง ----
    # นักดำน้ำอยู่ใน screen space (ตำแหน่งบนจอ ไม่ใช่โลก)
    diver_sx=float(WIDTH*0.40)    # X เริ่มต้น ~40% ของหน้าจอ
    diver_sy=float(HEIGHT*0.50)   # Y เริ่มต้น กลางจอ
    facing_right=True             # ทิศที่หันหน้า
    # กล้องอยู่ใน world space: เริ่มจากกึ่งกลางโลกแนวตั้ง
    cam_x=0.0
    cam_y=float(WORLD_H//2 - HEIGHT//2)

    # ---- ลิสต์วัตถุในเกม ----
    trash_list=[]     # ขยะที่อยู่ในโลก
    puffer_list=[]    # ปลาปักเป้า
    powerup_list=[]   # power-up
    popups=[]         # ป้ายคะแนน popup
    school_list=[]    # ฝูงปลา
    bubbles=[Bubble() for _ in range(40)]  # ฟองอากาศ 40 ลูก

    # ---- ตัวแปร animation ----
    frame=0            # frame counter (นับตั้งแต่เริ่มเล่น)
    wave_off=0.0       # offset สำหรับ animate คลื่น ค่อยๆ เพิ่มทุก frame
    anim=0             # frame counter สำหรับ animate UI (start/gameover)

    # ---- ตัวจับเวลา ----
    timer_cd=60*60     # countdown จาก 3600 ถึง 0 (60 วินาที x 60 fps)

    # กำหนด frame ที่จะ spawn power-up: ทุก ~10 วินาที
    spawn_pu_at=set([600,1200,1800,2400,3000])

    # ---- อัตรา spawn ----
    SPAWN_TRASH  = 50    # spawn ขยะใหม่ทุก 50 frame (~0.83 วินาที)
    SPAWN_PUFFER = 200   # spawn ปลาปักเป้าทุก 200 frame (~3.3 วินาที)
    SPAWN_SCHOOL = 350   # spawn ฝูงปลาทุก 350 frame (~5.8 วินาที)

    # spawn ขยะเริ่มต้น 10 ชิ้นไว้รอผู้เล่น
    for _ in range(10): trash_list.append(Trash(cam_x,cam_y))

    # ══════════════════════════════════════════════════════════
    # ลูปหลัก: วนซ้ำ 60 ครั้ง/วินาทีตลอดชีวิตของ game session
    # ══════════════════════════════════════════════════════════
    while True:
        clock.tick(FPS)   # จำกัดไม่ให้เร็วเกิน 60 FPS
        anim+=1; wave_off+=0.014  # อัปเดต counter และ wave animation

        # ---- จัดการ events ----
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()

            if event.type==pygame.KEYDOWN:
                if state=="start" and event.key==pygame.K_RETURN:
                    # กด ENTER ที่ start screen: เริ่มเล่น + เปิดเพลง BGM
                    state="playing"
                    SND_BGM.play(loops=-1)  # loop ไม่จำกัด
                elif state=="gameover":
                    if event.key==pygame.K_r:      return game_loop()  # เล่นใหม่
                    if event.key==pygame.K_ESCAPE: pygame.quit(); sys.exit()

            if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                mx2,my2=event.pos  # ตำแหน่งที่คลิก
                if state=="start":
                    # ตรวจว่าคลิกในพื้นที่ปุ่ม START หรือเปล่า
                    if WIDTH//2-97<=mx2<=WIDTH//2+97 and HEIGHT//2+130<=my2<=HEIGHT//2+176:
                        state="playing"
                        SND_BGM.play(loops=-1)
                elif state=="playing":
                    # ตรวจการคลิกขยะ: วนลิสต์หาอันที่ใกล้ mouse ที่สุด
                    for tr in trash_list[:]:
                        tsx=tr.sx(cam_x); tsy=tr.sy(cam_y)
                        if math.hypot(mx2-tsx,my2-tsy)<tr.r+10:  # radius + tolerance 10px
                            pts=tr.pts*(2 if x2_active>0 else 1)*combo  # คะแนน x2 x combo
                            score+=pts; collected+=1
                            consecutive+=1; combo_timer=150   # reset countdown combo
                            # combo เพิ่มเมื่อเก็บติดต่อ >= 3 ชิ้น
                            if consecutive>=3: combo=min(consecutive-1,5); max_combo=max(max_combo,combo)
                            col=YELLOW if tr.rare else GREEN
                            popups.append(ScorePopup(tsx,tsy,f"+{pts}",col))
                            (SND_RARE if tr.rare else SND_COLLECT).play()
                            trash_list.remove(tr); break  # เก็บได้แล้ว หยุดวน
                    # ตรวจการคลิก power-up
                    for pu in powerup_list[:]:
                        psx=pu.sx(cam_x); psy=pu.sy(cam_y)
                        if math.hypot(mx2-psx,my2-psy)<pu.r+8:
                            if pu.sym=="NET":   net_active=pu.dur; popups.append(ScorePopup(psx,psy,"Super Net!",SEAFOAM))
                            elif pu.sym=="+50": score+=50;          popups.append(ScorePopup(psx,psy,"+50!",YELLOW))
                            elif pu.sym=="x2":  x2_active=pu.dur;  popups.append(ScorePopup(psx,psy,"x2 PTS!",ORANGE))
                            SND_POWERUP.play()
                            pups_used+=1; powerup_list.remove(pu); break
                elif state=="gameover":
                    # ตรวจคลิกปุ่ม Play Again และ Quit
                    if WIDTH//2-165<=mx2<=WIDTH//2-10  and HEIGHT//2+123<=my2<=HEIGHT//2+169: return game_loop()
                    if WIDTH//2+60 <=mx2<=WIDTH//2+215 and HEIGHT//2+123<=my2<=HEIGHT//2+169: pygame.quit(); sys.exit()

        # ---- อัปเดต logic เมื่ออยู่ใน state "playing" ----
        if state=="playing":
            frame+=1
            mx,my=pygame.mouse.get_pos()  # ตำแหน่ง mouse ปัจจุบัน

            # นักดำน้ำตาม mouse ด้วย lerp (interpolation) ความเร็ว 5.5%
            # ทำให้การเคลื่อนที่ลื่นและมีน้ำหนักเหมือนอยู่ใต้น้ำ
            diver_sx+=(mx-diver_sx)*0.055
            diver_sy+=(my-diver_sy)*0.055
            diver_sx=max(10,min(WIDTH-10,diver_sx))   # ไม่ออกนอกจอแนวนอน
            diver_sy=max(68,min(HEIGHT-10,diver_sy))  # ไม่ขึ้นไปทับ HUD (y<68)

            # อัปเดตทิศหน้า: ถ้า mouse อยู่ขวากว่า หันขวา (และกลับกัน)
            if mx>diver_sx+2:   facing_right=True
            elif mx<diver_sx-2: facing_right=False

            # กล้องตาม diver ใน world space ด้วย lerp 6%
            # กล้องพยายามให้ diver อยู่ที่ 40% จากซ้าย, 50% จากบน
            diver_wx=cam_x+diver_sx; diver_wy=cam_y+diver_sy
            target_cx=diver_wx-WIDTH*0.40
            target_cy=diver_wy-HEIGHT*0.50
            target_cx=max(0, target_cx)                          # ไม่เลยขอบซ้ายโลก
            target_cy=max(0, min(WORLD_H-HEIGHT, target_cy))    # ไม่เลยขอบบน-ล่างโลก
            cam_x+=(target_cx-cam_x)*0.06
            cam_y+=(target_cy-cam_y)*0.06

            # นับเวลาถอยหลัง
            timer_cd-=1; time_left=timer_cd//60  # แปลง frame ไปวินาที
            if timer_cd<=0:
                # หมดเวลา game over
                state="gameover"
                SND_BGM.stop()
                SND_GAMEOVER.play()

            # จัดการ timers ต่างๆ
            if combo_timer>0: combo_timer-=1
            else: combo=1; consecutive=0   # combo หมดเวลา reset
            if net_active>0: net_active-=1
            if x2_active>0:  x2_active-=1

            # Spawn วัตถุใหม่ตามจังหวะ
            if frame%SPAWN_TRASH==0:   trash_list.append(Trash(cam_x,cam_y))
            if frame%SPAWN_PUFFER==0:
                puffer_list.append(Pufferfish(cam_x,cam_y))
                if frame%(SPAWN_PUFFER*2)==0:  # ทุก 400 frame: spawn 2 ตัวพร้อมกัน
                    puffer_list.append(Pufferfish(cam_x,cam_y))
            if frame in spawn_pu_at:   powerup_list.append(PowerUp(cam_x,cam_y))
            if frame%SPAWN_SCHOOL==0:  school_list.append(FishSchool(cam_x,cam_y))

            # Super Net: ดูดขยะในรัศมี 90px รอบนักดำน้ำอัตโนมัติ
            if net_active>0:
                for tr in trash_list[:]:
                    tsx=tr.sx(cam_x); tsy=tr.sy(cam_y)
                    if math.hypot(diver_sx-tsx,diver_sy-tsy)<90:
                        pts=tr.pts*(2 if x2_active>0 else 1)*combo
                        score+=pts; collected+=1
                        popups.append(ScorePopup(tsx,tsy,f"+{pts}",SEAFOAM))
                        trash_list.remove(tr)

            # ── ตรวจการชนกับปลาปักเป้า ──────────────────────────────────────
            # hit_cd นับถอยหลังจาก 180 ถึง 0 (3 วินาที immunity หลังโดนตี)
            # ระหว่าง hit_cd > 0 นักดำน้ำกระพริบ (blink effect)
            if hit_cd > 0:
                hit_cd -= 1
                invincible = hit_cd  # ซิงค์ blink timer กับ hit cooldown
            else:
                # ช่วง vulnerable: ตรวจชนกับปลาปักเป้าทุกตัว
                _hit = False
                for pf in puffer_list:
                    if pf.hit(diver_sx,diver_sy,cam_x,cam_y):
                        _hit   = True
                        lives -= 1        # เสียชีวิต 1 ดวง
                        hit_cd = 180      # เริ่ม cooldown 3 วินาที
                        invincible = 180
                        death_cause = "puffer"
                        popups.append(ScorePopup(diver_sx,diver_sy-44,"OUCH!",DANGER))
                        SND_OUCH.play()
                        break  # โดนตีแล้ว หยุดตรวจ (1 frame = 1 hit สูงสุด)

            # อัปเดตวัตถุทั้งหมด (ลบอันที่ตายแล้วออก)
            trash_list   =[t for t in trash_list   if t.update()]
            puffer_list  =[p for p in puffer_list  if p.update(diver_sx,diver_sy,cam_x,cam_y)]
            powerup_list =[p for p in powerup_list if p.update()]
            popups       =[p for p in popups       if p.update()]

            # Frustum culling: ลบวัตถุที่ตกไว้ด้านหลังกล้องเกิน 400px
            # เพื่อประหยัด memory และ CPU
            trash_list   =[t for t in trash_list   if t.wx>cam_x-400]
            powerup_list =[p for p in powerup_list if p.wx>cam_x-400]
            school_list  =[s for s in school_list  if s.update(cam_x,cam_y)]

        # อัปเดตฟองอากาศทุก frame (ทั้งตอน start, playing, gameover)
        for b in bubbles: b.update()

        # ---- วาดทุกอย่างลงหน้าจอ ตามสถานะปัจจุบัน ----
        if state=="start":
            draw_start(screen,wave_off,bubbles,anim)

        elif state=="playing":
            draw_ocean_bg(screen,cam_x,cam_y,wave_off)          # ฉากหลัง
            for b in bubbles:       b.draw(screen,cam_x,cam_y)  # ฟองอากาศ
            for tr in trash_list:   tr.draw(screen,cam_x,cam_y) # ขยะ
            for pu in powerup_list: pu.draw(screen,cam_x,cam_y) # power-up
            for sc in school_list:  sc.draw(screen,cam_x,cam_y) # ฝูงปลา
            for pf in puffer_list:  pf.draw(screen,cam_x,cam_y) # ปลาปักเป้า
            for p in popups: p.draw(screen)                      # popup คะแนน
            # วาดวง net effect รอบนักดำน้ำเมื่อ NET active
            if net_active>0:
                ns=pygame.Surface((180,180),pygame.SRCALPHA)
                pygame.draw.circle(ns,(*SEAFOAM,32),(90,90),90)    # วงกลมกึ่งโปร่งใส
                pygame.draw.circle(ns,(*SEAFOAM,105),(90,90),90,2) # ขอบวง
                screen.blit(ns,(int(diver_sx)-90,int(diver_sy)-90))
            # blink effect: กระพริบทุก 7 frame ช่วง invincible
            blink=(invincible>0 and (invincible//7)%2==1)
            draw_diver(screen,int(diver_sx),int(diver_sy),facing_right,blink=blink)
            draw_hud(screen,score,collected,time_left,combo,net_active>0,x2_active>0,lives)
            pygame.mouse.set_visible(False)  # ซ่อน cursor เมื่อเล่น

        elif state=="gameover":
            pygame.mouse.set_visible(True)  # แสดง cursor เพื่อคลิกปุ่ม
            draw_gameover(screen,wave_off,bubbles,score,collected,max_combo,pups_used,anim,death_cause)

        pygame.display.flip()  # แสดงผลที่วาดไว้ทั้งหมดบนหน้าจอ (double buffering)


# ── Entry point ─────────────────────────────────────────────────────────────
if __name__=="__main__":
    game_loop()  # เริ่มเกมเมื่อรันไฟล์นี้โดยตรง