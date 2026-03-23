import pygame
import random
import math
import sys
import numpy as np

pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

W, H = 1920, 1080
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Galaxy Shooter")
clock = pygame.time.Clock()

# ── Colors ──
BLACK   = (0, 0, 0)
WHITE   = (255, 255, 255)
CYAN    = (80, 200, 255)
RED     = (226, 75, 74)
ORANGE  = (239, 159, 39)
TEAL    = (93, 202, 165)
BLUE    = (100, 160, 255)
GRAY    = (60, 60, 70)
YELLOW  = (255, 220, 80)

# ── Fonts ──
font_big   = pygame.font.SysFont("couriernew", 96, bold=True)
font_med   = pygame.font.SysFont("couriernew", 56, bold=True)
font_small = pygame.font.SysFont("couriernew", 36)


# ════════════════════════════════
#  SOUND GENERATOR
# ════════════════════════════════
def make_sound(freq_start, freq_end, duration, volume=0.3, wave_type="sine", decay=True):
    sample_rate = 44100
    samples     = int(sample_rate * duration)
    t           = np.linspace(0, duration, samples, False)
    freq        = np.linspace(freq_start, freq_end, samples)

    if wave_type == "sine":
        wave = np.sin(2 * np.pi * freq * t)
    elif wave_type == "square":
        wave = np.sign(np.sin(2 * np.pi * freq * t))
    elif wave_type == "sawtooth":
        wave = 2 * (freq * t % 1) - 1
    elif wave_type == "noise":
        wave = np.random.uniform(-1, 1, samples)
        envelope = np.exp(-t * 8)
        wave *= envelope

    if decay and wave_type != "noise":
        envelope = np.linspace(1, 0, samples) ** 1.5
        wave    *= envelope

    wave   = (wave * volume * 32767).astype(np.int16)
    stereo = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)


def make_explosion_sound():
    sample_rate = 44100
    duration    = 0.6
    samples     = int(sample_rate * duration)
    t           = np.linspace(0, duration, samples, False)
    noise       = np.random.uniform(-1, 1, samples)
    envelope    = np.exp(-t * 6)
    wave        = noise * envelope
    low_freq    = np.sin(2 * np.pi * 80 * t) * np.exp(-t * 10)
    wave        = wave * 0.6 + low_freq * 0.4
    wave        = (wave * 0.5 * 32767).astype(np.int16)
    stereo      = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)


def make_death_sound():
    sample_rate = 44100
    duration    = 1.2
    samples     = int(sample_rate * duration)
    t           = np.linspace(0, duration, samples, False)
    freq        = np.linspace(600, 80, samples)
    wave        = np.sin(2 * np.pi * freq * t)
    noise       = np.random.uniform(-0.3, 0.3, samples)
    envelope    = np.exp(-t * 2)
    wave        = (wave + noise) * envelope
    wave        = (wave * 0.4 * 32767).astype(np.int16)
    stereo      = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)


def make_lobby_music():
    sample_rate = 44100
    duration    = 4.0
    samples     = int(sample_rate * duration)
    t           = np.linspace(0, duration, samples, False)
    notes       = [261, 329, 392, 523, 392, 329, 261, 196]
    wave        = np.zeros(samples)
    seg         = samples // len(notes)

    for i, note in enumerate(notes):
        start = i * seg
        end   = min(start + seg, samples)
        st    = t[start:end] - t[start]
        env   = np.exp(-st * 2) * 0.5 + 0.3
        wave[start:end] += np.sin(2 * np.pi * note * st) * env
        wave[start:end] += np.sin(2 * np.pi * note * 2 * st) * env * 0.3

    wave   = wave / np.max(np.abs(wave))
    wave   = (wave * 0.25 * 32767).astype(np.int16)
    stereo = np.column_stack((wave, wave))
    return pygame.sndarray.make_sound(stereo)


# ── Generate all sounds ──
print("Generating sounds...")
SFX_SHOOT     = make_sound(880, 220,  0.12, 0.2,  "sine",     decay=True)
SFX_EXPLOSION = make_explosion_sound()
SFX_HIT       = make_sound(300, 150,  0.15, 0.25, "square",   decay=True)
SFX_DEATH     = make_death_sound()
SFX_LOSE_LIFE = make_sound(400, 100,  0.4,  0.35, "sawtooth", decay=True)
SFX_WAVE      = make_sound(440, 880,  0.5,  0.3,  "sine",     decay=False)
MUSIC_LOBBY   = make_lobby_music()
print("Sounds ready!")


# ════════════════════════════════
#  STAR FIELD
# ════════════════════════════════
class Star:
    def __init__(self):
        self.reset(random.randint(0, H))

    def reset(self, y=0):
        self.x     = random.randint(0, W)
        self.y     = y
        self.speed = random.uniform(1.0, 4.0)
        self.r     = random.uniform(1.0, 4.0)
        self.alpha = random.randint(100, 255)

    def update(self):
        self.y += self.speed
        if self.y > H:
            self.reset()

    def draw(self, surf):
        s = pygame.Surface((10, 10), pygame.SRCALPHA)
        pygame.draw.circle(s, (*WHITE, self.alpha), (5, 5), int(self.r))
        surf.blit(s, (self.x, self.y))


# ════════════════════════════════
#  PLAYER SHIP
# ════════════════════════════════
class Player:
    def __init__(self):
        self.x        = W // 2
        self.y        = H - 160
        self.speed    = 11
        self.w        = 80
        self.h        = 90
        self.inv      = 0
        self.shoot_cd = 0

    def rect(self):
        return pygame.Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)

    def update(self, keys):
        if keys[pygame.K_LEFT]  or keys[pygame.K_a]:
            self.x = max(self.w//2, self.x - self.speed)
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.x = min(W - self.w//2, self.x + self.speed)
        if self.inv > 0:
            self.inv -= 1
        if self.shoot_cd > 0:
            self.shoot_cd -= 1

    def shoot(self):
        if self.shoot_cd <= 0:
            self.shoot_cd = 3
            SFX_SHOOT.play()
            return Bullet(self.x, self.y - 50, -26, False)
        return None

    def draw(self, surf):
        if self.inv > 0 and (self.inv // 4) % 2 == 0:
            return
        glow = pygame.Surface((90, 80), pygame.SRCALPHA)
        for i in range(40, 0, -4):
            alpha = int(180 * (i / 40))
            pygame.draw.ellipse(glow, (80, 160, 255, alpha),
                                (45 - i//2, 40 - i//3, i, i//2 + 14))
        surf.blit(glow, (self.x - 45, self.y + 14))
        pts = [
            (self.x,      self.y - 45),
            (self.x + 36, self.y + 40),
            (self.x + 18, self.y + 22),
            (self.x,      self.y + 32),
            (self.x - 18, self.y + 22),
            (self.x - 36, self.y + 40),
        ]
        pygame.draw.polygon(surf, (180, 220, 255), pts)
        pygame.draw.ellipse(surf, CYAN,   (self.x - 16, self.y - 32, 32, 42))
        pygame.draw.ellipse(surf, (50, 100, 180), (self.x - 11, self.y - 27, 22, 32))
        pygame.draw.line(surf, CYAN, (self.x - 36, self.y + 40), (self.x - 14, self.y + 4), 4)
        pygame.draw.line(surf, CYAN, (self.x + 36, self.y + 40), (self.x + 14, self.y + 4), 4)


# ════════════════════════════════
#  ENEMY
# ════════════════════════════════
ENEMY_COLORS = [
    {"body": RED,    "core": (255, 144, 144)},
    {"body": ORANGE, "core": (255, 208, 128)},
    {"body": TEAL,   "core": (160, 255, 216)},
]

class Enemy:
    def __init__(self, x, y, wave, etype):
        self.x      = x
        self.y      = y
        self.w      = 64
        self.h      = 56
        self.hp     = 1 + wave // 3
        self.max_hp = self.hp
        self.type   = etype
        self.dx     = (wave * 0.3 + 1.0) * random.choice([-1, 1])
        self.tick   = random.uniform(0, 200)

    def rect(self):
        return pygame.Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)

    def update(self):
        self.x += self.dx
        self.tick += 1
        if self.x > W - 60 or self.x < 60:
            self.dx *= -1
            self.y  += 40

    def draw(self, surf):
        col    = ENEMY_COLORS[self.type % 3]
        bob    = int(math.sin(self.tick * 0.04) * 6)
        cx, cy = int(self.x), int(self.y) + bob
        glow   = pygame.Surface((100, 100), pygame.SRCALPHA)
        for r in range(48, 0, -6):
            alpha = int(60 * (r / 48))
            pygame.draw.circle(glow, (*col["body"], alpha), (50, 50), r)
        surf.blit(glow, (cx - 50, cy - 50))
        pts = [
            (cx,      cy - 28),
            (cx + 30, cy + 18),
            (cx + 18, cy + 28),
            (cx - 18, cy + 28),
            (cx - 30, cy + 18),
        ]
        pygame.draw.polygon(surf, col["body"], pts)
        pygame.draw.circle(surf, col["core"], (cx, cy), 11)
        if self.max_hp > 1:
            bw = 60
            pygame.draw.rect(surf, GRAY,       (cx - bw//2, cy + 36, bw, 6))
            pygame.draw.rect(surf, col["body"],
                             (cx - bw//2, cy + 36, int(bw * self.hp / self.max_hp), 6))


# ════════════════════════════════
#  BULLET
# ════════════════════════════════
class Bullet:
    def __init__(self, x, y, vy, is_enemy):
        self.x      = x
        self.y      = y
        self.vy     = vy
        self.enemy  = is_enemy
        self.length = 40 if not is_enemy else 30

    def rect(self):
        return pygame.Rect(self.x - 4, self.y - self.length, 8, self.length)

    def update(self):
        self.y += self.vy

    def draw(self, surf):
        color = (255, 80, 80) if self.enemy else CYAN
        for i in range(self.length):
            alpha = int(255 * (i / self.length))
            s = pygame.Surface((6, 2), pygame.SRCALPHA)
            s.fill((*color, alpha))
            surf.blit(s, (self.x - 3, self.y - i))


# ════════════════════════════════
#  PARTICLE
# ════════════════════════════════
class Particle:
    def __init__(self, x, y, color):
        angle      = random.uniform(0, math.pi * 2)
        speed      = random.uniform(2, 8)
        self.x     = x
        self.y     = y
        self.vx    = math.cos(angle) * speed
        self.vy    = math.sin(angle) * speed
        self.life  = 1.0
        self.decay = random.uniform(0.02, 0.05)
        self.r     = random.randint(4, 9)
        self.color = color

    def update(self):
        self.x   += self.vx
        self.y   += self.vy
        self.vy  += 0.1
        self.life -= self.decay

    def draw(self, surf):
        if self.life <= 0:
            return
        alpha = int(self.life * 255)
        s = pygame.Surface((self.r * 2 + 2, self.r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, alpha), (self.r + 1, self.r + 1), self.r)
        surf.blit(s, (int(self.x) - self.r, int(self.y) - self.r))


# ════════════════════════════════
#  HELPERS
# ════════════════════════════════
def make_wave(wave_num):
    rows = min(2 + wave_num // 2, 5)
    cols = min(6 + wave_num, 12)
    enemies = []
    for r in range(rows):
        for c in range(cols):
            x = 120 + c * ((W - 240) // max(cols - 1, 1))
            y = 120 + r * 110
            enemies.append(Enemy(x, y, wave_num, r % 3))
    return enemies


def spawn_explosion(particles, x, y, color):
    for _ in range(24):
        particles.append(Particle(x, y, color))


def draw_text_centered(surf, text, font, color, y):
    s = font.render(text, True, color)
    surf.blit(s, (W // 2 - s.get_width() // 2, y))


def draw_lives(surf, lives):
    for i in range(3):
        color = RED if i < lives else GRAY
        cx = 40 + i * 50
        cy = H - 40
        pts = [
            (cx,      cy + 16),
            (cx - 18, cy),
            (cx - 14, cy - 14),
            (cx,      cy - 4),
            (cx + 14, cy - 14),
            (cx + 18, cy),
        ]
        pygame.draw.polygon(surf, color, pts)


# ════════════════════════════════
#  HUD & TITLE
# ════════════════════════════════
def draw_hud(surf, score, wave, lives):
    sc = font_small.render(f"SCORE  {score}", True, WHITE)
    wv = font_small.render(f"WAVE  {wave}",   True, WHITE)
    surf.blit(sc, (20, 20))
    surf.blit(wv, (W - wv.get_width() - 20, 20))
    draw_lives(surf, lives)


def title_screen(surf, stars, final_score=None, final_wave=None):
    surf.fill(BLACK)
    for s in stars:
        s.update(); s.draw(surf)
    draw_text_centered(surf, "GALAXY",  font_big, CYAN,  H//2 - 220)
    draw_text_centered(surf, "SHOOTER", font_big, WHITE, H//2 - 110)
    if final_score is not None:
        draw_text_centered(surf, "GAME OVER", font_med, RED, H//2 + 20)
        draw_text_centered(surf, f"Score: {final_score}  Wave: {final_wave}",
                           font_small, WHITE, H//2 + 100)
    draw_text_centered(surf, "Press  SPACE  to start",    font_small, CYAN, H//2 + 200)
    draw_text_centered(surf, "Arrow keys / A D  =  Move", font_small, GRAY, H//2 + 260)
    draw_text_centered(surf, "Space  =  Shoot",           font_small, GRAY, H//2 + 310)
    pygame.display.flip()


# ════════════════════════════════
#  MAIN GAME
# ════════════════════════════════
def game_loop():
    stars             = [Star() for _ in range(300)]
    player            = Player()
    enemies           = make_wave(1)
    bullets           = []
    e_bullets         = []
    particles         = []
    score             = 0
    wave              = 1
    lives             = 3
    enemy_shoot_timer = 60
    wave_timer        = 0
    wave_sound_played = False

    while True:
        clock.tick(60)
        keys = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

        player.update(keys)

        if keys[pygame.K_SPACE]:
            b = player.shoot()
            if b:
                bullets.append(b)

        for s in stars:
            s.update()
        for e in enemies:
            e.update()

        for b in bullets[:]:
            b.update()
            if b.y < -40:
                bullets.remove(b)

        for b in e_bullets[:]:
            b.update()
            if b.y > H + 40:
                e_bullets.remove(b)

        enemy_shoot_timer -= 1
        if enemy_shoot_timer <= 0 and enemies:
            shooter = random.choice(enemies)
            speed   = 8 + wave * 0.5
            e_bullets.append(Bullet(shooter.x, shooter.y + 30, speed, True))
            enemy_shoot_timer = max(20, 60 - wave * 4)

        for b in bullets[:]:
            for e in enemies[:]:
                if b.rect().colliderect(e.rect()):
                    if b in bullets:
                        bullets.remove(b)
                    e.hp -= 1
                    ec = ENEMY_COLORS[e.type % 3]["body"]
                    spawn_explosion(particles, e.x, e.y, ec)
                    if e.hp <= 0:
                        score += 10 + wave * 2
                        SFX_EXPLOSION.play()
                        spawn_explosion(particles, e.x, e.y, ec)
                        enemies.remove(e)
                    else:
                        SFX_HIT.play()
                    break

        if player.inv <= 0:
            for b in e_bullets[:]:
                if b.rect().colliderect(player.rect()):
                    e_bullets.remove(b)
                    lives -= 1
                    player.inv = 120
                    spawn_explosion(particles, player.x, player.y, CYAN)
                    if lives <= 0:
                        SFX_DEATH.play()
                        pygame.time.wait(1200)
                        return score, wave
                    else:
                        SFX_LOSE_LIFE.play()
                    break

        for e in enemies:
            if e.y > H - 120:
                SFX_DEATH.play()
                pygame.time.wait(1200)
                return score, wave

        if not enemies:
            wave_timer += 1
            if wave_timer == 1 and not wave_sound_played:
                SFX_WAVE.play()
                wave_sound_played = True
            if wave_timer > 90:
                wave             += 1
                enemies           = make_wave(wave)
                wave_timer        = 0
                wave_sound_played = False

        for p in particles[:]:
            p.update()
            if p.life <= 0:
                particles.remove(p)

        screen.fill(BLACK)
        for s in stars:
            s.draw(screen)
        for e in enemies:
            e.draw(screen)
        for b in bullets:
            b.draw(screen)
        for b in e_bullets:
            b.draw(screen)
        player.draw(screen)
        for p in particles:
            p.draw(screen)

        draw_hud(screen, score, wave, lives)

        if not enemies and 0 < wave_timer < 90:
            alpha = min(255, wave_timer * 12) if wave_timer < 20 else max(0, (90 - wave_timer) * 12)
            s = font_med.render("WAVE CLEARED", True, CYAN)
            tmp = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            tmp.blit(s, (0, 0))
            tmp.set_alpha(alpha)
            screen.blit(tmp, (W//2 - s.get_width()//2, H//2 - 40))

        pygame.display.flip()


# ════════════════════════════════
#  ENTRY POINT
# ════════════════════════════════
def main():
    stars               = [Star() for _ in range(300)]
    final_score         = None
    final_wave          = None
    lobby_music_playing = False

    while True:
        waiting = True
        if not lobby_music_playing:
            MUSIC_LOBBY.play(-1)
            lobby_music_playing = True

        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    waiting = False
            title_screen(screen, stars, final_score, final_wave)
            clock.tick(60)

        MUSIC_LOBBY.stop()
        lobby_music_playing = False
        final_score, final_wave = game_loop()


if __name__ == "__main__":
    main()