import pygame
import random
import math
import time
import sys
from enum import Enum
import google.generativeai as genai

# Initialize Pygame
pygame.init()
pygame.mixer.init()

# Constants
SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 768
FPS = 120  # Increased from 60 to 120 for smoother gameplay
GRAVITY = 0.5
WORM_SIZE = 8
MAX_HEALTH = 100
TURN_TIME = 60  # seconds
MAX_PARTICLES = 50  # Limit particles to reduce lag

# Gemini API
GEMINI_API_KEY = "AIzaSyC_0AG7RLXOC6iMQzvmCuZkLtMmKECAjHE"
genai.configure(api_key=GEMINI_API_KEY)

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 255)
CYAN = (0, 255, 255)
BROWN = (139, 69, 19)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
LIGHT_BLUE = (173, 216, 230)
DARK_GREEN = (0, 100, 0)
ORANGE = (255, 165, 0)

class GameState(Enum):
    MENU = 0
    PLAYING = 1
    PAUSED = 2
    GAME_OVER = 3

class TerrainTheme(Enum):
    FOREST = 0
    MARTIAN = 1
    BEACH = 2
    HELL = 3

class Weapon(Enum):
    BAZOOKA = 0
    GRENADE = 1
    SHOTGUN = 2
    AIRSTRIKE = 3

class AIDifficulty(Enum):
    EASY = 0
    MEDIUM = 1
    HARD = 2

class Particle:
    def __init__(self, x, y, vx, vy, color, lifetime):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = lifetime

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += GRAVITY * 0.1
        self.lifetime -= 1

    def draw(self, screen):
        alpha = int(255 * (self.lifetime / self.max_lifetime))
        color = self.color + (alpha,)
        pygame.draw.circle(screen, color, (int(self.x), int(self.y)), 2)

class Projectile:
    def __init__(self, x, y, vx, vy, weapon_type, owner_team):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.weapon_type = weapon_type
        self.owner_team = owner_team
        self.timer = 0
        self.exploded = False

        if weapon_type == Weapon.BAZOOKA:
            self.damage = 50
            self.radius = 30
            self.max_timer = 300
        elif weapon_type == Weapon.GRENADE:
            self.damage = 40
            self.radius = 25
            self.max_timer = 180
            self.bounces = 3
        elif weapon_type == Weapon.SHOTGUN:
            self.damage = 25
            self.radius = 15
            self.max_timer = 60
        elif weapon_type == Weapon.AIRSTRIKE:
            self.damage = 60
            self.radius = 40
            self.max_timer = 120

    def update(self, terrain, wind):
        if self.exploded:
            return

        # Apply wind
        self.vx += wind * 0.01

        # Update position
        self.x += self.vx
        self.y += self.vy

        # Apply gravity
        self.vy += GRAVITY

        # Grenade bouncing
        if self.weapon_type == Weapon.GRENADE and self.bounces > 0:
            if self.y >= terrain.get_height_at(int(self.x)):
                self.y = terrain.get_height_at(int(self.x))
                self.vy = -self.vy * 0.7
                self.vx *= 0.8
                self.bounces -= 1

        self.timer += 1

        # Check for explosion
        if (self.timer >= self.max_timer or
            self.y >= terrain.get_height_at(int(self.x)) or
            self.x < 0 or self.x > SCREEN_WIDTH):
            self.explode(terrain)

    def explode(self, terrain):
        if self.exploded:
            return

        self.exploded = True

        # Create explosion crater
        terrain.create_crater(int(self.x), int(self.y), self.radius)

        # Create particles (reduced from 20 to 10 for performance)
        for _ in range(10):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1, 5)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            terrain.particles.append(Particle(self.x, self.y, vx, vy, ORANGE, 30))

    def draw(self, screen):
        if self.exploded:
            return

        color = RED if self.weapon_type == Weapon.BAZOOKA else GREEN
        pygame.draw.circle(screen, color, (int(self.x), int(self.y)), 3)

class Worm:
    def __init__(self, x, y, name, team, color):
        self.x = x
        self.y = y
        self.name = name
        self.team = team
        self.color = color
        self.health = MAX_HEALTH
        self.vx = 0
        self.vy = 0
        self.on_ground = False
        self.facing_right = True
        self.animation_timer = 0
        self.dead = False

    def update(self, terrain):
        if self.dead:
            return

        # Apply gravity
        self.vy += GRAVITY

        # Update position
        self.x += self.vx
        self.y += self.vy

        # Check ground collision
        ground_y = terrain.get_height_at(int(self.x))
        if self.y >= ground_y:
            self.y = ground_y
            self.vy = 0
            self.on_ground = True
            self.vx *= 0.8  # Friction
        else:
            self.on_ground = False

        # Keep within bounds
        if self.x < 0:
            self.x = 0
            self.vx = 0
        elif self.x > SCREEN_WIDTH:
            self.x = SCREEN_WIDTH
            self.vx = 0

        # Check if fallen off map
        if self.y > SCREEN_HEIGHT + 50:
            self.health = 0
            self.dead = True

        self.animation_timer += 1

    def move_left(self):
        if self.on_ground:
            self.vx = -2
            self.facing_right = False

    def move_right(self):
        if self.on_ground:
            self.vx = 2
            self.facing_right = True

    def jump(self):
        if self.on_ground:
            self.vy = -8
            self.on_ground = False

    def take_damage(self, damage):
        self.health -= damage
        if self.health <= 0:
            self.dead = True

    def draw(self, screen):
        if self.dead:
            return

        # Simple worm sprite
        body_color = self.color
        eye_color = WHITE

        # Body
        pygame.draw.circle(screen, body_color, (int(self.x), int(self.y) - 4), 6)

        # Eyes
        eye_offset = 3 if self.facing_right else -3
        pygame.draw.circle(screen, eye_color, (int(self.x) + eye_offset, int(self.y) - 6), 2)

        # Health bar
        bar_width = 20
        bar_height = 3
        health_ratio = self.health / MAX_HEALTH
        pygame.draw.rect(screen, RED, (self.x - bar_width/2, self.y - 15, bar_width, bar_height))
        pygame.draw.rect(screen, GREEN, (self.x - bar_width/2, self.y - 15, bar_width * health_ratio, bar_height))

class Terrain:
    def __init__(self, theme=TerrainTheme.FOREST, seed="worms"):
        self.theme = theme
        self.seed = seed
        self.surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        self.collision_map = [[SCREEN_HEIGHT] * SCREEN_WIDTH for _ in range(SCREEN_HEIGHT)]
        self.particles = []
        self.generate_terrain()

    def generate_terrain(self):
        random.seed(self.seed)
        noise_seed = [random.random() for _ in range(100)]

        # Generate height map
        heights = []
        for x in range(SCREEN_WIDTH):
            # Simple noise function
            noise = 0
            for i in range(5):
                noise += math.sin(x * 0.01 * (i + 1)) * (1 / (i + 1)) * 50
            for i in range(len(noise_seed)):
                noise += math.sin(x * 0.02 + noise_seed[i] * 10) * 10

            height = SCREEN_HEIGHT // 2 + int(noise) + random.randint(-20, 20)
            height = max(100, min(SCREEN_HEIGHT - 100, height))
            heights.append(height)

        # Set theme colors
        if self.theme == TerrainTheme.FOREST:
            ground_color = DARK_GREEN
            sky_color = LIGHT_BLUE
        elif self.theme == TerrainTheme.MARTIAN:
            ground_color = (139, 69, 19)  # Brown
            sky_color = (25, 25, 112)  # Dark blue
        elif self.theme == TerrainTheme.BEACH:
            ground_color = (238, 203, 173)  # Sandy
            sky_color = LIGHT_BLUE
        elif self.theme == TerrainTheme.HELL:
            ground_color = (139, 0, 0)  # Dark red
            sky_color = (0, 0, 0)  # Black

        # Fill terrain
        for x in range(SCREEN_WIDTH):
            for y in range(SCREEN_HEIGHT):
                if y >= heights[x]:
                    self.surface.set_at((x, y), ground_color)
                    self.collision_map[y][x] = y
                else:
                    if self.theme == TerrainTheme.MARTIAN and random.random() < 0.001:
                        self.surface.set_at((x, y), WHITE)  # Stars
                    else:
                        self.surface.set_at((x, y), sky_color)

    def get_height_at(self, x):
        if 0 <= x < SCREEN_WIDTH:
            for y in range(SCREEN_HEIGHT):
                if self.collision_map[y][x] != SCREEN_HEIGHT:
                    return y
        return SCREEN_HEIGHT

    def create_crater(self, x, y, radius):
        # Create circular crater
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if dx*dx + dy*dy <= radius*radius:
                    px, py = x + dx, y + dy
                    if 0 <= px < SCREEN_WIDTH and 0 <= py < SCREEN_HEIGHT:
                        # Remove terrain
                        self.surface.set_at((px, py), (0, 0, 0, 0))
                        self.collision_map[py][px] = SCREEN_HEIGHT

    def update(self):
        # Update particles
        self.particles = [p for p in self.particles if p.lifetime > 0]
        for particle in self.particles:
            particle.update()

        # Limit particles to prevent lag
        if len(self.particles) > MAX_PARTICLES:
            self.particles = self.particles[:MAX_PARTICLES]

    def draw(self, screen):
        screen.blit(self.surface, (0, 0))

        # Draw particles
        for particle in self.particles:
            particle.draw(screen)

class AIController:
    def __init__(self, team, difficulty=AIDifficulty.MEDIUM):
        self.team = team
        self.difficulty = difficulty
        self.model = genai.GenerativeModel('gemini-1.5-flash')

    def take_turn(self, game):
        if not self.team.worms:
            return

        # Find alive worms
        alive_worms = [w for w in self.team.worms if not w.dead]
        if not alive_worms:
            return

        # Choose active worm (Gemini decides)
        active_worm = self.choose_active_worm(alive_worms, game)

        if not active_worm:
            return

        # Get Gemini's strategy
        strategy = self.get_gemini_strategy(active_worm, game)

        # Execute strategy
        self.execute_strategy(active_worm, strategy, game)

    def choose_active_worm(self, alive_worms, game):
        if self.difficulty == AIDifficulty.EASY:
            return random.choice(alive_worms)

        if self.difficulty == AIDifficulty.MEDIUM:
            # Choose worm closest to enemies
            enemy_worms = []
            for team in game.teams:
                if team != self.team:
                    enemy_worms.extend([w for w in team.worms if not w.dead])

            if enemy_worms:
                return min(alive_worms, key=lambda w: min(abs(w.x - ew.x) for ew in enemy_worms))
            return random.choice(alive_worms)

        if self.difficulty == AIDifficulty.HARD:
            # Use Gemini to choose best worm
            try:
                prompt = f"Choose the best worm to use this turn. Available worms: {[f'Worm at ({w.x:.0f}, {w.y:.0f}) with {w.health} HP' for w in alive_worms]}\n"
                prompt += f"Wind: {game.wind:.1f}, Terrain width: {SCREEN_WIDTH}\n"
                prompt += "Return only the worm index (0-based) that would be best to use."

                response = self.model.generate_content(prompt)
                worm_index = int(response.text.strip())
                if 0 <= worm_index < len(alive_worms):
                    return alive_worms[worm_index]
            except:
                pass

            return random.choice(alive_worms)

    def get_gemini_strategy(self, active_worm, game):
        try:
            # Gather game state
            enemy_worms = []
            for team in game.teams:
                if team != self.team:
                    enemy_worms.extend([w for w in team.worms if not w.dead])

            prompt = f"""You are playing Worms as an AI. Current situation:
- Your worm is at position ({active_worm.x:.0f}, {active_worm.y:.0f}) with {active_worm.health} HP
- Wind speed: {game.wind:.1f} (positive = right, negative = left)
- Time remaining: {game.turn_timer:.0f} seconds
- Enemy worms: {[f'at ({w.x:.0f}, {w.y:.0f}) with {w.health} HP' for w in enemy_worms]}

Available weapons:
1. Bazooka: Arcing projectile, good for medium range
2. Grenade: Bouncing projectile with 3 second timer, good for tricky shots
3. Shotgun: Fast straight shot, good for close range
4. Airstrike: Drop from sky, good for area damage

"""

            if self.difficulty == AIDifficulty.EASY:
                prompt += "You are a beginner AI. Make simple, random decisions. Respond with: WEAPON,ANGLE,POWER,MOVE_DISTANCE"
            elif self.difficulty == AIDifficulty.MEDIUM:
                prompt += "You are an intermediate AI. Make reasonable tactical decisions. Respond with: WEAPON,ANGLE,POWER,MOVE_DISTANCE"
            else:  # HARD
                prompt += "You are an expert AI. Make optimal strategic decisions. Respond with: WEAPON,ANGLE,POWER,MOVE_DISTANCE"

            response = self.model.generate_content(prompt)

            # Parse response
            parts = response.text.strip().split(',')
            if len(parts) >= 4:
                weapon_name = parts[0].strip().upper()
                angle = float(parts[1].strip())
                power = float(parts[2].strip())
                move_distance = float(parts[3].strip())

                # Convert weapon name to enum
                weapon_map = {
                    'BAZOOKA': Weapon.BAZOOKA,
                    'GRENADE': Weapon.GRENADE,
                    'SHOTGUN': Weapon.SHOTGUN,
                    'AIRSTRIKE': Weapon.AIRSTRIKE
                }
                weapon = weapon_map.get(weapon_name, Weapon.BAZOOKA)

                return {
                    'weapon': weapon,
                    'angle': angle,
                    'power': power,
                    'move_distance': move_distance
                }

        except Exception as e:
            print(f"Gemini API error: {e}")

        # Fallback to random strategy
        return self.get_random_strategy(active_worm, game)

    def get_random_strategy(self, active_worm, game):
        weapon = random.choice(list(Weapon))
        angle = random.uniform(-math.pi/2, math.pi/2)
        power = random.uniform(5, 15)
        move_distance = random.uniform(-100, 100)
        return {
            'weapon': weapon,
            'angle': angle,
            'power': power,
            'move_distance': move_distance
        }

    def execute_strategy(self, active_worm, strategy, game):
        # Move worm if needed
        move_distance = strategy['move_distance']
        if abs(move_distance) > 10:  # Only move if distance is significant
            if move_distance < 0:
                active_worm.move_left()
            else:
                active_worm.move_right()
            time.sleep(0.3)  # Simulate movement time

        # Calculate trajectory
        angle = strategy['angle']
        power = min(20, max(1, strategy['power']))

        # Adjust for wind and difficulty
        if self.difficulty == AIDifficulty.EASY:
            angle += random.uniform(-0.5, 0.5)  # More random aiming
            power += random.uniform(-3, 3)
        elif self.difficulty == AIDifficulty.MEDIUM:
            angle += random.uniform(-0.2, 0.2)  # Moderate randomness
            power += random.uniform(-1, 1)
        # Hard difficulty uses exact values from Gemini

        vx = math.cos(angle) * power
        vy = math.sin(angle) * power

        # Add wind effect prediction
        vx += game.wind * 0.5

        game.projectiles.append(Projectile(active_worm.x, active_worm.y - 10, vx, vy, strategy['weapon'], self.team))

class Team:
    def __init__(self, name, color, is_ai=False, ai_difficulty=AIDifficulty.MEDIUM):
        self.name = name
        self.color = color
        self.is_ai = is_ai
        self.ai_difficulty = ai_difficulty
        self.worms = []

    def add_worm(self, x, y, name):
        self.worms.append(Worm(x, y, name, self, self.color))

    def has_alive_worms(self):
        return any(not w.dead for w in self.worms)

class Game:
    def __init__(self):
        self.fullscreen = False
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Worms")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 16)

        self.state = GameState.MENU
        self.terrain = None
        self.teams = []
        self.projectiles = []
        self.current_team_index = 0
        self.turn_timer = TURN_TIME
        self.wind = 0
        self.seed_input = ""
        self.selected_weapon = Weapon.BAZOOKA
        self.camera_x = 0
        self.aiming = False
        self.aim_angle = 0
        self.aim_power = 10
        self.ai_difficulty = AIDifficulty.MEDIUM  # Default AI difficulty

    def reset_game(self, seed="worms"):
        self.terrain = Terrain(TerrainTheme(random.randint(0, 3)), seed)

        # Create teams
        self.teams = [
            Team("Player", BLUE, is_ai=False),
            Team("AI", RED, is_ai=True, ai_difficulty=self.ai_difficulty)
        ]

        # Add worms to teams
        for i, team in enumerate(self.teams):
            base_x = 100 + i * (SCREEN_WIDTH - 200)
            for j in range(4):
                x = base_x + random.randint(-50, 50)
                y = self.terrain.get_height_at(x) - 20
                team.add_worm(x, y, f"Worm{j+1}")

        self.projectiles = []
        self.current_team_index = 0
        self.turn_timer = TURN_TIME
        self.wind = random.uniform(-2, 2)
        self.state = GameState.PLAYING

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Worms")

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if self.state == GameState.MENU:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN and self.seed_input:
                        self.reset_game(self.seed_input)
                    elif event.key == pygame.K_BACKSPACE:
                        self.seed_input = self.seed_input[:-1]
                    elif event.key == pygame.K_1:
                        self.ai_difficulty = AIDifficulty.EASY
                    elif event.key == pygame.K_2:
                        self.ai_difficulty = AIDifficulty.MEDIUM
                    elif event.key == pygame.K_3:
                        self.ai_difficulty = AIDifficulty.HARD
                    elif event.key == pygame.K_f:
                        self.toggle_fullscreen()
                    else:
                        self.seed_input += event.unicode

            elif self.state == GameState.PLAYING:
                current_team = self.teams[self.current_team_index]
                active_worm = None

                # Find active worm
                for worm in current_team.worms:
                    if not worm.dead:
                        active_worm = worm
                        break

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_LEFT or event.key == pygame.K_a:
                        if active_worm:
                            active_worm.move_left()
                    elif event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                        if active_worm:
                            active_worm.move_right()
                    elif event.key == pygame.K_SPACE:
                        if active_worm:
                            active_worm.jump()
                    elif event.key == pygame.K_1:
                        self.selected_weapon = Weapon.BAZOOKA
                    elif event.key == pygame.K_2:
                        self.selected_weapon = Weapon.GRENADE
                    elif event.key == pygame.K_3:
                        self.selected_weapon = Weapon.SHOTGUN
                    elif event.key == pygame.K_4:
                        self.selected_weapon = Weapon.AIRSTRIKE
                    elif event.key == pygame.K_p:
                        self.state = GameState.PAUSED
                    elif event.key == pygame.K_f:
                        self.toggle_fullscreen()

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1 and active_worm:  # Left click
                        self.aiming = True
                        mouse_x, mouse_y = pygame.mouse.get_pos()
                        dx = mouse_x - active_worm.x
                        dy = mouse_y - active_worm.y
                        self.aim_angle = math.atan2(dy, dx)
                        self.aim_power = min(20, math.sqrt(dx*dx + dy*dy) * 0.1)

                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1 and self.aiming and active_worm:
                        self.aiming = False
                        vx = math.cos(self.aim_angle) * self.aim_power
                        vy = math.sin(self.aim_angle) * self.aim_power
                        self.projectiles.append(Projectile(active_worm.x, active_worm.y - 10, vx, vy, self.selected_weapon, current_team))
                        self.next_turn()

            elif self.state == GameState.PAUSED:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_p:
                        self.state = GameState.PLAYING

            elif self.state == GameState.GAME_OVER:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.state = GameState.MENU
                        self.seed_input = ""

        return True

    def update(self):
        if self.state != GameState.PLAYING:
            return

        # Update terrain
        self.terrain.update()

        # Update worms
        for team in self.teams:
            for worm in team.worms:
                worm.update(self.terrain)

        # Update projectiles
        for projectile in self.projectiles[:]:
            projectile.update(self.terrain, self.wind)
            if projectile.exploded:
                self.check_damage(projectile)
                self.projectiles.remove(projectile)

        # Update turn timer
        self.turn_timer -= 1 / FPS
        if self.turn_timer <= 0:
            self.next_turn()

        # Check win condition
        alive_teams = [team for team in self.teams if team.has_alive_worms()]
        if len(alive_teams) <= 1:
            self.state = GameState.GAME_OVER

        # AI turn
        current_team = self.teams[self.current_team_index]
        if current_team.is_ai and not self.aiming:
            ai = AIController(current_team, current_team.ai_difficulty)
            ai.take_turn(self)
            self.next_turn()

    def check_damage(self, projectile):
        for team in self.teams:
            for worm in team.worms:
                if worm.dead:
                    continue

                dx = worm.x - projectile.x
                dy = worm.y - projectile.y
                distance = math.sqrt(dx*dx + dy*dy)

                if distance <= projectile.radius:
                    damage = int(projectile.damage * (1 - distance / projectile.radius))
                    worm.take_damage(damage)

    def next_turn(self):
        self.current_team_index = (self.current_team_index + 1) % len(self.teams)
        self.turn_timer = TURN_TIME
        self.wind = random.uniform(-2, 2)

        # Skip dead teams
        while not self.teams[self.current_team_index].has_alive_worms():
            self.current_team_index = (self.current_team_index + 1) % len(self.teams)

    def draw(self):
        self.screen.fill(BLACK)

        if self.state == GameState.MENU:
            self.draw_menu()
        elif self.state == GameState.PLAYING:
            self.draw_game()
        elif self.state == GameState.PAUSED:
            self.draw_game()
            self.draw_pause()
        elif self.state == GameState.GAME_OVER:
            self.draw_game()
            self.draw_game_over()

        pygame.display.flip()

    def draw_menu(self):
        title = self.font.render("WORMS", True, GREEN)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 150))

        prompt = self.font.render("Enter seed:", True, WHITE)
        self.screen.blit(prompt, (SCREEN_WIDTH//2 - prompt.get_width()//2, 250))

        seed_text = self.font.render(self.seed_input, True, YELLOW)
        self.screen.blit(seed_text, (SCREEN_WIDTH//2 - seed_text.get_width()//2, 280))

        # AI Difficulty selection
        difficulty_text = self.font.render(f"AI Difficulty: {self.ai_difficulty.name}", True, CYAN)
        self.screen.blit(difficulty_text, (SCREEN_WIDTH//2 - difficulty_text.get_width()//2, 320))

        difficulty_options = self.small_font.render("1=Easy, 2=Medium, 3=Hard", True, GRAY)
        self.screen.blit(difficulty_options, (SCREEN_WIDTH//2 - difficulty_options.get_width()//2, 350))

        # Fullscreen status
        fullscreen_text = self.small_font.render(f"Fullscreen: {'ON' if self.fullscreen else 'OFF'} (F to toggle)", True, GRAY)
        self.screen.blit(fullscreen_text, (SCREEN_WIDTH//2 - fullscreen_text.get_width()//2, 380))

        instruction = self.small_font.render("Press ENTER to start", True, GRAY)
        self.screen.blit(instruction, (SCREEN_WIDTH//2 - instruction.get_width()//2, 420))

        fps_text = self.small_font.render(f"FPS: {FPS}", True, WHITE)
        self.screen.blit(fps_text, (10, SCREEN_HEIGHT - 30))

    def draw_game(self):
        # Draw terrain
        self.terrain.draw(self.screen)

        # Draw worms
        for team in self.teams:
            for worm in team.worms:
                worm.draw(self.screen)

        # Draw projectiles
        for projectile in self.projectiles:
            projectile.draw(self.screen)

        # Draw UI
        self.draw_ui()

        # Draw aiming line
        if self.aiming:
            current_team = self.teams[self.current_team_index]
            active_worm = None
            for worm in current_team.worms:
                if not worm.dead:
                    active_worm = worm
                    break

            if active_worm:
                # Draw trajectory preview
                x, y = active_worm.x, active_worm.y - 10
                vx = math.cos(self.aim_angle) * self.aim_power
                vy = math.sin(self.aim_angle) * self.aim_power

                points = [(x, y)]
                for _ in range(50):
                    x += vx
                    y += vy
                    vy += GRAVITY
                    vx += self.wind * 0.01
                    points.append((x, y))
                    if y > SCREEN_HEIGHT:
                        break

                if len(points) > 1:
                    pygame.draw.lines(self.screen, YELLOW, False, points, 2)

    def draw_ui(self):
        # Turn timer
        timer_text = self.font.render(f"Time: {int(self.turn_timer)}", True, WHITE)
        self.screen.blit(timer_text, (10, 10))

        # Wind indicator
        wind_text = self.font.render(f"Wind: {self.wind:.1f}", True, WHITE)
        self.screen.blit(wind_text, (10, 40))

        # Current team
        current_team = self.teams[self.current_team_index]
        team_text = self.font.render(f"Turn: {current_team.name}", True, current_team.color)
        self.screen.blit(team_text, (10, 70))

        # Weapon selection
        weapon_names = ["Bazooka", "Grenade", "Shotgun", "Airstrike"]
        weapon_text = self.font.render(f"Weapon: {weapon_names[self.selected_weapon.value]}", True, WHITE)
        self.screen.blit(weapon_text, (10, 100))

        # AI difficulty (if AI team exists)
        ai_team = next((team for team in self.teams if team.is_ai), None)
        if ai_team:
            difficulty_text = self.font.render(f"AI: {ai_team.ai_difficulty.name}", True, ai_team.color)
            self.screen.blit(difficulty_text, (10, 130))

        # Team health
        y_offset = 160
        for team in self.teams:
            alive_count = sum(1 for w in team.worms if not w.dead)
            health_text = self.font.render(f"{team.name}: {alive_count}/4", True, team.color)
            self.screen.blit(health_text, (10, y_offset))
            y_offset += 30

        # FPS counter
        fps_text = self.small_font.render(f"FPS: {int(self.clock.get_fps())}", True, WHITE)
        self.screen.blit(fps_text, (SCREEN_WIDTH - 80, 10))

    def draw_pause(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 128))
        self.screen.blit(overlay, (0, 0))

        pause_text = self.font.render("PAUSED", True, WHITE)
        self.screen.blit(pause_text, (SCREEN_WIDTH//2 - pause_text.get_width()//2, SCREEN_HEIGHT//2))

        resume_text = self.small_font.render("Press P to resume, F for fullscreen", True, GRAY)
        self.screen.blit(resume_text, (SCREEN_WIDTH//2 - resume_text.get_width()//2, SCREEN_HEIGHT//2 + 40))

    def draw_game_over(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 128))
        self.screen.blit(overlay, (0, 0))

        alive_teams = [team for team in self.teams if team.has_alive_worms()]
        if alive_teams:
            winner_text = self.font.render(f"{alive_teams[0].name} WINS!", True, alive_teams[0].color)
        else:
            winner_text = self.font.render("DRAW!", True, WHITE)

        self.screen.blit(winner_text, (SCREEN_WIDTH//2 - winner_text.get_width()//2, SCREEN_HEIGHT//2))

        restart_text = self.small_font.render("Press R to restart", True, GRAY)
        self.screen.blit(restart_text, (SCREEN_WIDTH//2 - restart_text.get_width()//2, SCREEN_HEIGHT//2 + 40))

def main():
    game = Game()

    running = True
    while running:
        running = game.handle_events()
        game.update()
        game.draw()
        game.clock.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
