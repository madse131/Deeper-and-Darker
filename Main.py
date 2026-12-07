import pygame as pg
import os
import Player
import UI
import math
pg.init()
os.chdir(os.path.dirname(os.path.abspath(__file__)))


# Player attributes
player_height = 520
player_width = 520
player_health = 3
hurt_timer = 0      # cooldown på miste egen liv
torch_fuel = 100
max_torch_fuel = 100

MOVEMENT_SPEED = 5
diagonal_movement_speed = MOVEMENT_SPEED*math.sqrt(2)/2

# Map / tiles
TILE = 64            # en tile i verden, i piksler
MAP_TILES = 200      # 200 x 200 tiles
MAP_SIZE = TILE * MAP_TILES   # 6400
HITBOX = 64          # spillerens kollisjonsboks (verdenspiksler)
WALL_ALPHA = 200     # 0 = usynlig, 255 = helt svart
FLOOR_SIZE = 6400

# Display osv
screen = pg.display.set_mode((0,0),pg.FULLSCREEN)
pg.mouse.set_visible(False)                         # Gjemmer musa slik at bare egen vises.
pg.display.set_caption("Deeper and Darker")
icon = pg.image.load("Assets/DaD Boss Awake.png") # icon
pg.display.set_icon(icon)                       # display icon
# Game rules?
FPS = 60
run = True
game_objects = []

clock = pg.time.Clock()

# FUNKSJONER:
def actions():
    global run, target_angle, torch_fuel
    events = pg.event.get()
    keys = pg.key.get_pressed()
    mouse_buttons = pg.mouse.get_pressed()
    mouse_pos = pg.mouse.get_pos()
    mouse_x = mouse_pos[0] - screen.size[0]//2
    mouse_y = mouse_pos[1] - screen.size[1]//2
    target_angle = math.degrees(math.atan2(mouse_y, mouse_x)) * -1 - 90 
    current_angle = player.player_sprite_angle 
    angle_difference = (target_angle - current_angle + 180) % 360 - 180 
    player.player_sprite_angle += angle_difference * 0.15 #Interpolering for smooth rotasjon

    # bevegelse (bare etter at spillet har startet)
    if start.game_started:
        dx = (keys[pg.K_d] - keys[pg.K_a])
        dy = (keys[pg.K_s] - keys[pg.K_w])
        if dx and dy:
            dx *= diagonal_movement_speed
            dy *= diagonal_movement_speed
        else:
            dx *= MOVEMENT_SPEED
            dy *= MOVEMENT_SPEED
        player.move(dx, dy)
        gorc.move()
        gorc.hurt_player()

    #system shutdown
    if keys[pg.K_ESCAPE]:
        run = False
    
    if start.game_started and torch_fuel > 0: #Torch fuel går sakte ned mens man spiller
        torch_fuel -= 0.01 # HVOR FORT DEN GÅR NED

    if start.game_started and not start.game_over:
        if player_health <= 0 or torch_fuel <= 0:
            start.game_over = True

    for event in events:
        if event.type == pg.QUIT:
            run = False

        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if not player.attacking and start.game_started:
                player.attacking = True
                player.current_frame = 0
                player.animation_timer = 0
                player.has_hit = False
        


def draw():
    global screen, game_objects

    start.visibility_radius = int(torch_fuel * 5) 

    if not start.title_screen_true and start.game_started:
        for object in game_objects:
            object.draw()

    if start.game_started:
        start.darkness.fill((0, 0, 0, 255))

        if start.visibility_radius > 0:
            for radius in range(start.visibility_radius, 0, -2):
                alpha = int(255 * (radius / start.visibility_radius) ** 4)
                center = (screen.get_width() // 2, screen.get_height() // 2)

                pg.draw.circle(start.darkness, (0, 0, 0, alpha), center, radius)

    if start.game_started:
        gorc.draw()

    start.draw()


    start.draw

    pg.display.update()


# KLASSER
class TileMap:
    """Kollisjonsgrid laget fra en 200x200 px maske (1 piksel = 1 tile).
    Svarte piksler = vegg. Veggene tegnes som halvgjennomsiktig svart."""

    def __init__(self):
        self.grid = [[False]*MAP_TILES for _ in range(MAP_TILES)]  # grid[rad][kolonne]

        self.gorc_spawns = []
        self.fuel_spawns = []
        self.health_spawns = []

        try:
            mask = pg.image.load("Assets/Wall mask.png").convert_alpha()
            for col in range(min(MAP_TILES, mask.get_width())):
                for row in range(min(MAP_TILES, mask.get_height())):
                    r, g, b, a = mask.get_at((col, row))
                    if a == 0:
                        continue

                    x = col * TILE   # posisjonen i verdenen
                    y = row * TILE

                    if r + g + b < 60:                      # svart = vegg
                        self.grid[row][col] = True
                    elif r > 200 and g < 60 and b < 60:     # rød = gorc
                        self.gorc_spawns.append((x, y))
                    elif r > 200 and g > 200 and b < 60:    # gul = fuel
                        self.fuel_spawns.append((x, y))
                    elif g > 200 and r < 60 and b < 60:     # grønn = health pot
                        self.health_spawns.append((x, y))
        except FileNotFoundError:
            # Ingen maske enda: lag bare en ramme rundt kanten
            for i in range(MAP_TILES):
                self.grid[0][i] = self.grid[MAP_TILES-1][i] = True
                self.grid[i][0] = self.grid[i][MAP_TILES-1] = True

        # Én halvgjennomsiktig svart tile (SRCALPHA gir per-piksel alpha)
        self.wall_tile = pg.Surface((TILE, TILE), pg.SRCALPHA)
        self.wall_tile.fill((0, 0, 0, WALL_ALPHA))

    def is_wall(self, col, row):
        if col < 0 or row < 0 or col >= MAP_TILES or row >= MAP_TILES:
            return True   # utenfor kartet teller som vegg
        return self.grid[row][col]

    def nearby_walls(self, rect):
        c0, c1 = rect.left // TILE, rect.right // TILE
        r0, r1 = rect.top // TILE, rect.bottom // TILE
        return [pg.Rect(c*TILE, r*TILE, TILE, TILE)
                for c in range(c0, c1 + 1)
                for r in range(r0, r1 + 1)
                if self.is_wall(c, r)]

    def draw(self, cam_x, cam_y):
        # tegn bare tiles som er synlige på skjermen
        w, h = screen.get_size()
        first_col = max(0, int(-cam_x // TILE))
        last_col  = min(MAP_TILES, int((-cam_x + w) // TILE) + 1)
        first_row = max(0, int(-cam_y // TILE))
        last_row  = min(MAP_TILES, int((-cam_y + h) // TILE) + 1)

        for row in range(first_row, last_row):
            for col in range(first_col, last_col):
                if self.grid[row][col]:
                    screen.blit(self.wall_tile, (col*TILE + cam_x, row*TILE + cam_y))


class GameObject:
    def __init__(self, x_pos=screen.size[0]//2-player_width//2, y_pos=screen.size[1]//2-player_height//2):
        global map_sprite
        self.x_size = player_width #piksler
        self.y_size = player_height  #piksler

        self.x_pos = x_pos
        self.y_pos = y_pos

        self.rect = pg.Rect(self.x_pos+self.x_size/2-55,self.y_pos+self.y_size/2-55,self.x_size/5, self.y_size/5) # fiks
        self.player_sprite_angle = 0

        self.player_sprite = pg.image.load("Assets/Player sprite.png")
        self.player_sprite = pg.transform.scale(self.player_sprite,(player_height, player_width))

        self.map_sprite = pg.image.load("Assets/Untitled.png")
        self.map_sprite = pg.transform.scale(self.map_sprite,(FLOOR_SIZE, FLOOR_SIZE))

        # Spillerens posisjon i VERDENEN (midt på kartet). Kameraet følger denne.
        self.world_x = MAP_SIZE // 2
        self.world_y = MAP_SIZE // 2
        self.map_sprite_x_pos = screen.size[0]//2 - self.world_x
        self.map_sprite_y_pos = screen.size[1]//2 - self.world_y

        self.current_frame = 0
        self.animation_timer = 0

        self.attack_frames = [
            pg.transform.scale(pg.image.load("Assets/Sword swing 1.png"), (player_width, player_height)),
            pg.transform.scale(pg.image.load("Assets/Sword swing 2.png"), (player_width, player_height)),
            pg.transform.scale(pg.image.load("Assets/Sword swing 3.png"), (player_width, player_height)),
            pg.transform.scale(pg.image.load("Assets/Player sprite.png"), (player_width, player_height))
        ]

        self.has_hit = False # Ikke damage i alle frames
        self.attacking = False
        self.attack_finished = False

    def move(self, dx, dy):
        """Flytter spilleren i verdenen, én akse om gangen, slik at man glir langs vegger."""
        hitbox = pg.Rect(0, 0, HITBOX, HITBOX)

        self.world_x += dx
        hitbox.center = (round(self.world_x), round(self.world_y))
        for wall in tilemap.nearby_walls(hitbox):
            if hitbox.colliderect(wall):
                if dx > 0:
                    hitbox.right = wall.left
                elif dx < 0:
                    hitbox.left = wall.right
                self.world_x = hitbox.centerx

        self.world_y += dy
        hitbox.center = (round(self.world_x), round(self.world_y))
        for wall in tilemap.nearby_walls(hitbox):
            if hitbox.colliderect(wall):
                if dy > 0:
                    hitbox.bottom = wall.top
                elif dy < 0:
                    hitbox.top = wall.bottom
                self.world_y = hitbox.centery

        # kameraet følger spilleren
        self.map_sprite_x_pos = screen.size[0]//2 - self.world_x
        self.map_sprite_y_pos = screen.size[1]//2 - self.world_y

    def draw(self, ):
        global screen, mouse_angle, mouse_buttons

        pg.draw.rect(screen, (150,0,0), self.rect)
        
        # tegn gulvet om og om igjen over hele kartet
        for x in range(0, MAP_SIZE, FLOOR_SIZE):
            for y in range(0, MAP_SIZE, FLOOR_SIZE):
                screen.blit(self.map_sprite, (x + self.map_sprite_x_pos, y + self.map_sprite_y_pos))

        # Vegger (halvgjennomsiktig svart) rett oppå kartet, under spilleren
        tilemap.draw(self.map_sprite_x_pos, self.map_sprite_y_pos)

        player_sprite = pg.transform.rotate(self.player_sprite, self.player_sprite_angle)
        center = player_sprite.get_rect(center=(self.x_pos + self.x_size//2, self.y_pos + self.y_size//2))   
        
             
        if self.attacking:
            self.animation_timer += 1

            if self.animation_timer >= 4:
                self.current_frame += 1
                self.animation_timer = 0

            if self.current_frame >= 4:
                self.attacking = False
                self.current_frame = 0
                screen.blit(player_sprite, center)

            else:
                attack_sprite = pg.transform.rotate(
                    self.attack_frames[self.current_frame],
                    self.player_sprite_angle
                )

                attack_rect = attack_sprite.get_rect(
                    center=(self.x_pos + self.x_size // 2,
                            self.y_pos + self.y_size // 2)
                )

                screen.blit(attack_sprite, attack_rect)

                gorc_rect = pg.Rect(
                    player.map_sprite_x_pos + gorc.x_pos,
                    player.map_sprite_y_pos + gorc.y_pos,
                    150, 150
                )

                slash_rect = pg.Rect(
                    attack_rect.centerx - 100,
                    attack_rect.centery - 100,
                    200, 200
                )

                if gorc.groc_health > 0 and slash_rect.colliderect(gorc_rect) and not self.has_hit:
                    gorc.groc_health -= 1
                    self.has_hit = True

        else:
            screen.blit(player_sprite, center)


      

class GUI:
    def __init__(self):
        self.button_size = 100
        self.title_screen_true = True
        self.fade = 255
        self.fading_out = False
        self.game_started = False

        # (INIT) TITLE SCREEN
        UI.title_screen = pg.transform.scale(UI.title_screen,(screen.size[0],screen.size[1]))

        # (INIT) Cursor
        self.cursor = pg.transform.scale(pg.image.load("Assets/DaD Cursor.png"), (150, 150))

        # (INIT) Torch animation frames
        self.torch_frames = [pg.transform.scale(pg.image.load("Assets/DaD Torch s1.png"), (125, 200)), 
                            pg.transform.scale(pg.image.load("Assets/DaD Torch s2.png"), (125, 200)), 
                            pg.transform.scale(pg.image.load("Assets/DaD Torch s3.png"), (125, 200)), 
                            pg.transform.scale(pg.image.load("Assets/DaD Torch s4.png"), (125, 200))]
        
        self.current_frame = 0
        self.animation_timer = 0

        # (INIT) Health bar and phases
        self.hearts = [
            pg.transform.scale(pg.image.load("Assets/Heart1.png"), (444,138)),
            pg.transform.scale(pg.image.load("Assets/Heart2.png"), (444,138)),
            pg.transform.scale(pg.image.load("Assets/Heart3.png"), (444,138))
        ]

        # (INIT) Health bar flash
        self.health_flash_alpha = 0
        self.health_flash = pg.transform.scale(pg.image.load("Assets/Healthbar Flash.png"), (444,138))

        # (INIT) Darkness overlay
        self.darkness = pg.Surface(screen.get_size(), pg.SRCALPHA) 
        self.visibility_radius = 500 # Darkness, som styrer hvor langt man kan se

         # (INIT) Game over screen
        self.game_over = False
        self.black_alpha = 0   # hvor svart skjermen er
        self.text_alpha = 0    # hvor synlig teksten er

        self.black = pg.Surface(screen.get_size())  # en svart flate

        text_width = screen.size[0] // 2
        self.you_died = pg.image.load("Assets/YOU DIED.png").convert_alpha()
        self.you_died = pg.transform.scale(self.you_died, (text_width, text_width // 4))

        self.restart_button = pg.image.load("Assets/RESTART.png").convert_alpha()

    def draw(self):
        global screen
    
        # (DRAW) TITLE SCREEN
        if self.title_screen_true == 1:
            screen.blit(UI.title_screen, (0, 0))

            # (DRAW) Play button
            mouse_pos = pg.mouse.get_pos()

            button = pg.transform.scale(UI.play_button, (int(self.button_size), int(self.button_size)))
            button_rect = button.get_rect(center=(screen.size[0]/2, screen.size[1]/2))

            if button_rect.collidepoint(mouse_pos):
                target_size = screen.size[0]/5
            else:
                target_size = screen.size[0]/5.5

            if button_rect.collidepoint(mouse_pos) and pg.mouse.get_pressed()[0] and not self.fading_out:
                self.fading_out = True

            self.button_size += (target_size - self.button_size) * 0.5

            button = pg.transform.scale(UI.play_button, (int(self.button_size), int(self.button_size)/1.4))
            button_rect = button.get_rect(center=(screen.size[0]/2, screen.size[1]/2))

            screen.blit(button, button_rect)

        # (DRAW) Darkness ( ALT IN GAME UI SKAL UNDER DENNE )
        screen.blit(start.darkness, (0, 0))

        # (DRAW) Torch animation
        if self.game_started == True:
            self.animation_timer += 1

            if self.animation_timer >= 10:
                self.current_frame = (self.current_frame + 1) % 4
                self.animation_timer = 0

            torch_x = screen.get_width() * 0.03
            torch_y = screen.get_height() * 0.72

            screen.blit(self.torch_frames[self.current_frame], (torch_x, torch_y))

        # (DRAW) Torch fuel bar
        if self.game_started:
            fuel_height = int(torch_fuel * 2) # gjør at bar høyde = fuel

            pg.draw.rect(screen, (209, 209, 209), (30, 675, 20, 200)) # grå background
            pg.draw.rect(screen, (255, 139, 0), (30, 875 - fuel_height, 20, fuel_height)) # bunnen 875 pga 675 + 200

        # (DRAW) Health bar
        if self.game_started == True:
            screen.blit(self.hearts[max(player_health, 1) - 1], (50, 50))
            
        # (DRAW) Low health blink
        if self.game_started == True:
            if player_health == 1:
                self.health_flash_alpha += 5

                if self.health_flash_alpha > 255:
                    self.health_flash_alpha = 0

                self.health_flash.set_alpha(self.health_flash_alpha * 0.3)
                screen.blit(self.health_flash, (50, 50))
        
        # (DRAW) Fade
        if self.fading_out:
            self.fade += 3

            if self.fade >= 255:
                self.fade = 255
                self.title_screen_true = False
                self.fading_out = False
                self.game_started = True

        elif self.fade > 0:
            self.fade -= 3

        fade = pg.Surface(screen.get_size())
        fade.fill((0, 0, 0))
        fade.set_alpha(self.fade)
        screen.blit(fade, (0, 0)) 

        # (DRAW) GAME OVER
        if self.game_over:
            w = screen.get_width()
            h = screen.get_height()

            # først blir skjermen svart, så kommer teksten
            if self.black_alpha < 255:
                self.black_alpha += 15
            elif self.text_alpha < 255:
                self.text_alpha += 3

            self.black.set_alpha(self.black_alpha)
            screen.blit(self.black, (0, 0))

            self.you_died.set_alpha(self.text_alpha)
            screen.blit(self.you_died, self.you_died.get_rect(center=(w // 2, h // 2 - h // 8)))

            # knappen kommer når teksten er helt synlig
            if self.text_alpha >= 255:
                mouse_pos = pg.mouse.get_pos()

                button_width = w // 6
                button_rect = pg.Rect(0, 0, button_width, int(button_width * 0.3))
                button_rect.center = (w // 2, int(h * 0.75))

                # større når musa er over
                if button_rect.collidepoint(mouse_pos):
                    button_width = w // 5

                button = pg.transform.scale(self.restart_button, (button_width, int(button_width * 0.3)))
                screen.blit(button, button.get_rect(center=button_rect.center))

                if button_rect.collidepoint(mouse_pos) and pg.mouse.get_pressed()[0]:
                    reset_game()

        # (DRAW) CURSOR ( På bunnen )
        screen.blit(self.cursor, (pg.mouse.get_pos()[0]-75, pg.mouse.get_pos()[1]-75))


    
class Enemies:
    def __init__(self):

        # verdenskoordinater
        self.x_pos = MAP_SIZE // 2 + 300
        self.y_pos = MAP_SIZE // 2

        self.groc_health = 3 # EKTE Liv
        self.speed = 2
   
    def hits_wall(self):        # sjekker om fienden står inni en vegg
        box = pg.Rect(0, 0, HITBOX, HITBOX)     
        box.center = (round(self.x_pos + 75), round(self.y_pos + 75))

        for wall in tilemap.nearby_walls(box):
            if box.colliderect(wall):
                return True
        return False

    def move(self):
        if self.groc_health <= 0:
            return

        dx = player.world_x - (self.x_pos + 75) # hvor langt unna er spilleren?
        dy = player.world_y - (self.y_pos + 75)
        distance = math.hypot(dx, dy)

        
        if distance > 800 or distance < 60:     # for langt unna, eller allerede nesten framme
            return                              # sånn at det ikke går fra hele mappet / bugger for nærme

        step_x = dx / distance * self.speed      # hvor mye den skal flytte seg denne framen
        step_y = dy / distance * self.speed

        self.x_pos += step_x         # gå sidelengs, men gå tilbake hvis det ble vegg
        if self.hits_wall():
            self.x_pos -= step_x

        self.y_pos += step_y         # gå opp/ned, men gå tilbake hvis det ble vegg
        if self.hits_wall():
            self.y_pos -= step_y

    def hurt_player(self):
        global player_health, hurt_timer

        # tell ned pausen
        if hurt_timer > 0:
            hurt_timer -= 1

        # er fienden død? da skjer ingenting
        if self.groc_health <= 0:
            return

        # hvor langt unna er spilleren?
        dx = player.world_x - (self.x_pos + 75)
        dy = player.world_y - (self.y_pos + 75)
        distance = math.hypot(dx, dy)

        # hvis den er nær nok, og pausen er over, mister du liv
        if distance < 90 and hurt_timer == 0:
            player_health -= 1
            hurt_timer = 60

    def draw(self):
        if self.groc_health <= 0:
            return

        if self.groc_health == 3:
            self.gorc_sprite = pg.image.load("Assets/Gorc3.png")
        elif self.groc_health == 2:
            self.gorc_sprite = pg.image.load("Assets/Gorc2.png")
        elif self.groc_health == 1:
            self.gorc_sprite = pg.image.load("Assets/Gorc1.png")

        self.gorc_sprite = pg.transform.scale(self.gorc_sprite, (150, 150))

        dx = player.world_x - (self.x_pos + 75)         # Finner hvilken vei spillerer ser mot
        dy = player.world_y - (self.y_pos + 75)
        angle = -math.degrees(math.atan2(dy, dx)) - 90

        turned = pg.transform.rotate(self.gorc_sprite, angle)       # Roterer faktisk bilde

        x = player.map_sprite_x_pos + self.x_pos + 75        # hvor det skal tegnes (midten av fienden)
        y = player.map_sprite_y_pos + self.y_pos + 75
        screen.blit(turned, turned.get_rect(center=(x, y)))

    ### Player
start = GUI()

tilemap = TileMap()
print(tilemap.gorc_spawns) #TEST SLETT TEST
print(tilemap.fuel_spawns) # 
print(tilemap.health_spawns) #

player = GameObject()

gorc = Enemies()

game_objects.append(player)


def reset_game():
    global player_health, torch_fuel, hurt_timer

    # liv, fuel og pause tilbake
    player_health = 3
    torch_fuel = 100
    hurt_timer = 0

    # spilleren tilbake til midten
    player.world_x = MAP_SIZE // 2
    player.world_y = MAP_SIZE // 2
    player.map_sprite_x_pos = screen.size[0] // 2 - player.world_x
    player.map_sprite_y_pos = screen.size[1] // 2 - player.world_y
    player.attacking = False

    # gorc tilbake
    self.x_pos = MAP_SIZE // 2 + 300
    self.y_pos = MAP_SIZE // 2
    gorc.groc_health = 3

    # tilbake til tittelskjermen
    start.game_over = False
    start.black_alpha = 0
    start.text_alpha = 0
    start.game_started = False
    start.title_screen_true = True
    start.fade = 255
    start.darkness.fill((0, 0, 0, 0))

# GAME LOOP
while run:
    actions()

    draw()

    clock.tick(FPS)
