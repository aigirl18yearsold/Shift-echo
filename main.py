"""
SHIFT//ECHO
The building remembers what you forget.

A first-person reality-shifting puzzle game.
Built with Python + Pygame.

Controls:
WASD       Move
Arrow keys Turn
Mouse      Look
SPACE      Shift reality
ESC        Pause / return
ENTER      Start / restart
"""

import pygame
import math
import sys

pygame.init()

# ---------------- CONFIGURATION ----------------

WIDTH, HEIGHT = 1000, 600
FPS = 60
FOV = math.radians(66)
RAYS = 400
MAX_DEPTH = 20

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("SHIFT//ECHO")
clock = pygame.time.Clock()

FONT = pygame.font.Font(None, 30)
SMALL = pygame.font.Font(None, 22)
TITLE = pygame.font.Font(None, 100)

# ---------------- WORLDS ----------------

W = H = 15

def create_world(echo=False):
    world = [[0] * W for _ in range(H)]

    for x in range(W):
        world[0][x] = world[H-1][x] = 1

    for y in range(H):
        world[y][0] = world[y][W-1] = 1

    # The dividing wall has different openings
    for y in range(1, 13):
        if y != (9 if echo else 5):
            world[y][6] = 1

    # A second wall creates a reality-dependent route
    for x in range(7, 13):
        if x != (8 if echo else 10):
            world[7][x] = 1

    # Architectural fragments
    obstacles = [
        (3, 5), (4, 5),
        (10, 3), (11, 3)
    ]

    if echo:
        obstacles += [(9, 10), (10, 10)]
    else:
        obstacles += [(2, 8), (3, 8)]

    for x, y in obstacles:
        world[y][x] = 1

    return world


WORLDS = [create_world(), create_world(True)]

PALETTES = [
    {
        "sky": (12, 22, 40),
        "floor": (19, 29, 43),
        "wall": (65, 130, 175),
        "glow": (75, 220, 255),
        "accent": (115, 220, 255)
    },
    {
        "sky": (34, 13, 38),
        "floor": (39, 20, 43),
        "wall": (150, 70, 145),
        "glow": (255, 100, 215),
        "accent": (255, 150, 225)
    }
]

# ---------------- GAME DATA ----------------

player = [2.5, 2.5]
angle = 0.0
reality = 0

memories = [
    [4.5, 2.5, False],
    [10.5, 5.5, False],
    [4.5, 11.5, False]
]

EXIT = (11.5, 11.5)

state = "title"
message = ""
message_time = 0
flash = 0
mouse_active = False


def notify(text, duration=2.5):
    global message, message_time
    message = text
    message_time = duration


def wall(x, y, world=None):
    world = WORLDS[reality] if world is None else world
    x, y = int(x), int(y)

    if x < 0 or y < 0 or x >= W or y >= H:
        return True

    return world[y][x] == 1


def can_move(x, y):
    r = 0.17
    return not (
        wall(x-r, y-r) or wall(x+r, y-r)
        or wall(x-r, y+r) or wall(x+r, y+r)
    )


def move(dx, dy):
    if can_move(player[0] + dx, player[1]):
        player[0] += dx

    if can_move(player[0], player[1] + dy):
        player[1] += dy


def shift():
    global reality, flash

    destination = 1 - reality

    if not wall(player[0], player[1], WORLDS[destination]):
        reality = destination
        flash = 0.35

        name = "ECHO" if reality else "PRESENT"
        notify("REALITY SHIFTED: " + name)

    else:
        notify("THIS PLACE DOES NOT EXIST IN THE OTHER REALITY.")


def reset():
    global reality, angle

    player[:] = [2.5, 2.5]
    angle = 0
    reality = 0

    for memory in memories:
        memory[2] = False

    notify("Three memories are waiting for you.", 4)


# ---------------- 3D RENDERING ----------------

def render_world():
    palette = PALETTES[reality]

    screen.fill(palette["sky"])
    pygame.draw.rect(
        screen, palette["floor"],
        (0, HEIGHT // 2, WIDTH, HEIGHT // 2)
    )

    world = WORLDS[reality]
    zbuffer = []

    ray_start = angle - FOV / 2
    ray_step = FOV / RAYS
    column_width = WIDTH / RAYS

    for ray in range(RAYS):
        ray_angle = ray_start + ray * ray_step

        dx = math.cos(ray_angle)
        dy = math.sin(ray_angle)

        map_x = int(player[0])
        map_y = int(player[1])

        delta_x = abs(1 / dx) if dx else 1e30
        delta_y = abs(1 / dy) if dy else 1e30

        step_x = 1 if dx >= 0 else -1
        step_y = 1 if dy >= 0 else -1

        side_x = (
            (map_x + 1 - player[0]) * delta_x
            if step_x > 0 else
            (player[0] - map_x) * delta_x
        )

        side_y = (
            (map_y + 1 - player[1]) * delta_y
            if step_y > 0 else
            (player[1] - map_y) * delta_y
        )

        side = 0

        for _ in range(80):
            if side_x < side_y:
                side_x += delta_x
                map_x += step_x
                side = 0
            else:
                side_y += delta_y
                map_y += step_y
                side = 1

            if wall(map_x, map_y, world):
                break

        distance = side_x - delta_x if side == 0 else side_y - delta_y

        distance *= math.cos(angle - ray_angle)
        distance = max(0.05, distance)

        zbuffer.append(distance)

        height = min(HEIGHT * 2, int(HEIGHT / distance))
        top = HEIGHT // 2 - height // 2

        brightness = max(0.15, 1 - distance / 15)

        if side:
            brightness *= 0.72

        base = palette["wall"]

        color = tuple(
            int(channel * brightness)
            for channel in base
        )

        x = int(ray * column_width)

        pygame.draw.rect(
            screen,
            color,
            (x, top, math.ceil(column_width) + 1, height)
        )

        if distance < 8 and ray % 25 == 0:
            pygame.draw.line(
                screen, palette["glow"],
                (x, top), (x, top + height), 1
            )

    return zbuffer


# ---------------- OBJECT PROJECTION ----------------

def render_object(x, y, zbuffer, color, size=0.4, exit_object=False):
    dx = x - player[0]
    dy = y - player[1]

    distance = math.hypot(dx, dy)

    if distance < 0.1:
        return

    object_angle = math.atan2(dy, dx) - angle

    object_angle = (
        object_angle + math.pi
    ) % (2 * math.pi) - math.pi

    if abs(object_angle) > FOV / 2 + 0.15:
        return

    depth = distance * math.cos(object_angle)

    if depth <= 0:
        return

    sx = int(
        WIDTH / 2 +
        math.tan(object_angle) * WIDTH / (2 * math.tan(FOV / 2))
    )

    if not 0 <= sx < WIDTH:
        return

    ray = min(RAYS - 1, int(sx / WIDTH * RAYS))

    if depth > zbuffer[ray] + 0.15:
        return

    radius = max(3, int(HEIGHT * size / depth * 0.22))
    cy = HEIGHT // 2

    if exit_object:
        rect = pygame.Rect(
            sx - radius,
            cy - radius * 2,
            radius * 2,
            radius * 4
        )

        pygame.draw.rect(
            screen, color, rect, 4, border_radius=8
        )

        pygame.draw.rect(
            screen, (255, 255, 255),
            rect.inflate(-radius, -radius),
            1, border_radius=5
        )

    else:
        pygame.draw.circle(
            screen,
            tuple(c // 4 for c in color),
            (sx, cy), radius * 2
        )

        pygame.draw.circle(
            screen, color, (sx, cy), radius
        )

        pygame.draw.circle(
            screen, (255, 255, 255),
            (sx-radius//3, cy-radius//3),
            max(2, radius//4)
        )


def render_objects(zbuffer):
    palette = PALETTES[reality]

    for x, y, collected in memories:
        if not collected:
            render_object(x, y, zbuffer, palette["glow"])

    if all(memory[2] for memory in memories):
        render_object(
            EXIT[0], EXIT[1], zbuffer,
            (255, 225, 145), 1.0, True
        )


# ---------------- INTERFACE ----------------

def render_hud():
    palette = PALETTES[reality]

    overlay = pygame.Surface((WIDTH, 65), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 115))
    screen.blit(overlay, (0, 0))

    screen.blit(
        FONT.render("SHIFT//ECHO", True, (240, 245, 255)),
        (22, 18)
    )

    world_name = "PRESENT" if reality == 0 else "ECHO"

    screen.blit(
        FONT.render(world_name, True, palette["accent"]),
        (245, 18)
    )

    count = sum(m[2] for m in memories)

    screen.blit(
        SMALL.render(f"MEMORIES: {count}/3", True, (255, 255, 255)),
        (WIDTH - 155, HEIGHT - 35)
    )

    # Crosshair
    pygame.draw.circle(
        screen, (240, 245, 255),
        (WIDTH // 2, HEIGHT // 2), 5, 1
    )

    # Message
    if message_time > 0:
        text = SMALL.render(message, True, (255, 255, 255))

        pygame.draw.rect(
            screen, (10, 12, 25),
            (WIDTH//2-text.get_width()//2-15,
             HEIGHT-95, text.get_width()+30, 38),
            border_radius=8
        )

        screen.blit(
            text,
            (WIDTH//2-text.get_width()//2, HEIGHT-84)
        )

    controls = SMALL.render(
        "WASD MOVE  |  ARROWS LOOK  |  SPACE SHIFT  |  ESC PAUSE",
        True, (175, 190, 210)
    )

    screen.blit(controls, (20, HEIGHT - 30))


def render_minimap():
    scale = 9
    ox = WIDTH - W * scale - 20
    oy = 85

    pygame.draw.rect(
        screen, (8, 12, 25),
        (ox-5, oy-5, W*scale+10, H*scale+10)
    )

    palette = PALETTES[reality]

    for y in range(H):
        for x in range(W):
            if WORLDS[reality][y][x]:
                pygame.draw.rect(
                    screen, palette["wall"],
                    (ox+x*scale, oy+y*scale, scale-1, scale-1)
                )

    for x, y, collected in memories:
        if not collected:
            pygame.draw.circle(
                screen, (255, 230, 120),
                (ox+int(x*scale), oy+int(y*scale)), 2
            )

    pygame.draw.circle(
        screen, (255, 255, 255),
        (ox+int(player[0]*scale), oy+int(player[1]*scale)), 3
    )


# ---------------- SCREENS ----------------

def title_screen():
    screen.fill((8, 12, 25))

    pygame.draw.rect(
        screen, (55, 190, 235),
        (WIDTH//2-145, 160, 110, 250), 3
    )

    pygame.draw.rect(
        screen, (220, 85, 190),
        (WIDTH//2+35, 160, 110, 250), 3
    )

    title = TITLE.render("SHIFT//ECHO", True, (240, 245, 255))

    screen.blit(
        title, title.get_rect(center=(WIDTH//2, 90))
    )

    subtitle = FONT.render(
        "THE BUILDING REMEMBERS WHAT YOU FORGET.",
        True, (155, 195, 220)
    )

    screen.blit(
        subtitle,
        subtitle.get_rect(center=(WIDTH//2, 445))
    )

    prompt = FONT.render(
        "PRESS ENTER TO BEGIN",
        True, (255, 220, 145)
    )

    screen.blit(
        prompt,
        prompt.get_rect(center=(WIDTH//2, 510))
    )


def ending_screen():
    screen.fill((9, 12, 25))

    title = TITLE.render("YOU REMEMBER.", True, (255, 230, 165))

    screen.blit(
        title, title.get_rect(center=(WIDTH//2, 175))
    )

    lines = [
        "The building was never keeping you inside.",
        "It was keeping your memories safe.",
        "",
        "Thank you for playing SHIFT//ECHO.",
        "PRESS ENTER TO PLAY AGAIN"
    ]

    for i, line in enumerate(lines):
        text = FONT.render(line, True, (215, 225, 240))

        screen.blit(
            text,
            text.get_rect(center=(WIDTH//2, 280+i*42))
        )


# ---------------- MAIN LOOP ----------------

def main():
    global angle, state, message_time, flash

    running = True

    while running:
        dt = min(clock.tick(FPS) / 1000, 0.05)

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:

                    if state == "playing":
                        state = "paused"
                        pygame.event.set_grab(False)
                        pygame.mouse.set_visible(True)

                    elif state == "paused":
                        state = "title"

                    else:
                        running = False

                if event.key == pygame.K_RETURN:

                    if state in ("title", "ending"):
                        reset()
                        state = "playing"

                    elif state == "paused":
                        state = "playing"

                if state == "playing" and event.key == pygame.K_SPACE:
                    shift()

            if event.type == pygame.MOUSEBUTTONDOWN and state == "playing":
                pygame.event.set_grab(True)
                pygame.mouse.set_visible(False)
                pygame.mouse.get_rel()

            if event.type == pygame.MOUSEMOTION and state == "playing":
                if pygame.event.get_grab():
                    angle += event.rel[0] * 0.003

        if state == "playing":

            keys = pygame.key.get_pressed()

            if keys[pygame.K_LEFT]:
                angle -= 1.8 * dt

            if keys[pygame.K_RIGHT]:
                angle += 1.8 * dt

            forward = (
                int(keys[pygame.K_w]) -
                int(keys[pygame.K_s])
            )

            strafe = (
                int(keys[pygame.K_d]) -
                int(keys[pygame.K_a])
            )

            if forward or strafe:
                length = math.hypot(forward, strafe)
                forward /= length
                strafe /= length

                speed = 2.3 * dt

                dx = (
                    math.cos(angle)*forward -
                    math.sin(angle)*strafe
                ) * speed

                dy = (
                    math.sin(angle)*forward +
                    math.cos(angle)*strafe
                ) * speed

                move(dx, dy)

            # Collect memories
            for memory in memories:
                if not memory[2]:
                    distance = math.hypot(
                        player[0]-memory[0],
                        player[1]-memory[1]
                    )

                    if distance < 0.55:
                        memory[2] = True
                        notify("MEMORY RESTORED.")

            # Reveal and unlock the exit
            if all(memory[2] for memory in memories):
                distance = math.hypot(
                    player[0]-EXIT[0],
                    player[1]-EXIT[1]
                )

                if distance < 0.8:
                    state = "ending"
                    pygame.event.set_grab(False)
                    pygame.mouse.set_visible(True)

            message_time -= dt
            flash = max(0, flash-dt)

            zbuffer = render_world()
            render_objects(zbuffer)
            render_minimap()
            render_hud()

            # Reality-shift flash
            if flash > 0:
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill(
                    (*PALETTES[reality]["glow"],
                     int(110 * flash / 0.35))
                )
                screen.blit(overlay, (0, 0))

        elif state == "title":
            title_screen()

        elif state == "paused":
            zbuffer = render_world()
            render_objects(zbuffer)
            render_hud()

            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 175))
            screen.blit(overlay, (0, 0))

            text = TITLE.render("PAUSED", True, (255, 255, 255))
            screen.blit(text, text.get_rect(center=(WIDTH//2, HEIGHT//2)))

            hint = FONT.render("ENTER TO CONTINUE", True, (200, 215, 235))
            screen.blit(hint, hint.get_rect(center=(WIDTH//2, HEIGHT//2+65)))

        elif state == "ending":
            ending_screen()

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
