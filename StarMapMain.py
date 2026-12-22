import math
import random
from collections import deque
import pygame
import crt_fx

# Optional real system stats
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

# --- Config & Palette (Amber CRT) ---
WIDTH, HEIGHT = 1000, 640
FPS = 60
BG = (12, 8, 2)
PHOSPHOR = (255, 176, 0)
PHOSPHOR_DIM = (110, 72, 0)
ALERT = (255, 65, 45)

SPECTRAL_CLASSES = [
    "O-Blue",
    "B-White",
    "A-BlueWhite",
    "F-YellowWhite",
    "G-Yellow",
    "K-Orange",
    "M-Red",
    "Pulsar",
    "Magnetar",
    "WhiteDwarf",
    "BlackHole",
]

SIGNALS = [
    "NOMINAL",
    "ENCRYPTED",
    "DISTORTED",
    "INTERMITTENT",
    "HARMONIC",
    "BEACON",
    "NO-CARRIER",
    "UNKNOWN",
]

pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), pygame.OPENGL | pygame.DOUBLEBUF)
canvas = pygame.Surface((WIDTH, HEIGHT))
crt =crt_fx.CRTShaderPass(WIDTH, HEIGHT, curvature=4.8, bloom=0.55)
pygame.display.set_caption("NOSTROMO // TELEMETRY & STAR MAP")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 16)
font_lg = pygame.font.SysFont("consolas", 22, bold=True)

# Pre-build scanline overlay once for speed
scanlines = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for y in range(0, HEIGHT, 4):
    pygame.draw.line(scanlines, (0, 0, 0, 90), (0, y), (WIDTH, y))

# Star map state
radar_center = (320, 330)
radar_radius = 230
sweep_angle = 0.0
targets = []
for i in range(14):
    ang = random.uniform(0, 2 * math.pi)
    dist = random.uniform(35, radar_radius - 20)
    targets.append({
        "name": f"SEC-{random.randint(10, 99)}{random.choice('ABCDEF')}",
        "pos": (
            int(radar_center[0] + dist * math.cos(ang)),
            int(radar_center[1] + dist * math.sin(ang)),
        ),
        "angle": math.degrees(ang) % 360,
        "alpha": 0.25,
        # New interactive metadata
        "spectral": random.choice(SPECTRAL_CLASSES),
        "ly_dist": round(random.uniform(1.4, 48.9), 1),
        "period": round(random.uniform(0.3, 412.5), 1),
        "signal_pct": random.randint(18, 99),
        "status": random.choice(SIGNALS),
    })

selected_target = targets[0]

# Telemetry state
wave_history = deque([0.0] * 60, maxlen=60)
log_feed = deque(["[SYS] BOOT SEQUENCE COMPLETE", "[NAV] DEEP SPACE LINK NOMINAL"], maxlen=8)
alert_mode = False
tick = 0


def push_log(msg):
    log_feed.append(msg)


def draw_panel(rect, title):
    color = ALERT if alert_mode else PHOSPHOR_DIM
    pygame.draw.rect(canvas, color, rect, 2)
    label = font.render(f" {title} ", True, ALERT if alert_mode else PHOSPHOR, BG)
    canvas.blit(label, (rect.x + 12, rect.y - 9))


running = True
while running:
    tick += 1
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                alert_mode = not alert_mode
                push_log("[ALR] ANOMALY DETECTED - PROXIMITY!" if alert_mode else "[SYS] ALERT CLEARED")
            elif event.key == pygame.K_p:
                push_log(f"[COM] PING SENT -> {random.randint(100, 999)}ms ECHO")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            for t in targets:
                if math.hypot(mx - t["pos"][0], my - t["pos"][1]) <= 16:
                    selected_target = t
                    t["alpha"] = 1.0
                    push_log(f"[NAV] LOCKED -> {t['name']} ({t['spectral']})")
                    break
                # Highlight selected node with a targeting reticle
                if t is selected_target:
                    tx, ty = t["pos"]
                    r = 12
                    pygame.draw.circle(canvas, active_col, (tx, ty), r, 1)
                    # Corner crosshair ticks
                    pygame.draw.line(canvas, active_col, (tx - r - 5, ty), (tx - r + 2, ty), 1)
                    pygame.draw.line(canvas, active_col, (tx + r - 2, ty), (tx + r + 5, ty), 1)
                    pygame.draw.line(canvas, active_col, (tx, ty - r - 5), (tx, ty - r + 2), 1)
                    pygame.draw.line(canvas, active_col, (tx, ty + r - 2), (tx, ty + r + 5), 1)

    # Sample telemetry every 10 frames
    if tick % 10 == 0:
        if HAS_PSUTIL:
            val = psutil.cpu_percent() / 100.0
        else:
            val = max(0.05, min(0.95, 0.4 + 0.3 * math.sin(tick * 0.08) + random.uniform(-0.15, 0.15)))
        if alert_mode:
            val = min(1.0, val + random.uniform(0.2, 0.45))
        wave_history.append(val)

    canvas.fill(BG)
    active_col = ALERT if alert_mode else PHOSPHOR

    # Header
    header = font_lg.render("PRCSS TELEMETRY // SECTOR 7G", True, active_col)
    canvas.blit(header, (28, 20))
    hint = font.render("[SPACE] TOGGLE ALERT   [P] PING", True, PHOSPHOR_DIM)
    canvas.blit(hint, (WIDTH - 340, 26))

    # Left: Star Map & Radar
    draw_panel(pygame.Rect(28, 68, 580, 540), "STAR MAP / LONG-RANGE RADAR")
    for r in (radar_radius, int(radar_radius * 0.66), int(radar_radius * 0.33)):
        pygame.draw.circle(canvas, PHOSPHOR_DIM, radar_center, r, 1)
    pygame.draw.line(canvas, PHOSPHOR_DIM, (radar_center[0] - radar_radius, radar_center[1]),
                     (radar_center[0] + radar_radius, radar_center[1]), 1)
    pygame.draw.line(canvas, PHOSPHOR_DIM, (radar_center[0], radar_center[1] - radar_radius),
                     (radar_center[0], radar_center[1] + radar_radius), 1)

    sweep_angle = (sweep_angle + (2.4 if alert_mode else 1.2)) % 360
    end_x = radar_center[0] + radar_radius * math.cos(math.radians(sweep_angle))
    end_y = radar_center[1] + radar_radius * math.sin(math.radians(sweep_angle))
    pygame.draw.line(canvas, active_col, radar_center, (end_x, end_y), 2)

    for t in targets:
        diff = abs(t["angle"] - sweep_angle)
        if diff > 180:
            diff = 360 - diff
        if diff < 6:
            t["alpha"] = 1.0
        else:
            t["alpha"] = max(0.2, t["alpha"] - 0.008)

        c = tuple(int(ch * t["alpha"]) for ch in active_col)
        pygame.draw.circle(canvas, c, t["pos"], 4)
        if t["alpha"] > 0.55:
            tag = font.render(t["name"], True, c)
            canvas.blit(tag, (t["pos"][0] + 8, t["pos"][1] - 8))

    # Top Right: Waveform Oscilloscope
    wave_rect = pygame.Rect(632, 68, 340, 200)
    draw_panel(wave_rect, "REACTOR / CPU WAVEFORM")
    pts = []
    for idx, val in enumerate(wave_history):
        x = wave_rect.x + 14 + idx * ((wave_rect.width - 28) / (len(wave_history) - 1))
        y = wave_rect.bottom - 20 - val * (wave_rect.height - 50)
        pts.append((x, y))
    if len(pts) > 1:
        pygame.draw.lines(canvas, active_col, False, pts, 2)

    # Middle Right: Status Bars
    stat_rect = pygame.Rect(632, 290, 340, 110)
    draw_panel(stat_rect, "SUBSYSTEMS")
    ram = psutil.virtual_memory().percent if HAS_PSUTIL else random.uniform(42, 48)
    for row, (label, pct) in enumerate([("CORE LOAD", wave_history[-1] * 100), ("MEMORY   ", ram)]):
        ry = stat_rect.y + 28 + row * 36
        canvas.blit(font.render(f"{label} {pct:4.1f}%", True, active_col), (stat_rect.x + 16, ry))
        bar_w = int((pct / 100.0) * 165)
        pygame.draw.rect(canvas, PHOSPHOR_DIM, (stat_rect.x + 155, ry + 2, 165, 14), 1)
        pygame.draw.rect(canvas, active_col, (stat_rect.x + 155, ry + 2, bar_w, 14))

    # Bottom Right: Event Log
    log_rect = pygame.Rect(632, 422, 340, 186)
    draw_panel(log_rect, "TELEMETRY LOG")
    for i, entry in enumerate(log_feed):
        canvas.blit(font.render(entry[:32], True, active_col), (log_rect.x + 12, log_rect.y + 20 + i * 20))

    if selected_target:
        info_rect = pygame.Rect(42, 496, 260, 98)
        pygame.draw.rect(canvas, BG, info_rect)
        draw_panel(info_rect, f"NODE // {selected_target['name']}")

        lines = [
            f"CLASS  : {selected_target['spectral']}",
            f"DIST   : {selected_target['ly_dist']} LY",
            f"ORBIT  : {selected_target['period']} DAYS",
            f"SIGNAL : {selected_target['signal_pct']}% ({selected_target['status']})",
        ]
        for idx, text in enumerate(lines):
            canvas.blit(
                font.render(text, True, active_col),
                (info_rect.x + 12, info_rect.y + 18 + idx * 18),
            )

    # CRT Post-FX: Scanlines + subtle bulb flicker
    canvas.blit(scanlines, (0, 0))
    if random.random() < 0.04:
        flicker = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        flicker.fill((255, 220, 150, 8))
        canvas.blit(flicker, (0, 0))

    crt.render(canvas, tick/FPS)
    clock.tick(FPS)

pygame.quit()