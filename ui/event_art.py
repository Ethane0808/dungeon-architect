"""Small dungeon event sprites, drawn once on a pixel grid."""

import pygame
from math import cos, sin, tau
from functools import lru_cache
from random import Random


TRAVELER_FRAME_MS = 60
TRAVELER_IDLE_MS = 3600
TRAVELER_SIZE = (28, 35)


def _traveler_idle_pose(sprite, angle):
    """Breathe through the upper body while the boots stay on the ground."""
    width, height = sprite.get_size()
    padding, scale = 3, 4
    hips = height - 4
    breath = (1 - cos(angle)) / 2
    sway = .65 * sin(angle)
    source = pygame.transform.scale(sprite, (width * scale, height * scale))
    canvas = pygame.Surface(((width + padding * 2) * scale,
                             (height + padding * 2) * scale), pygame.SRCALPHA)
    for y in range(hips):
        weight = 1 - y / hips
        next_weight = 1 - (y + 1) / hips
        top = round((padding + y - 2 * breath * weight) * scale)
        bottom = round((padding + y + 1 - 2 * breath * next_weight) * scale)
        chest = max(0, 1 - abs(y - height * .52) / (height * .24))
        expansion = 1.8 * breath * chest
        left = round((padding + sway * weight - expansion / 2) * scale)
        strip = source.subsurface((0, y * scale, width * scale, scale))
        canvas.blit(pygame.transform.scale(strip, (round((width + expansion) * scale), bottom - top)),
                    (left, top))
    pose = pygame.transform.smoothscale(canvas, (width + padding * 2, height + padding * 2))
    pose.blit(sprite, (padding, padding + hips), (0, hips, width, height - hips))
    size = (round(pose.get_width() * TRAVELER_SIZE[0] / width),
            round(pose.get_height() * TRAVELER_SIZE[1] / height))
    return pygame.transform.scale(pose, size)


def traveler_art(explorer):
    """Dress the explorer and precompute readable breathing and lantern light."""
    cloak = explorer.copy()
    for y in range(cloak.get_height()):
        for x in range(cloak.get_width()):
            r, g, b, alpha = explorer.get_at((x, y))
            if not alpha:
                continue
            if r > g > b:  # Ochre fabric becomes teal, retaining the painted folds.
                cloak.set_at((x, y), (r * 2 // 5, g * 9 // 10, g, alpha))
            elif y < 11 and b > r and r > 65:  # Warm linen hood.
                cloak.set_at((x, y), (g, g * 4 // 5, r * 3 // 5, alpha))

    # The satchel and hanging lantern follow the shoulders and hand of the 20x25 sprite.
    pygame.draw.line(cloak, "#9e754a", (14, 8), (6, 16))
    pygame.draw.rect(cloak, "#654838", (5, 15, 5, 4), border_radius=1)
    pygame.draw.line(cloak, "#c79b62", (5, 16), (9, 16))
    pygame.draw.lines(cloak, "#b48b55", False, [(1, 15), (2, 13), (3, 13), (4, 15)])
    pygame.draw.rect(cloak, "#654838", (0, 15, 6, 6), border_radius=1)
    pygame.draw.rect(cloak, "#ffc460", (1, 16, 4, 3))
    cloak.set_at((2, 17), "#fff1a3")
    pygame.draw.line(cloak, "#c29253", (1, 19), (4, 19))

    frames = []
    lights = []
    frame_count = TRAVELER_IDLE_MS // TRAVELER_FRAME_MS
    for phase in range(frame_count):
        angle = phase * TRAVELER_FRAME_MS / 1800 * tau
        wave = .75 * sin(angle) + .25 * sin(3 * angle + .5)
        frame = cloak.copy()
        frame.set_at((3, 17), "#fff1a3" if wave > 0 else "#ffbf5a")
        frame.set_at((2, 16), "#fff6c7" if wave > .35 else "#ffd17b")
        # Keep the flame and ground pool aligned with the displayed sprite.
        light = pygame.Surface((80, 76), pygame.SRCALPHA)
        lamp_x = light.get_width() // 2 - TRAVELER_SIZE[0] // 2 + round(3 * TRAVELER_SIZE[0] / cloak.get_width())
        lamp_y = light.get_height() // 2 - TRAVELER_SIZE[1] // 2 + round(17 * TRAVELER_SIZE[1] / cloak.get_height())
        glow_radius = round(27 * TRAVELER_SIZE[0] / 32)
        for radius in range(glow_radius, 0, -1):
            strength = (1 - radius / (glow_radius + 1)) ** 1.6
            pygame.draw.circle(light, (255, 182, 82, round((145 + 20 * wave) * strength)),
                               (lamp_x, lamp_y), radius)
        pool = pygame.Surface((round(68 * TRAVELER_SIZE[0] / 32),
                               round(18 * TRAVELER_SIZE[1] / 40)), pygame.SRCALPHA)
        for inset in range(8):
            pygame.draw.ellipse(pool, (255, 181, 82, round((5 + 5 * inset) * (1 + .15 * wave))),
                                pool.get_rect().inflate(-4 * inset, -2 * inset))
        light.blit(pool, ((light.get_width() - pool.get_width()) // 2,
                          light.get_height() // 2 + TRAVELER_SIZE[1] // 2 - pool.get_height() // 2))
        for offset, drift in ((0, -1), (11, 1)):
            age = (phase * TRAVELER_FRAME_MS / 75 + offset) % 24
            opacity = round(175 * sin(age * tau / 48))
            x = lamp_x - 3 + round(drift * age / 6 + 1.5 * sin(age / 4))
            pygame.draw.line(light, (255, 207, 117, opacity), (x, lamp_y - 3 - age),
                             (x, lamp_y - 2 - age))
        frames.append(_traveler_idle_pose(frame, phase * tau / frame_count))
        lights.append(light)
    return pygame.transform.scale(cloak, TRAVELER_SIZE), tuple(frames), tuple(lights)


@lru_cache(maxsize=1)
def mist_texture():
    """Tileable pixel mist, shaded in the blue-violet tones of the ruin."""
    rng = Random("dungeon-mist-art")
    clouds = pygame.Surface((128, 80))
    palette = ("#191b2b", "#242737", "#2d3043", "#393d50", "#474e62", "#586477")
    layers = []
    for cols, rows in ((4, 6), (8, 12), (16, 24)):
        layers.append([[rng.random() for _ in range(cols)] for _ in range(rows)])
    for y in range(clouds.get_height()):
        for x in range(128):
            density = 0
            for grid, weight in zip(layers, (.6, .28, .12)):
                rows, cols = len(grid), len(grid[0])
                u, v = x * cols / 128, y * rows / 80
                i, j = int(u), int(v)
                a, b = u-i, v-j
                a, b = a*a*(3-2*a), b*b*(3-2*b)
                top, bottom = grid[j], grid[(j+1) % rows]
                k = (i+1) % cols
                density += weight * ((1-b)*(top[i]*(1-a)+top[k]*a) + b*(bottom[i]*(1-a)+bottom[k]*a))
            ribbon = .5 + .5*cos(tau*(y/80*3 + density + .14*sin(tau*x/128)))
            # Restrict dithering to the transition between two flat shades.
            tone = (density * .66 + ribbon**3 * .34) * len(palette)
            if (x + y) % 2 == 0:
                tone += .13
            clouds.set_at((x, y), palette[min(int(tone), len(palette)-1)])
    tile = pygame.transform.scale(clouds, (384, 240))
    atlas = pygame.Surface((768, 480))
    for x in (0, 384):
        for y in (0, 240):
            atlas.blit(tile, (x, y))
    return atlas


def portal_effect(surface, rect, now_ms, unlock_age_ms=None):
    """Draw the open portal's glow and motes, with a burst on unlock."""
    effect = pygame.Surface((72, 72), pygame.SRCALPHA)
    center = pygame.Vector2(36, 36)
    phase = now_ms / 1600 * tau
    pulse = (1 + sin(phase)) / 2
    pygame.draw.ellipse(effect, (74, 248, 146, round(70 + 70 * pulse)), (18, 12, 36, 46), 2)
    for index in range(9):
        age = (now_ms / 1450 + index / 9) % 1
        x = 36 + sin(age * tau + index * 2.4) * (17 + index % 4 * 3)
        y = 57 - 47 * age
        opacity = round(230 * sin(age * tau / 2))
        pygame.draw.circle(effect, (150, 255, 191, opacity), (x, y), 1 + index % 2)
    if unlock_age_ms is not None and 0 <= unlock_age_ms < 950:
        progress = unlock_age_ms / 950
        color = (133, 255, 177, round(240 * (1 - progress)))
        radius = 13 + progress * 20
        pygame.draw.circle(effect, color, center, round(radius), 2)
        for index in range(12):
            angle = index * tau / 12
            point = center + pygame.Vector2(cos(angle), sin(angle)) * radius
            pygame.draw.circle(effect, color, point, 2)
    surface.blit(effect, effect.get_rect(center=rect.center))


@lru_cache(maxsize=6)
def mimic_frame(gape):
    """An ironwood coffer with a blinking clasp, ivory teeth and four clawed feet."""
    art = pygame.Surface((38, 36), pygame.SRCALPHA)
    ink, wood, brass = "#241e31", "#79504b", "#bd9062"
    jaw = 20 - gape * 2
    pygame.draw.ellipse(art, (16, 13, 28, 145), (2, 28, 34, 6))
    for x in (5, 11, 23, 29):
        pygame.draw.polygon(art, ink, [(x,26),(x+3,26),(x+4,31),(x-2,32)])
        pygame.draw.line(art, brass, (x,29), (x-1,30))
    pygame.draw.rect(art, ink, (3, jaw-1, 32, 29-jaw), border_radius=3)
    if gape:
        pygame.draw.ellipse(art, "#501e3d", (5,jaw,28,24-jaw))
        pygame.draw.ellipse(art, "#be5678", (12,19,14,5))
        for x in (6,11,17,23,29):
            pygame.draw.polygon(art, "#f8dfb8", [(x,jaw),(x+3,jaw),(x+1,jaw+min(gape+1,5))])
            pygame.draw.polygon(art, "#d8bbab", [(x+1,24),(x+4,24),(x+3,24-min(gape,3))])
    pygame.draw.rect(art, wood, (4,24,30,5))
    pygame.draw.line(art, "#b17359", (5,25), (32,25))
    lid = [(2,jaw),(3,jaw-6),(8,jaw-10),(29,jaw-10),(35,jaw-6),(36,jaw)]
    pygame.draw.polygon(art, wood, lid)
    pygame.draw.lines(art, ink, True, lid, 2)
    pygame.draw.line(art, "#d08c6a", (8,jaw-8), (28,jaw-8))
    for x in (8,26):
        pygame.draw.rect(art, brass, (x,jaw-8,3,7))
        pygame.draw.rect(art, brass, (x,25,3,4))
    pygame.draw.line(art, "#e0b780", (4,jaw-1), (33,jaw-1))
    pygame.draw.polygon(art, "#42354d", [(15,jaw-3),(19,jaw-6),(23,jaw-3),(19,jaw+1)])
    pygame.draw.line(art, "#68e3d3", (17,jaw-3), (21,jaw-3))
    art.set_at((19,jaw-3), ink)
    return art


def mimic_reveal(surface, rect, icon, age_ms):
    if not 0 <= age_ms < 1000:
        return
    bite = icon == "mimic-bite"
    # Rattle, open and snap; the loot pose holds its mouth open to spit.
    poses = (0,0,1,3,5,1,0,1,0,0) if bite else (0,0,1,2,4,5,4,2,1,0)
    phase = age_ms // 100
    frame = pygame.transform.scale2x(mimic_frame(poses[phase]))
    shake = (2 if (age_ms // 50) % 2 else -2) if phase < 2 else 0
    hop = (0,0,1,6,11,3,0,0,0,0)[phase] if bite else 0
    pos = frame.get_rect(center=(rect.centerx + shake, rect.centery - 13 - hop))
    frame.set_alpha(min(255, (1000-age_ms)*2))
    surface.blit(frame, pos)
    if not bite and 410 <= age_ms < 880:
        t = (age_ms-410)/470
        x = round(rect.centerx + t*25)
        y = round(rect.centery - 10 - 24*sin(t*3.14))
        pygame.draw.ellipse(surface, "#322538", (x-7,y-6,15,13))
        pygame.draw.ellipse(surface, "#c99454", (x-5,y-4,11,9))
        pygame.draw.line(surface, "#ffe3a2", (x-3,y-4), (x+3,y-4), 2)


def event_effect(surface, rect, notice, age_ms, sprites):
    """Draw a bounded, deterministic burst without consuming gameplay randomness."""
    if notice.icon in ("mimic-loot", "mimic-bite"):
        mimic_reveal(surface, rect, notice.icon, age_ms)
        return
    if notice.icon == "mimic" or notice.category == "neutral" or not 0 <= age_ms < 1100:
        return
    progress = age_ms / 1100
    effect = pygame.Surface((180, 180), pygame.SRCALPHA)
    center = pygame.Vector2(90, 90)
    icon = notice.icon or notice.category
    healing = notice.category in ("spring", "medkit") or icon == "herb"
    damage = notice.hp_delta < 0 or notice.supplies_delta < 0
    color = ((255, 114, 93) if damage else (108, 239, 211) if healing
             else (193, 155, 255) if notice.category in ("relic", "altar")
             else (255, 218, 123) if notice.category in ("supply", "construction", "treasure") or icon == "barbed-cache"
             else (145, 190, 220))
    alpha = round(250 * (1 - progress))
    radius = round(42 + 48 * progress)
    pygame.draw.circle(effect, (*color, round(alpha * .34)), center, radius)
    pygame.draw.circle(effect, (*color, alpha), center, radius, 5)
    pygame.draw.circle(effect, (255, 246, 213, round(alpha * .65)), center, max(5, 18 - round(progress * 10)), 3)
    for index in range(16):
        angle = index * tau / 16 + .35
        distance = 20 + progress * (44 + index % 4 * 8)
        point = center + pygame.Vector2(cos(angle), sin(angle)) * distance
        pygame.draw.circle(effect, (*color, alpha), point, max(2, 6 - int(progress * 4)))

    if icon == "dart":
        flight = min(1, age_ms / 340)
        tip = center + pygame.Vector2(-64 + 83 * flight, 40 - 52 * flight)
        pygame.draw.line(effect, (255, 238, 181, alpha), tip + (-42, 27), tip, 8)
        pygame.draw.line(effect, (*color, alpha), tip + (-60, 38), tip + (-10, 7), 3)
        arrow = pygame.transform.scale(sprites["dart"], (58, 58))
        arrow.set_alpha(alpha)
        effect.blit(arrow, arrow.get_rect(center=tip))
    elif icon == "falling-stone":
        for index in range(3):
            fall = min(1, max(0, (age_ms - index * 85) / 300))
            stone = pygame.transform.rotate(pygame.transform.scale(sprites[icon], (46, 46)), index * 23)
            stone.set_alpha(alpha)
            point = (65 + index * 24, 25 + 70 * fall)
            effect.blit(stone, stone.get_rect(center=point))
        impact = min(1, max(0, (age_ms - 260) / 240))
        if impact:
            pygame.draw.circle(effect, (*color, round(alpha * impact)), (90, 112), 34, 5)
            for offset in (-36, -18, 18, 36):
                pygame.draw.line(effect, (*color, alpha), (90, 112), (90 + offset, 126 + abs(offset) // 5), 4)
    elif icon in ("thorn", "barbed-cache"):
        extent = min(1, age_ms / 250)
        for index in range(4):
            angle = tau * index / 4 + .4
            start = center + pygame.Vector2(cos(angle), sin(angle)) * 44
            end = start.lerp(center, extent * .7)
            pygame.draw.line(effect, (*color, alpha), start, end, 7)
            point = start.lerp(end, .55)
            pygame.draw.polygon(effect, (*color, alpha), [point, point + (8, -9), point + (7, 5)])
        if icon == "barbed-cache":
            cache = pygame.transform.scale(sprites[icon], (54, 54))
            cache.set_alpha(alpha)
            effect.blit(cache, cache.get_rect(center=center))
    elif icon == "herb":
        sprig = pygame.transform.scale(sprites[icon], (50, 50))
        sprig.set_alpha(alpha)
        effect.blit(sprig, sprig.get_rect(center=(90, 94 - round(progress * 18))))
    elif notice.category == "supply":
        chest = pygame.transform.scale(sprites["supply"], (54, 54))
        chest.set_alpha(alpha)
        effect.blit(chest, chest.get_rect(center=center))
        for angle in range(0, 360, 45):
            ray = pygame.Vector2(0, -1).rotate(angle)
            pygame.draw.line(effect, (*color, alpha), center + ray * 34, center + ray * 55, 5)
    elif healing:
        for offset in (-22, 0, 22):
            x, y = 90 + offset, 104 - int(progress * 45) + abs(offset) // 2
            pygame.draw.line(effect, (*color, alpha), (x - 6, y), (x + 6, y), 4)
            pygame.draw.line(effect, (*color, alpha), (x, y - 6), (x, y + 6), 4)
    elif notice.category in ("relic", "altar"):
        points = [center + pygame.Vector2(cos(tau * i / 4 + progress), sin(tau * i / 4 + progress)) * 29
                  for i in range(4)]
        pygame.draw.polygon(effect, (*color, alpha), points, 3)
        pygame.draw.line(effect, (*color, alpha), (90, 35), (90, 125), 3)
        if notice.category == "altar":
            for index in range(10):
                travel = progress * (29 + index % 4 * 8)
                x = 90 + sin(index * 2.4 + progress * tau) * (10 + index % 3 * 5)
                y = 97 - travel - index * 2
                pygame.draw.polygon(effect, (229, 197, 255, alpha),
                                    [(x, y - 4), (x + 2, y), (x, y + 4), (x - 2, y)])
        if notice.category == "relic" and "relic" in sprites:
            relic = pygame.transform.scale(sprites["relic"], (54, 54))
            relic.set_alpha(alpha)
            effect.blit(relic, relic.get_rect(center=center))
    elif icon in ("bell", "fog", "monster", "casino", "construction"):
        emblem = pygame.transform.scale(sprites[icon], (40, 40))
        if icon == "bell":
            emblem = pygame.transform.rotate(emblem, 14 * sin(progress * tau * 2))
        elif icon == "casino":
            emblem = pygame.transform.rotate(emblem, (1 - progress) * 24)
        elif icon == "fog":
            for i in range(3):
                x = 45 + int(12 * sin(progress * tau + i))
                pygame.draw.arc(effect, (185, 211, 237, alpha), (x, 60 + i * 15, 82, 18), 0, 3.1, 3)
        emblem.set_alpha(alpha)
        effect.blit(emblem, emblem.get_rect(center=(90, 90 - int(progress * 12))))
    elif notice.category == "guard":
        for offset in (-9, 9):
            pygame.draw.line(effect, (*color, alpha), (65 + offset, 65), (110 + offset, 115), 5)
    surface.blit(effect, effect.get_rect(center=rect.center))


@lru_cache(maxsize=1)
def chest_frames():
    """A brass-bound coffer. The lid pivots back over its fixed rear hinge."""
    frames = []
    for frame, lip in enumerate((15, 12, 9, 7, 7)):
        sprite = pygame.Surface((32, 28), pygame.SRCALPHA)
        pygame.draw.ellipse(sprite, (17, 14, 22, 108), (1, 21, 30, 6))
        pygame.draw.polygon(sprite, "#312331", [(3,12),(27,12),(30,9),(30,20),(26,24),(4,24)])
        pygame.draw.rect(sprite, "#794c38", (4,15,22,8))
        pygame.draw.line(sprite, "#523443", (5,19), (25,19))
        pygame.draw.polygon(sprite, "#d3a66a", [(3,13),(7,9),(30,9),(26,15),(3,15)])
        pygame.draw.polygon(sprite, "#28212e", [(6,13),(8,10),(27,10),(25,13)])
        if frame in (1, 2, 3):
            pygame.draw.line(sprite, "#ffd98a", (9,13), (22,13))
        for x in (6, 22):
            pygame.draw.rect(sprite, "#b08a58", (x,15,3,8))
            sprite.set_at((x,16), "#ffdea2")
            sprite.set_at((x+1,21), "#52404a")
        top = max(1, lip-8)
        lid = [(3,lip),(3,top+4),(7,top),(27,top),(30,top+3),(30,9),(26,lip)]
        pygame.draw.polygon(sprite, "#543643", lid)
        pygame.draw.polygon(sprite, "#956245", [(4,top+4),(8,top+1),(26,top+1),(25,top+4)])
        pygame.draw.lines(sprite, "#302632", True, lid)
        for x in (6,22):
            pygame.draw.lines(sprite, "#dcaf71", False, [(x,lip-1),(x,top+4),(x+3,top+1)], 2)
        pygame.draw.line(sprite, "#edc084", (4,lip), (26,lip))
        pygame.draw.polygon(sprite, "#c19b63", [(12,lip),(15,lip-3),(18,lip),(15,lip+4)])
        pygame.draw.polygon(sprite, "#b086d2", [(13,lip),(15,lip-2),(17,lip),(15,lip+2)])
        sprite.set_at((15,lip-1), "#f3daff")
        frames.append(sprite)
    frames[-1].fill((160, 160, 175, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return tuple(frames)


def event_sprites(objects):
    stone = "#706d87"
    light = "#b6b4c9"
    shade = "#302c40"
    silver = "#d8e1ee"
    sprites = {}
    for name, sprite in (("supply", chest_frames()[0]), ("danger", objects["danger"])):
        sprites[name] = sprite.subsurface(sprite.get_bounding_rect())

    def canvas(name):
        sprites[name] = pygame.Surface((24, 24), pygame.SRCALPHA)
        return sprites[name]

    dart = canvas("dart")
    pygame.draw.line(dart, "#211626", (3, 20), (19, 4), 6)
    pygame.draw.line(dart, "#ffca78", (3, 20), (19, 4), 3)
    pygame.draw.polygon(dart, "#ff795c", [(1, 17), (5, 12), (9, 15), (6, 21), (2, 23)])
    head = [(10, 6), (23, 0), (18, 14), (16, 8)]
    pygame.draw.polygon(dart, "#fff6cb", head)
    pygame.draw.polygon(dart, "#482f39", head, 1)

    slab = canvas("falling-stone")
    for x in (5, 11, 17):
        pygame.draw.line(slab, light, (x, 1), (x, 5), 1)
    pygame.draw.polygon(slab, stone, [(2, 10), (9, 6), (21, 9), (19, 18), (6, 21), (2, 17)])
    pygame.draw.lines(slab, light, False, [(2, 10), (9, 6), (21, 9)], 2)
    pygame.draw.lines(slab, shade, False, [(12, 8), (9, 13), (13, 14), (10, 18)], 2)

    thorn = canvas("thorn")
    stem = [(3, 21), (8, 16), (8, 12), (13, 8), (17, 9), (21, 5)]
    pygame.draw.lines(thorn, "#272034", False, stem, 6)
    pygame.draw.lines(thorn, "#6fa75b", False, stem, 4)
    for base, tip, end in [((6, 17), (1, 8), (9, 13)),
                           ((9, 12), (18, 19), (13, 9)),
                           ((13, 8), (11, 0), (17, 9))]:
        pygame.draw.polygon(thorn, "#de8078", [base, tip, end])
        pygame.draw.line(thorn, "#ffe0ad", base, tip, 2)

    sprites["mimic"] = mimic_frame(0).subsurface(mimic_frame(0).get_bounding_rect())
    cache = canvas("barbed-cache")
    cache.blit(pygame.transform.scale(sprites["supply"], (21, 17)), (1, 4))
    for x in (4, 14):
        wire = [(x+4,5), (x,10), (x+2,16), (x+5,19)]
        pygame.draw.lines(cache, shade, False, wire, 3)
        pygame.draw.lines(cache, silver, False, wire)
        pygame.draw.polygon(cache, "#d79b95", [(x,10),(x-3,6),(x+2,9)])
        pygame.draw.polygon(cache, silver, [(x+2,16),(x+7,14),(x+4,18)])

    herb = canvas("herb")
    pygame.draw.polygon(herb, "#73b98b", [(3, 6), (11, 9), (13, 16), (6, 14)])
    pygame.draw.polygon(herb, "#b3de94", [(12, 12), (14, 5), (22, 2), (20, 9)])
    pygame.draw.lines(herb, "#478069", False, [(7, 22), (12, 15), (15, 10), (19, 6)], 2)
    pygame.draw.line(herb, "#ebcf87", (7, 16), (13, 20), 2)

    gem = canvas("relic")
    pygame.draw.polygon(gem, "#866bc1", [(12, 1), (20, 9), (16, 18), (11, 22), (4, 12), (5, 7)])
    pygame.draw.polygon(gem, "#d3b6ff", [(12, 2), (14, 8), (9, 14), (6, 8)])
    pygame.draw.line(gem, "#514079", (14, 9), (11, 21), 2)

    bell = canvas("bell")
    pygame.draw.circle(bell, "#e6b660", (12, 4), 3, 2)
    pygame.draw.circle(bell, "#ffdb90", (12, 19), 3)
    pygame.draw.polygon(bell, "#9c6139", [(2,18),(5,14),(6,8),(10,5),(15,5),(18,9),(19,14),(22,18),(22,20),(2,20)])
    pygame.draw.polygon(bell, "#edb85e", [(5,16),(8,13),(8,9),(11,7),(14,7),(16,11),(17,16)])
    pygame.draw.line(bell, "#fff0b5", (10,8), (8,13), 2)
    pygame.draw.line(bell, "#ffd88b", (3,18), (20,18), 2)

    fog = canvas("fog")
    for x, y, radius in ((6,12,4),(11,9,6),(17,12,5)):
        pygame.draw.circle(fog, "#718da6", (x,y), radius)
    pygame.draw.arc(fog, "#dbedf5", (6,3,12,12), .4, 2.9, 2)
    for x, y, w in ((2,15,16),(7,18,15),(3,21,10)):
        pygame.draw.line(fog, "#c1d9dd", (x,y), (x+w,y), 2)

    beast = canvas("monster")
    pygame.draw.polygon(beast, "#ad6470", [(1,2),(8,7),(15,7),(22,2),(20,16),(12,22),(4,17)])
    for x in (4, 15):
        pygame.draw.polygon(beast, "#ffe4ad", [(x,12),(x+5,13),(x+3,15)])
    pygame.draw.polygon(beast, "#472e45", [(8,17),(16,17),(12,21)])
    pygame.draw.line(beast, "#e5a19b", (3,5), (6,10), 2)
    pygame.draw.polygon(beast, "#73495c", [(20, 6), (17, 10), (13, 11), (14, 16), (19, 15)])
    pygame.draw.line(beast, "#ffe4ad", (15, 13), (18, 12))
    for x in (8, 15):
        pygame.draw.line(beast, "#dec6aa", (x, 17), (x, 19))

    table = canvas("casino")
    pygame.draw.ellipse(table, "#b38b52", (0,9,24,14))
    pygame.draw.ellipse(table, "#23685d", (1,8,22,12))
    pygame.draw.rect(table, "#bfa9ce", (4,3,10,14), border_radius=2)
    pygame.draw.rect(table, "#fff0d3", (10,6,10,14), border_radius=2)
    pygame.draw.polygon(table, "#ad475c", [(15,8),(18,12),(15,16),(12,12)])

    well = canvas("spring")
    pygame.draw.ellipse(well, "#505362", (1,8,22,14))
    pygame.draw.ellipse(well, "#aca7a0", (1,5,22,13))
    pygame.draw.ellipse(well, "#253f52", (4,7,16,8))
    pygame.draw.ellipse(well, "#58bfb9", (6,9,12,5))
    pygame.draw.line(well, "#c1f5dd", (8,10), (12,10))
    for x in (5,13,20):
        pygame.draw.line(well, "#333547", (x,17), (x,19))

    quiet = canvas("neutral")
    for x,y in ((2,5),(12,5)):
        pygame.draw.polygon(quiet, "#a1b5c3", [(x,y),(x+9,y+4),(x+8,y+10),(x+3,y+7)])
    pygame.draw.line(quiet, "#dfd3ba", (12,9), (12,17), 2)

    for name, asset in (("guard", "patrol-guard"), ("construction", "chisel"), ("medkit", "health")):
        sprite = objects[asset]
        sprites[name] = sprite.subsurface(sprite.get_bounding_rect())
    return sprites


def fit_sprites(sprites, size):
    frame = pygame.Rect(0, 0, size, size)
    return {name: pygame.transform.scale(sprite, sprite.get_rect().fit(frame).size)
            for name, sprite in sprites.items()}
