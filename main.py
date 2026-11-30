"""
SHIFT//ECHO
The building remembers what you forget.

Memory Bridge Edition
Python + Pygame

Install:
    python -m pip install pygame-ce

Run:
    python main.py

Controls:
    WASD       Move
    LEFT/RIGHT Turn
    Mouse      Look (click game window first)
    SPACE      Shift reality
    ESC        Pause / return
    ENTER      Start / continue
"""

import pygame
import math
import sys

pygame.init()

# ---------------- CONFIGURATION ----------------

WIDTH, HEIGHT = 960, 540
FPS = 60
FOV = math.radians(66)
RAYS = 360
MAX_DEPTH = 18
PROJ = (WIDTH / 2) / math.tan(FOV / 2)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("SHIFT//ECHO")
clock = pygame.time.Clock()

FONT = pygame.font.Font(None, 30)
SMALL = pygame.font.Font(None, 21)
BIG = pygame.font.Font(None, 82)

MW = MH = 15

# ---------------- PUZZLE LOCATIONS ----------------

BRIDGE = (10, 9)
SAFE_PLATFORM = (10, 10)
MEMORY_DOOR = (10, 11)
EXIT = (10.5, 12.5)

# ---------------- WORLD GENERATION ----------------

def make_map(echo=False):
    world = [[0] * MW for _ in range(MH)]

    for x in range(MW):
        world[0][x] = 1
        world[MH-1][x] = 1

    for y in range(MH):
        world[y][0] = 1
        world[y][MW-1] = 1

    # Reality-dependent central divider
    for y in range(1, 13):
        if y != 5 and not (echo and y == 9):
            world[y][6] = 1

    # Different openings in each reality
    for x in range(7, 13):
        if x != (8 if echo else 10):
            world[7][x] = 1

    obstacles = [
        (3, 5), (4, 5),
        (10, 3), (11, 3)
    ]

    if echo:
        obstacles += [(4, 11)]
    else:
        obstacles += [(2, 8), (3, 8)]

    for x, y in obstacles:
        world[y][x] = 1

    # Bridge corridor walls
    for y in range(8, 12):
        world[y][9] = 1
        world[y][11] = 1

    return world


WORLDS = [
    make_map(False),
    make_map(True)
]

# ---------------- VISUAL DESIGN ----------------

PALETTES = [
    {
        "sky": (12, 22, 39),
        "floor": (20, 29, 43),
        "wall": (65, 130, 175),
        "glow": (75, 220, 255),
        "accent": (130, 225, 255)
    },
    {
        "sky": (34, 13, 39),
        "floor": (39, 20, 44),
        "wall": (150, 70, 145),
        "glow": (255, 100, 215),
        "accent": (255, 155, 225)
    }
]

# ---------------- GAME STATE ----------------

player = [2.5, 2.5]
angle = 0.0
reality = 0

# 0 = untouched
# 1 = bridge crossed
# 2 = shifted on platform
# 3 = memory door crossed

puzzle_stage = 0

state = "title"
message = ""
message_timer = 0.0
flash = 0.0
mouse_locked = False

memories = [
    [4.5, 2.5, False, "FIRST MEMORY"],
    [10.5, 5.5, False, "THE SILENCE"],
    [4.5, 11.5, False, "THE WAY HOME"]
]

# ---------------- MESSAGE SYSTEM ----------------

def notify(text, duration=2.6):
    global message, message_timer

    message = text
    message_timer = duration


# ---------------- COLLISION ----------------

def base_wall(x, y):
    world = WORLDS[reality]

    ix, iy = int(x), int(y)

    if ix < 0 or iy < 0 or ix >= MW or iy >= MH:
        return True

    return world[iy][ix] == 1


def blocked(x, y):
    ix, iy = int(x), int(y)

    if base_wall(x, y):
        return True

    # Bridge only exists in PRESENT
    if (ix, iy) == BRIDGE and reality != 0:
        return True

    # Memory door only opens after the correct shift
    if (ix, iy) == MEMORY_DOOR:
        return not (
            reality == 1 and puzzle_stage >= 2
        )

    return False


def can_stand(x, y):
    radius = 0.16

    return not (
        blocked(x-radius, y-radius)
        or blocked(x+radius, y-radius)
        or blocked(x-radius, y+radius)
        or blocked(x+radius, y+radius)
    )


def move(dx, dy):
    if can_stand(player[0] + dx, player[1]):
        player[0] += dx

    if can_stand(player[0], player[1] + dy):
        player[1] += dy


def current_tile():
    return int(player[0]), int(player[1])


# ---------------- REALITY SWITCHING ----------------

def shift_reality():
    global reality, flash, puzzle_stage

    destination = 1 - reality

    # Safe platform activates the puzzle
    if (
        current_tile() == SAFE_PLATFORM
        and puzzle_stage == 1
        and reality == 0
    ):
        reality = destination
        puzzle_stage = 2
        flash = 0.35

        notify("ECHO ACCEPTS YOU. THE MEMORY DOOR IS OPEN.")
        return

    # Prevent switching into a wall
    if not can_stand(player[0], player[1]):
        notify("NO STABLE GROUND IN THE OTHER REALITY.")
        return

    reality = destination
    flash = 0.35

    notify(
        "REALITY SHIFTED: "
        + ("PRESENT" if reality == 0 else "ECHO")
    )


# ---------------- PUZZLE PROGRESSION ----------------

def update_puzzle():
    global puzzle_stage

    position = current_tile()

    if position == BRIDGE and reality == 0 and puzzle_stage == 0:
        puzzle_stage = 1
        notify("BRIDGE STABLE. REACH THE QUIET PLATFORM.")

    if (
        position == MEMORY_DOOR
        and reality == 1
        and puzzle_stage == 2
    ):
        puzzle_stage = 3
        notify("MEMORY DOOR CROSSED. THE BUILDING REMEMBERS.")


# ---------------- RESET ----------------

def reset_game():
    global angle, reality, puzzle_stage

    player[:] = [2.5, 2.5]
    angle = 0.0
    reality = 0
    puzzle_stage = 0

    for memory in memories:
        memory[2] = False

    notify(
        "FIND THREE MEMORIES. THEN SOLVE THE MEMORY BRIDGE.",
        4
    )


# ---------------- 3D RAYCASTING ----------------

def cast_walls():
    palette = PALETTES[reality]

    screen.fill(palette["sky"])

    pygame.draw.rect(
        screen,
        palette["floor"],
        (0, HEIGHT//2, WIDTH, HEIGHT//2)
    )

    zbuffer = []

    start_angle = angle - FOV/2
    ray_step = FOV/RAYS
    column_width = WIDTH/RAYS

    for ray in range(RAYS):

        ray_angle = start_angle + ray*ray_step

        dx = math.cos(ray_angle)
        dy = math.sin(ray_angle)

        map_x = int(player[0])
        map_y = int(player[1])

        delta_x = abs(1/dx) if abs(dx) > 1e-9 else 1e30
        delta_y = abs(1/dy) if abs(dy) > 1e-9 else 1e30

        step_x = 1 if dx >= 0 else -1
        step_y = 1 if dy >= 0 else -1

        side_x = (
            (map_x+1-player[0])*delta_x
            if step_x > 0
            else (player[0]-map_x)*delta_x
        )

        side_y = (
            (map_y+1-player[1])*delta_y
            if step_y > 0
            else (player[1]-map_y)*delta_y
        )

        side = 0
        distance = MAX_DEPTH

        for _ in range(100):

            if side_x < side_y:
                side_x += delta_x
                map_x += step_x
                side = 0

            else:
                side_y += delta_y
                map_y += step_y
                side = 1

            if (
                map_x < 0 or map_y < 0
                or map_x >= MW or map_y >= MH
            ):
                distance = MAX_DEPTH
                break

            if blocked(map_x+0.5, map_y+0.5):
                distance = (
                    side_x-delta_x
                    if side == 0
                    else side_y-delta_y
                )
                break

        distance = max(
            0.05,
            distance * math.cos(angle-ray_angle)
        )

        zbuffer.append(distance)

        wall_height = min(
            HEIGHT*2,
            int(PROJ/distance)
        )

        top = HEIGHT//2-wall_height//2

        brightness = max(
            0.16,
            1-distance/14
        )

        if side:
            brightness *= 0.72

        color = tuple(
            int(c*brightness)
            for c in palette["wall"]
        )

        x = int(ray*column_width)

        pygame.draw.rect(
            screen,
            color,
            (
                x,
                top,
                math.ceil(column_width)+1,
                wall_height
            )
        )

        if distance < 7 and ray % 24 == 0:
            pygame.draw.line(
                screen,
                palette["glow"],
                (x, top),
                (x, top+wall_height),
                1
            )

    return zbuffer


# ---------------- OBJECT PROJECTION ----------------

def project(x, y, zbuffer, color, size=0.4, doorway=False):

    dx = x-player[0]
    dy = y-player[1]

    distance = math.hypot(dx, dy)

    if distance < 0.12:
        return

    object_angle = math.atan2(dy, dx)-angle

    object_angle = (
        object_angle+math.pi
    ) % math.tau-math.pi

    if abs(object_angle) > FOV/2+0.2:
        return

    depth = distance*math.cos(object_angle)

    if depth <= 0:
        return

    sx = int(WIDTH/2 + math.tan(object_angle)*PROJ)

    if not 0 <= sx < WIDTH:
        return

    ray = min(
        RAYS-1,
        int(sx/WIDTH*RAYS)
    )

    if depth > zbuffer[ray]+0.12:
        return

    radius = max(
        3,
        int(PROJ*size/depth*0.20)
    )

    cy = HEIGHT//2

    if doorway:

        rect = pygame.Rect(
            sx-radius,
            cy-2*radius,
            2*radius,
            4*radius
        )

        pygame.draw.rect(
            screen,
            color,
            rect,
            4,
            border_radius=7
        )

        pygame.draw.rect(
            screen,
            (255,255,255),
            rect.inflate(-radius//2, -radius//2),
            1,
            border_radius=5
        )

    else:

        pygame.draw.circle(
            screen,
            tuple(c//4 for c in color),
            (sx,cy),
            radius*2
        )

        pygame.draw.circle(
            screen,
            color,
            (sx,cy),
            radius
        )

        pygame.draw.circle(
            screen,
            (255,255,255),
            (sx-radius//3,cy-radius//3),
            max(2,radius//4)
        )


def draw_objects(zbuffer):

    palette = PALETTES[reality]

    for x,y,taken,_name in memories:
        if not taken:
            project(x,y,zbuffer,palette["glow"],0.38)

    # Bridge marker
    project(
        10.5,9.5,zbuffer,
        (90,235,255) if reality == 0 else (70,45,75),
        0.65
    )

    # Safe platform
    project(
        10.5,10.5,zbuffer,
        (235,220,155),
        0.45
    )

    # Door
    if puzzle_stage >= 2 and reality == 1:
        project(
            10.5,11.5,zbuffer,
            (255,130,225),
            0.9,
            True
        )

    # Final exit
    if all(m[2] for m in memories) and puzzle_stage >= 3:
        project(
            EXIT[0],EXIT[1],zbuffer,
            (255,230,145),
            1.0,
            True
        )


# ---------------- MINIMAP ----------------

def draw_minimap():

    scale = 8
    ox = WIDTH-MW*scale-18
    oy = 78

    pygame.draw.rect(
        screen,
        (5,8,18),
        (ox-4,oy-4,MW*scale+8,MH*scale+8)
    )

    palette = PALETTES[reality]

    for y in range(MH):
        for x in range(MW):

            if blocked(x+0.5,y+0.5):
                pygame.draw.rect(
                    screen,
                    palette["wall"],
                    (
                        ox+x*scale,
                        oy+y*scale,
                        scale-1,
                        scale-1
                    )
                )

    for x,y,taken,_ in memories:
        if not taken:
            pygame.draw.circle(
                screen,
                (255,225,120),
                (ox+int(x*scale),oy+int(y*scale)),
                2
            )

    pygame.draw.circle(
        screen,
        (255,255,255),
        (
            ox+int(player[0]*scale),
            oy+int(player[1]*scale)
        ),
        3
    )


# ---------------- HUD ----------------

def draw_hud():

    palette = PALETTES[reality]

    header = pygame.Surface(
        (WIDTH,58),
        pygame.SRCALPHA
    )

    header.fill((0,0,0,115))
    screen.blit(header,(0,0))

    screen.blit(
        FONT.render(
            "SHIFT//ECHO",
            True,
            (240,245,255)
        ),
        (20,15)
    )

    screen.blit(
        FONT.render(
            "PRESENT" if reality == 0 else "ECHO",
            True,
            palette["accent"]
        ),
        (220,15)
    )

    count = sum(m[2] for m in memories)

    screen.blit(
        SMALL.render(
            f"MEMORIES {count}/3",
            True,
            (245,245,250)
        ),
        (WIDTH-150,HEIGHT-34)
    )

    pygame.draw.circle(
        screen,
        (245,245,255),
        (WIDTH//2,HEIGHT//2),
        5,
        1
    )

    if message_timer > 0:

        text = SMALL.render(
            message,
            True,
            (255,255,255)
        )

        box = pygame.Rect(
            WIDTH//2-text.get_width()//2-14,
            HEIGHT-86,
            text.get_width()+28,
            34
        )

        pygame.draw.rect(
            screen,
            (5,8,18),
            box,
            border_radius=7
        )

        screen.blit(
            text,
            (box.x+14,box.y+8)
        )

    hint = SMALL.render(
        "WASD MOVE | ARROWS TURN | SPACE SHIFT | ESC PAUSE",
        True,
        (175,190,210)
    )

    screen.blit(hint,(18,HEIGHT-25))


# ---------------- TITLE ----------------

def title_screen():

    screen.fill((8,12,25))

    pygame.draw.rect(
        screen,
        (65,210,250),
        (WIDTH//2-145,155,110,245),
        3
    )

    pygame.draw.rect(
        screen,
        (240,100,210),
        (WIDTH//2+35,155,110,245),
        3
    )

    title = BIG.render(
        "SHIFT//ECHO",
        True,
        (240,245,255)
    )

    screen.blit(
        title,
        title.get_rect(center=(WIDTH//2,80))
    )

    subtitle = FONT.render(
        "THE BUILDING REMEMBERS WHAT YOU FORGET.",
        True,
        (155,195,220)
    )

    screen.blit(
        subtitle,
        subtitle.get_rect(center=(WIDTH//2,435))
    )

    prompt = FONT.render(
        "PRESS ENTER TO BEGIN",
        True,
        (255,220,145)
    )

    screen.blit(
        prompt,
        prompt.get_rect(center=(WIDTH//2,495))
    )


# ---------------- ENDING ----------------

def ending_screen():

    screen.fill((8,11,23))

    title = BIG.render(
        "YOU REMEMBER.",
        True,
        (255,230,165)
    )

    screen.blit(
        title,
        title.get_rect(center=(WIDTH//2,165))
    )

    lines = [
        "The building was never keeping you inside.",
        "It was keeping your memories safe.",
        "",
        "SHIFT//ECHO — END",
        "ENTER: PLAY AGAIN   ESC: QUIT"
    ]

    for i,line in enumerate(lines):

        text = FONT.render(
            line,
            True,
            (215,225,240)
        )

        screen.blit(
            text,
            text.get_rect(
                center=(WIDTH//2,270+i*39)
            )
        )


# ---------------- MAIN LOOP ----------------

def main():

    global state
    global angle
    global message_timer
    global flash
    global mouse_locked

    running = True

    while running:

        dt = min(
            clock.tick(FPS)/1000,
            0.05
        )

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:

                    if state == "playing":

                        state = "paused"

                        pygame.event.set_grab(False)
                        pygame.mouse.set_visible(True)
                        mouse_locked = False

                    elif state == "paused":

                        state = "title"

                    else:

                        running = False

                elif event.key == pygame.K_RETURN:

                    if state in ("title","ending"):

                        reset_game()
                        state = "playing"

                    elif state == "paused":

                        state = "playing"

                elif (
                    event.key == pygame.K_SPACE
                    and state == "playing"
                ):

                    shift_reality()

            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and state == "playing"
            ):

                pygame.event.set_grab(True)
                pygame.mouse.set_visible(False)
                pygame.mouse.get_rel()
                mouse_locked = True

            elif (
                event.type == pygame.MOUSEMOTION
                and state == "playing"
                and mouse_locked
            ):

                angle += event.rel[0]*0.003

        # ---------------- GAMEPLAY ----------------

        if state == "playing":

            keys = pygame.key.get_pressed()

            if keys[pygame.K_LEFT]:
                angle -= 1.8*dt

            if keys[pygame.K_RIGHT]:
                angle += 1.8*dt

            forward = (
                int(keys[pygame.K_w])
                - int(keys[pygame.K_s])
            )

            strafe = (
                int(keys[pygame.K_d])
                - int(keys[pygame.K_a])
            )

            if forward or strafe:

                length = math.hypot(
                    forward,
                    strafe
                )

                forward /= length
                strafe /= length

                speed = 2.25*dt

                dx = (
                    math.cos(angle)*forward
                    - math.sin(angle)*strafe
                )*speed

                dy = (
                    math.sin(angle)*forward
                    + math.cos(angle)*strafe
                )*speed

                move(dx,dy)

            # Puzzle progression
            update_puzzle()

            # Collect memories
            for item in memories:

                if not item[2]:

                    distance = math.hypot(
                        player[0]-item[0],
                        player[1]-item[1]
                    )

                    if distance < 0.52:

                        item[2] = True

                        notify(
                            "MEMORY RESTORED: "+item[3]
                        )

            # Final exit
            if all(m[2] for m in memories) and puzzle_stage >= 3:

                distance = math.hypot(
                    player[0]-EXIT[0],
                    player[1]-EXIT[1]
                )

                if distance < 0.8:

                    state = "ending"

                    pygame.event.set_grab(False)
                    pygame.mouse.set_visible(True)
                    mouse_locked = False

            message_timer -= dt
            flash = max(0,flash-dt)

            zbuffer = cast_walls()

            draw_objects(zbuffer)
            draw_minimap()
            draw_hud()

            if flash > 0:

                overlay = pygame.Surface(
                    (WIDTH,HEIGHT),
                    pygame.SRCALPHA
                )

                overlay.fill(
                    (
                        *PALETTES[reality]["glow"],
                        int(105*flash/0.35)
                    )
                )

                screen.blit(overlay,(0,0))

        # ---------------- OTHER SCREENS ----------------

        elif state == "title":

            title_screen()

        elif state == "paused":

            zbuffer = cast_walls()
            draw_objects(zbuffer)
            draw_hud()

            shade = pygame.Surface(
                (WIDTH,HEIGHT),
                pygame.SRCALPHA
            )

            shade.fill((0,0,0,175))
            screen.blit(shade,(0,0))

            title = BIG.render(
                "PAUSED",
                True,
                (255,255,255)
            )

            screen.blit(
                title,
                title.get_rect(
            
