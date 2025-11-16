import cv2
import mediapipe as mp
import pygame
import numpy as np 
import random
import os
import math 
import time 
import argparse # <-- IMPORTACIÓN AÑADIDA

# --- TODO TU CÓDIGO (SIN CAMBIOS) VA AQUÍ ---
# (mp_hands, THUMB_COLOR, finger_down, is_hand_closed, get_wrist_angle, ...)
# (configuración de pygame, cargar_record, guardar_record, ...)
# (clases Tile, Particle, ...)
# (funciones draw_colored_landmarks, mostrar_pantalla_final, ...)
# (funciones bucle_dedos, bucle_muñeca, bucle_prueba_rotacion, ...)

# --- CONFIGURACIÓN PRINCIPAL DE MEDIAPIPE ---
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
HandLandmark = mp.solutions.hands.HandLandmark 

# --- DEFINICIÓN DE COLORES DE DEDOS (BGR para OpenCV) ---
# Pulgar: Verde (0, 255, 0)
THUMB_COLOR = (0, 255, 0)
# Índice: Rojo (0, 0, 255)
INDEX_COLOR = (0, 0, 255)
# Medio: Amarillo (0, 255, 255)
MIDDLE_COLOR = (0, 255, 255)
# Anular: Azul (255, 0, 0)
RING_COLOR = (255, 0, 0)
# Meñique: Naranja (0, 165, 255)
PINKY_COLOR = (0, 165, 255)

def finger_down(landmarks, finger_tip, finger_mcp):
    """Determina si un dedo está 'pulsando' (flexionado)."""
    if landmarks and landmarks[finger_tip] and landmarks[finger_mcp]:
        # Si la punta del dedo está verticalmente más abajo que el nudillo MCP, está flexionado.
        return landmarks[finger_tip].y > landmarks[finger_mcp].y - 0.02
    return False

# --- FUNCIÓN ORIGINAL: DETECCIÓN DE PUÑO CERRADO (AHORA NO SE UTILIZA EN EL MENÚ) ---
def is_hand_closed(landmarks):
    """
    Determina si la mano está cerrada (puño) con mayor tolerancia.
    Esta función ya no es llamada desde mostrar_menu_inicio.
    """
    if not landmarks:
        return False
    
    # Pares de puntos (Punta del dedo, Nudillo Metacarpofalángico - MCP) para dedos NO pulgares
    fingers_to_check = [
        (HandLandmark.INDEX_FINGER_TIP, HandLandmark.INDEX_FINGER_MCP),
        (HandLandmark.MIDDLE_FINGER_TIP, HandLandmark.MIDDLE_FINGER_MCP),
        (HandLandmark.RING_FINGER_TIP, HandLandmark.RING_FINGER_MCP),
        (HandLandmark.PINKY_TIP, HandLandmark.PINKY_MCP)
    ]
    
    # Criterio 1: Los 4 dedos (no pulgares) deben estar doblados
    all_fingers_closed = True
    for tip, mcp in fingers_to_check:
        # Si la punta del dedo (Y más grande) no está claramente debajo del nudillo MCP, no está doblado
        if not (landmarks[tip].y > landmarks[mcp].y):
            all_fingers_closed = False
            break
            
    if not all_fingers_closed:
        return False

    # Criterio 2 (Ajuste de Tolerancia para el Pulgar): El pulgar debe estar cerca
    
    # Distancia normalizada X entre la muñeca (0) y el nudillo del pulgar (2)
    wrist_x = landmarks[HandLandmark.WRIST].x
    thumb_x = landmarks[HandLandmark.THUMB_MCP].x
    
    # Si la distancia horizontal es muy pequeña, es probable que el pulgar esté flexionado lateralmente
    if abs(thumb_x - wrist_x) < 0.1: 
          return True
          
    return False

# --- FUNCIÓN AUXILIAR: CALCULAR ÁNGULO DE MUÑECA ---
def get_wrist_angle(landmarks, ancho_pantalla, alto_pantalla):
    """Calcula el ángulo de rotación de la muñeca (basado en el índice y el meñique)"""
    if len(landmarks) < 20: return None
        
    wrist = landmarks[HandLandmark.WRIST]
    index_mcp = landmarks[HandLandmark.INDEX_FINGER_MCP]
    pinky_mcp = landmarks[HandLandmark.PINKY_MCP]
    
    p_wrist = np.array([wrist.x * ancho_pantalla, wrist.y * alto_pantalla])
    p_index = np.array([index_mcp.x * ancho_pantalla, index_mcp.y * alto_pantalla])
    p_pinky = np.array([pinky_mcp.x * ancho_pantalla, pinky_mcp.y * alto_pantalla])
    
    vector = p_index - p_pinky
    
    angle_rad = math.atan2(vector[1], vector[0])
    angle_deg = math.degrees(angle_rad)
    
    return angle_deg 

# --- CONFIGURACIÓN PYGAME ---
pygame.init()
pygame.mixer.init()

# --- (MODIFICADO) PARA PANTALLA COMPLETA ---
print("DEBUG (juego): Iniciando en modo pantalla completa...")
try:
    # 1. Crear la ventana en modo PANTALLA COMPLETA
    # (0, 0) le dice a Pygame que use la resolución nativa del monitor
    pantalla = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
except Exception as e:
    print(f"ADVERTENCIA: No se pudo iniciar en pantalla completa. Usando 1280x720. Error: {e}")
    pantalla = pygame.display.set_mode((1280, 720))

# 2. Obtener el tamaño real de la pantalla y guardarlo en las variables
#    para que el resto del código se adapte automáticamente.
ANCHO_PANTALLA = pantalla.get_width()
ALTO_PANTALLA = pantalla.get_height()
print(f"DEBUG (juego): Tamaño de pantalla establecido a: {ANCHO_PANTALLA}x{ALTO_PANTALLA}")
# --- (FIN DE LA MODIFICACIÓN) ---

pantalla = pygame.display.set_mode((ANCHO_PANTALLA, ALTO_PANTALLA))
pygame.display.set_caption("Rehabilitación Psicomotora: Módulos de Terapia")
reloj = pygame.time.Clock()
# Usamos una fuente más estética para el menú
font = pygame.font.Font(None, 74)
font_grande = pygame.font.Font(None, 100)
font_pequena = pygame.font.Font(None, 36)

# --- PUNTUACIÓN ALTA PERSISTENTE ---
# Almacena el mejor tiempo en ticks para el Modo 2 (Rotación de Muñeca).
BEST_TIME_MUÑECA_TICKS = 0 
RECORD_FILE = "record_muneca.txt"

# --- FUNCIONES DE PERSISTENCIA ---
def cargar_record():
    """Carga el mejor tiempo guardado desde un archivo de texto simple."""
    global BEST_TIME_MUÑECA_TICKS
    try:
        with open(RECORD_FILE, 'r') as f:
            BEST_TIME_MUÑECA_TICKS = int(f.read().strip())
    except FileNotFoundError:
        # Si el archivo no existe, el record se mantiene en 0 (inicial)
        BEST_TIME_MUÑECA_TICKS = 0
    except ValueError:
        # Si el archivo está corrupto o vacío, se resetea el record
        BEST_TIME_MUÑECA_TICKS = 0
        
def guardar_record(nuevo_record):
    """Guarda el nuevo mejor tiempo en el archivo de texto simple."""
    try:
        with open(RECORD_FILE, 'w') as f:
            f.write(str(nuevo_record))
    except IOError as e:
        print(f"❌ Error al intentar guardar el record: {e}")
# ---------------------------------

# --- CONFIGURACIÓN DE LA CÁMARA DE DEBUG (SE MANTIENE PARA LOS BUCLES DE JUEGO) ---
ANCHO_CAMARA_DEBUG = 420 
ALTO_CAMARA_DEBUG = 280
POS_CAMARA_DEBUG = (ANCHO_PANTALLA - ANCHO_CAMARA_DEBUG - 10, 10) 

# --- CONFIGURACIÓN DE DEDOS ---
NUM_CARRILES = 10 
ANCHO_CARRIL = ANCHO_PANTALLA // NUM_CARRILES
ALTURA_HIT_ZONE = 100
ALTURA_TILE = 60 
# COLORES_CARRILES se mantienen para los tiles de la zona de impacto
COLORES_CARRILES = [
    (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255), 
    (255, 0, 255), (238, 130, 238), (0, 0, 139), (128, 0, 0), (0, 128, 0)
]
HIT_ZONE_PATHS = [
    "rojito.png", "verde1.1.png", "ama.png", "naranja.png", "rosa.png",
    "rojito1.png", "verde2.png", "ama2.png", "naranja5.png", "rosa3.png"
]
FALLING_TILE_PATH = "hit_zone.png"
DEDO_MAPEO = [    
    (HandLandmark.PINKY_TIP, HandLandmark.PINKY_MCP),
    (HandLandmark.RING_FINGER_TIP, HandLandmark.RING_FINGER_MCP),
    (HandLandmark.MIDDLE_FINGER_TIP, HandLandmark.MIDDLE_FINGER_MCP),
    (HandLandmark.INDEX_FINGER_TIP, HandLandmark.INDEX_FINGER_MCP),
    (HandLandmark.THUMB_TIP, HandLandmark.THUMB_MCP),
    
    (HandLandmark.THUMB_TIP, HandLandmark.THUMB_MCP),
    (HandLandmark.INDEX_FINGER_TIP, HandLandmark.INDEX_FINGER_MCP),
    (HandLandmark.MIDDLE_FINGER_TIP, HandLandmark.MIDDLE_FINGER_MCP),
    (HandLandmark.RING_FINGER_TIP, HandLandmark.RING_FINGER_MCP),
    (HandLandmark.PINKY_TIP, HandLandmark.PINKY_MCP),
]

# --- PARÁMETROS DE JUEGO / TERAPIA ---
VELOCIDAD_CAIDA = 1.9
TIEMPO_ENTRE_TILES = 0.4 
TIEMPO_SIGUIENTE_TILE = 0.0
PUNTUACION_MAXIMA_DEDOS = 500

# --- Cargar Assets ---
try:
    assets_dir = os.path.join(os.path.dirname(__file__), "assets")
    
    # Se añade un placeholder para la imagen en caso de que no exista el directorio 'assets'
    try:
        IMG_FALLING_TILE_BASE = pygame.image.load(os.path.join(assets_dir, FALLING_TILE_PATH)).convert_alpha()
        IMG_FALLING_TILE = pygame.transform.scale(IMG_FALLING_TILE_BASE, (ALTURA_TILE, ALTURA_TILE))
        HIT_ZONE_IMAGES = []
        for path in HIT_ZONE_PATHS:
            img_base = pygame.image.load(os.path.join(assets_dir, path)).convert_alpha()
            scaled_img = pygame.transform.scale(img_base, (ALTURA_HIT_ZONE, ALTURA_HIT_ZONE))
            HIT_ZONE_IMAGES.append(scaled_img)
        SND_HIT = pygame.mixer.Sound(os.path.join(assets_dir, "hit_sound.mp3"))
        SND_HIT.set_volume(0.0)
    except FileNotFoundError:
        print("⚠️ Advertencia: No se encontraron todos los assets (imágenes/sonido). Usando placeholders.")
        # Placeholder Images: Un círculo blanco simple para el tile que cae
        IMG_FALLING_TILE = pygame.Surface((ALTURA_TILE, ALTURA_TILE), pygame.SRCALPHA)
        pygame.draw.circle(IMG_FALLING_TILE, (255, 255, 255), (ALTURA_TILE // 2, ALTURA_TILE // 2), ALTURA_TILE // 2 - 5, 0)
        pygame.draw.circle(IMG_FALLING_TILE, (0, 0, 0), (ALTURA_TILE // 2, ALTURA_TILE // 2), ALTURA_TILE // 2 - 5, 2)
        
        # Placeholder Images: Círculos de color para las zonas de impacto
        HIT_ZONE_IMAGES = []
        for color in COLORES_CARRILES:
            img_base = pygame.Surface((ALTURA_HIT_ZONE, ALTURA_HIT_ZONE), pygame.SRCALPHA)
            pygame.draw.circle(img_base, color, (ALTURA_HIT_ZONE // 2, ALTURA_HIT_ZONE // 2), ALTURA_HIT_ZONE // 2 - 5, 0)
            HIT_ZONE_IMAGES.append(img_base)
            
        SND_HIT = pygame.mixer.Sound(pygame.mixer.Sound(pygame.sndarray.make_sound(np.zeros((44100, 2), dtype=np.int16))))
        SND_HIT.set_volume(0.0) # Sonido mudo de placeholder
        
except Exception as e:
    # Si hay un error más grave durante la inicialización, se sale
    print(f"❌ Error al cargar assets: {e}")
    pygame.quit()
    exit()

# --- CARGAR IMAGEN DE FONDO DEL MENÚ (ELIMINADA) ---
IMG_FONDO_MENU = None
# ----------------------------------------------------------------------------------


# --- FUNCIÓN DE DIBUJO PERSONALIZADA PARA COLORES Y PUNTOS DE DEDOS (NO USADA) ---
def draw_colored_landmarks(image, hand_landmarks, mp_hands, mp_drawing):
    """
    Dibuja los landmarks de la mano con colores personalizados para cada dedo,
    asegurando que tanto las líneas como los puntos sean visibles.
    Esta función ya no se usa en el modo 1, pero se mantiene para referencia.
    """
    
    # 1. Definir especificaciones de dibujo para cada conexión y punto
    
    # Especificación por defecto para Palma (gris claro)
    PALM_SPEC = mp_drawing.DrawingSpec(color=(192, 192, 192), thickness=2, circle_radius=3) 
    
    # Especificaciones personalizadas de dedos
    THUMB_SPEC = mp_drawing.DrawingSpec(color=THUMB_COLOR, thickness=4, circle_radius=6) 
    INDEX_SPEC = mp_drawing.DrawingSpec(color=INDEX_COLOR, thickness=4, circle_radius=6)
    MIDDLE_SPEC = mp_drawing.DrawingSpec(color=MIDDLE_COLOR, thickness=4, circle_radius=6)
    RING_SPEC = mp_drawing.DrawingSpec(color=RING_COLOR, thickness=4, circle_radius=6)
    PINKY_SPEC = mp_drawing.DrawingSpec(color=PINKY_COLOR, thickness=4, circle_radius=6)
    
    # Mapeo de IDs de conexiones a la especificación de color
    connection_map = {}
    
    # Pulgar (Thumb): Landmkar ID 1-4. Conexiones: (1,2), (2,3), (3,4)
    for start, end in [(1, 2), (2, 3), (3, 4)]:
        connection_map[(start, end)] = THUMB_SPEC
        
    # Índice (Index): Landmkar ID 5-8. Conexiones: (5,6), (6,7), (7,8)
    for start, end in [(5, 6), (6, 7), (7, 8)]:
        connection_map[(start, end)] = INDEX_SPEC

    # Medio (Middle): Landmkar ID 9-12. Conexiones: (9,10), (10,11), (11,12)
    for start, end in [(9, 10), (10, 11), (11, 12)]:
        connection_map[(start, end)] = MIDDLE_SPEC

    # Anular (Ring): Landmkar ID 13-16. Conexiones: (13,14), (14,15), (15,16)
    for start, end in [(13, 14), (14, 15), (15, 16)]:
        connection_map[(start, end)] = RING_SPEC

    # Meñique (Pinky): Landmkar ID 17-20. Conexiones: (17, 18), (18, 19), (19, 20)
    for start, end in [(17, 18), (18, 19), (19, 20)]:
        connection_map[(start, end)] = PINKY_SPEC

    # 2. Iterar sobre TODAS las conexiones de la mano (Dibuja Líneas)
    for connection in mp_hands.HAND_CONNECTIONS:
        start_node = hand_landmarks.landmark[connection[0]]
        end_node = hand_landmarks.landmark[connection[1]]

        # Obtener la especificación de dibujo: usa el color del dedo si existe, sino usa el de la palma.
        spec = connection_map.get(connection, PALM_SPEC)
        
        # Convertir coordenadas normalizadas a píxeles 
        try:
              start_point = mp_drawing._normalized_to_pixel_coordinates(start_node.x, start_node.y, image.shape[1], image.shape[0])
              end_point = mp_drawing._normalized_to_pixel_coordinates(end_node.x, end_node.y, image.shape[1], image.shape[0])
        except AttributeError:
             continue

        if start_point and end_point:
              cv2.line(image, start_point, end_point, spec.color, spec.thickness)

    # 3. Dibujar los puntos (landmarks) para que sobresalgan (Dibuja Puntos)
    for id, landmark in enumerate(hand_landmarks.landmark):
        if id not in [0]: # Excluir solo la muñeca (0)
            color = PALM_SPEC.color
            radius = PALM_SPEC.circle_radius
            
            # Asignar color y radio según el dedo
            if 1 <= id <= 4: color, radius = THUMB_SPEC.color, THUMB_SPEC.circle_radius
            elif 5 <= id <= 8: color, radius = INDEX_SPEC.color, INDEX_SPEC.circle_radius
            elif 9 <= id <= 12: color, radius = MIDDLE_SPEC.color, MIDDLE_SPEC.circle_radius
            elif 13 <= id <= 16: color, radius = RING_SPEC.color, RING_SPEC.circle_radius
            elif 17 <= id <= 20: color, radius = PINKY_SPEC.color, PINKY_SPEC.circle_radius
            
            try:
                point = mp_drawing._normalized_to_pixel_coordinates(landmark.x, landmark.y, image.shape[1], image.shape[0])
            except AttributeError:
                continue

            if point:
                cv2.circle(image, point, radius, color, -1)


# --- CLASES AUXILIARES ---

class Tile:
    def __init__(self, lane, image, ancho_carril, segundos_en_caer):
        self.lane = lane
        self.image = image
        self.rect = self.image.get_rect()
        self.rect.x = (self.lane * ancho_carril) + (ancho_carril - self.rect.width) // 2
        self.speed = ALTO_PANTALLA / segundos_en_caer
        self.rect.y = -self.rect.height
    
    def update(self, dt):
        self.rect.y += self.speed * dt
    
    def draw(self, screen):
        screen.blit(self.image, self.rect)
    
    def is_off_screen(self, alto_pantalla):
        return self.rect.top > alto_pantalla
    
    def is_in_hit_zone(self, altura_hit_zone, alto_pantalla):
        hit_zone_top = alto_pantalla - altura_hit_zone
        return self.rect.bottom > hit_zone_top and self.rect.top < alto_pantalla

class Particle:
    def __init__(self, pos, color, initial_velocity_range=150, lifetime=1.0):
        self.x, self.y = pos
        self.color = color
        self.lifetime = lifetime
        self.start_time_ms = pygame.time.get_ticks()
        self.vx = random.uniform(-initial_velocity_range, initial_velocity_range)
        self.vy = random.uniform(-initial_velocity_range * 1.5, -initial_velocity_range * 0.5) 
        self.gravity = 400
        
    def is_alive(self):
        time_elapsed_s = (pygame.time.get_ticks() - self.start_time_ms) / 1000.0
        return time_elapsed_s < self.lifetime
    
    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        
    def draw(self, screen):
        time_elapsed_s = (pygame.time.get_ticks() - self.start_time_ms) / 1000.0
        progress = time_elapsed_s / self.lifetime
        if progress > 1.0: return
        
        current_radius = int(8 * (1 - progress))
        if current_radius <= 0: return
        current_alpha = int(255 * (1 - progress))
        
        particle_surf = pygame.Surface((current_radius * 2, current_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(particle_surf, (self.color[0], self.color[1], self.color[2], current_alpha), (current_radius, current_radius), current_radius)
        screen.blit(particle_surf, (self.x - current_radius, self.y - current_radius))


# --- FUNCIÓN DE PANTALLA FINAL ---
def mostrar_pantalla_final(score, screen, font, reloj, modo_texto, resultado_calidad=None, best_score=None):
    """Muestra la pantalla final y devuelve True para volver al menú, False para salir.
       Acepta 'best_score' para mostrar el récord si aplica."""
    ejecutando_final = True
    
    # Determinar si el score final es un nuevo récord (solo para fines de visualización en esta pantalla)
    is_new_record = False
    if modo_texto == "Rotación de Muñeca (Tiempo en Zona)" and best_score is not None:
        # Nota: El récord ya se actualizó en el bucle principal antes de llamar esta función.
        if score > 0 and score == best_score: 
            is_new_record = True
            
    while ejecutando_final:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False 
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m: 
                    return True 
                if event.key == pygame.K_s: 
                    return False
            
        screen.fill((20, 20, 20)) 
        
        # Título del Modo
        texto_modo = font_pequena.render(f"MODO: {modo_texto}", True, (255, 255, 0))
        rect_modo = texto_modo.get_rect(center=(ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2 - 130))
        screen.blit(texto_modo, rect_modo)
        
        # Título de Resultados
        texto_titulo_str = "¡Sesión de Rehabilitación Terminada!"
        color_titulo = (255, 255, 255)
        
        if is_new_record:
             texto_titulo_str = "¡NUEVO RÉCORD ESTABLECIDO!"
             color_titulo = (0, 255, 0)
        
        texto_titulo = font.render(texto_titulo_str, True, color_titulo)
        rect_titulo = texto_titulo.get_rect(center=(ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2 - 60))
        screen.blit(texto_titulo, rect_titulo)

        # Resultado Principal
        score_display = score
        score_label = "Puntuación"
        
        if modo_texto == "Rotación de Muñeca (Tiempo en Zona)":
            score_display = score // 60
            score_label = "Segundos en Zona (Actual)"
        elif modo_texto == "Prueba de Velocidad (180°)":
            score_display = f"{score:.2f} segundos" if score > 0 else "N/A"
            score_label = "Tiempo de Rotación"
        elif modo_texto == "Sincronización de Dedos":
            score_label = "Aciertos Totales"
            
        texto_score = font.render(f"{score_label}: {score_display}", True, (0, 255, 0))
        rect_score = texto_score.get_rect(center=(ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2 + 20))
        screen.blit(texto_score, rect_score)
        
        # Calificación (General)
        if resultado_calidad:
            if resultado_calidad == "BUENA": color_cal = (0, 255, 0)
            elif resultado_calidad == "MEDIA": color_cal = (255, 255, 0)
            else: color_cal = (255, 0, 0)

            texto_calidad = font.render(f"Calificación: {resultado_calidad}", True, color_cal)
            rect_calidad = texto_calidad.get_rect(center=(ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2 + 100))
            screen.blit(texto_calidad, rect_calidad)

        # NUEVO: Mostrar el mejor tiempo si es el modo 2
        if modo_texto == "Rotación de Muñeca (Tiempo en Zona)" and best_score is not None:
            best_score_display = best_score // 60
            
            # Si el score actual es el récord, mostrarlo en verde brillante
            if is_new_record:
                color_best = (0, 255, 255) # Cian brillante para nuevo récord
            else:
                color_best = (200, 200, 255)
            
            texto_best_score = font_pequena.render(f"Mejor Tiempo Registrado: {best_score_display}s", True, color_best)
            rect_best_score = texto_best_score.get_rect(center=(ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2 + 180))
            screen.blit(texto_best_score, rect_best_score)


        # --- OPCIONES DE REINTENTO/SALIR ---
        center_x = ANCHO_PANTALLA // 2
        # Instrucción actualizada para reflejar el cambio de tecla
        texto_menu = font_pequena.render("Presiona [M] para volver al Menú", True, (255, 255, 255))
        screen.blit(texto_menu, (center_x - texto_menu.get_width() // 2, ALTO_PANTALLA - 70))

        pygame.display.flip()
        reloj.tick(30)
    return False


# --- FUNCIÓN DE MENÚ DE INICIO (ELIMINADA) ---
# (Ya no se necesita, el lanzador se encarga de esto)
# def mostrar_menu_inicio(screen, font):
#    ...


# --- BUCLE DE JUEGO MODO DEDOS (MANTIENE DIBUJO ESTÁNDAR) ---
def bucle_dedos(pantalla, reloj, hands, cap): # Añadido 'cap'
    hit_zones_rects = []
    for i in range(NUM_CARRILES):
        x = i * ANCHO_CARRIL
        y = ALTO_PANTALLA - ALTURA_HIT_ZONE
        rect = pygame.Rect(x, y, ANCHO_CARRIL, ALTURA_HIT_ZONE)
        hit_zones_rects.append(rect)
    dedos_estado_actual = [False] * NUM_CARRILES
    dedos_estado_anterior = [False] * NUM_CARRILES
    hit_zones_activas = [False] * NUM_CARRILES
    active_tiles = []
    active_particles = [] 
    score = 0
    global TIEMPO_SIGUIENTE_TILE 
    TIEMPO_SIGUIENTE_TILE = 0.0 # Reiniciar tiempo
    ejecutando = True
    
    MAX_TILES_TO_SPAWN = 50 
    tiles_spawned = 0
    
    while ejecutando:
        dt = reloj.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT: ejecutando = False 
        
        if tiles_spawned < MAX_TILES_TO_SPAWN:
            TIEMPO_SIGUIENTE_TILE -= dt
            if TIEMPO_SIGUIENTE_TILE <= 0:
                lane_a_generar = random.randint(0, NUM_CARRILES - 1)
                new_tile = Tile(lane_a_generar, IMG_FALLING_TILE, ANCHO_CARRIL, VELOCIDAD_CAIDA)
                active_tiles.append(new_tile)
                TIEMPO_SIGUIENTE_TILE = TIEMPO_ENTRE_TILES
                tiles_spawned += 1
        
        if tiles_spawned >= MAX_TILES_TO_SPAWN and not active_tiles:
            ejecutando = False

        ret, frame = cap.read() # Usar el 'cap' pasado
        if not ret: ejecutando = False; continue
        frame = cv2.flip(frame, 1) 
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # --- MODO 1: DIBUJO ESTÁNDAR DE MEDIAPIPE ---
                mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
                
        dedos_estado_actual = [False] * NUM_CARRILES
        current_hands = {"Left": None, "Right": None}
        if results.multi_hand_landmarks and results.multi_handedness:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                handedness = results.multi_handedness[idx].classification[0].label
                current_hands[handedness] = hand_landmarks.landmark
        
        if current_hands["Left"]:
            landmarks_izq = current_hands["Left"]
            for i in range(5):
                tip, mcp = DEDO_MAPEO[i]
                dedos_estado_actual[i] = finger_down(landmarks_izq, tip, mcp)
                
        if current_hands["Right"]:
            landmarks_der = current_hands["Right"]
            for i in range(5):
                tip, mcp = DEDO_MAPEO[i + 5] 
                dedos_estado_actual[i + 5] = finger_down(landmarks_der, tip, mcp)
                
        hit_zones_activas = [False] * NUM_CARRILES
        for i in range(NUM_CARRILES):
            if dedos_estado_actual[i]:
                hit_zones_activas[i] = True 
                if not dedos_estado_anterior[i]:
                    for tile in active_tiles[:]:
                        if tile.lane == i and tile.is_in_hit_zone(ALTURA_HIT_ZONE, ALTO_PANTALLA):
                            active_tiles.remove(tile)
                            score += 10 
                            centro_zona_hit = hit_zones_rects[i].center
                            color_particula = COLORES_CARRILES[i]
                            for _ in range(15):
                                new_particle = Particle(centro_zona_hit, color_particula, lifetime=0.7)
                                active_particles.append(new_particle)
                            break 
                            
        dedos_estado_anterior = dedos_estado_actual[:]
        
        # --- Fondo blanco ---
        pantalla.fill((255, 255, 255)) 
        
        try:
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_transposed = frame_rgb.transpose([1, 0, 2])
            cam_surface = pygame.surfarray.make_surface(frame_transposed)
            cam_surface_scaled = pygame.transform.scale(cam_surface, (ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG))
            pantalla.blit(cam_surface_scaled, POS_CAMARA_DEBUG)
            pygame.draw.rect(pantalla, (0, 0, 0), (*POS_CAMARA_DEBUG, ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG), 2) # Borde negro para la cámara
        except Exception as e:
            pass 
            
        for i in range(NUM_CARRILES):
            rect_area = hit_zones_rects[i]
            img_circulo = HIT_ZONE_IMAGES[i]
            img_x = rect_area.x + (rect_area.width - img_circulo.get_width()) // 2
            img_y = rect_area.y + (rect_area.height - img_circulo.get_height()) // 2
            pantalla.blit(img_circulo, (img_x, img_y))
            if hit_zones_activas[i]:
                brillo_surf = pygame.Surface(img_circulo.get_size(), pygame.SRCALPHA)
                brillo_color = COLORES_CARRILES[i] + (100,) 
                brillo_surf.fill(brillo_color)
                pantalla.blit(brillo_surf, (img_x, img_y))
                
        for tile in active_tiles[:]:
            tile.update(dt)
            tile.draw(pantalla)
            if tile.is_off_screen(ALTO_PANTALLA):
                active_tiles.remove(tile)
                
        for particle in active_particles[:]:
            particle.update(dt)
            particle.draw(pantalla)
            if not particle.is_alive():
                active_particles.remove(particle)
                
        # Texto en fondo blanco, lo ponemos negro para que contraste
        text_surface = font.render(f"Aciertos: {score} / {MAX_TILES_TO_SPAWN * 10}", True, (0, 0, 0))
        pantalla.blit(text_surface, (10, 10))
        
        pygame.display.flip()
        
    return score

# --- BUCLE DE JUEGO MODO MUÑECA (MANTIENE DIBUJO ESTÁNDAR) ---
def bucle_muñeca(pantalla, reloj, hands, cap): # Añadido 'cap'
    score = 0
    # VARIABLES PARA LA BITÁCORA DE SESIONES
    last_session_score = 0
    was_detected_last_frame = False
    
    center_x, center_y = ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2
    inner_radius = 100
    outer_radius = 200
    ejecutando = True
    
    while ejecutando:
        dt = reloj.tick(60) / 1000.0
        for event in pygame.event.get():
            # Si se detecta un evento de salida de ventana, retornamos el score actual
            if event.type == pygame.QUIT: 
                ejecutando = False 
                # Retorna el último score registrado o el score actual si no ha habido un reinicio
                return max(score, last_session_score)
            
        ret, frame = cap.read() # Usar el 'cap' pasado
        if not ret: ejecutando = False; continue
        frame = cv2.flip(frame, 1) 
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)

        # 1. Chequeo de detección de mano en este frame
        is_detected = results.multi_hand_landmarks and results.multi_hand_landmarks[0]
        
        # LÓGICA DE FIN DE SESIÓN POR PÉRDIDA DE DETECCIÓN O SALIDA DE ZONA
        
        # Caso A: Se perdió la detección
        if was_detected_last_frame and not is_detected:
            if score > 0:
                 last_session_score = score
            score = 0 # Reinicia el score actual
            
        # Caso B: Se redetecta la mano (inicia nueva sesión)
        if is_detected and not was_detected_last_frame:
            # No reseteamos last_session_score aquí, solo reiniciamos el score actual
            score = 0 
            
        # 2. Dibujo de pantalla y lógica de score
        pantalla.fill((0, 50, 80)) 
        pygame.draw.circle(pantalla, (50, 50, 200), (center_x, center_y), outer_radius, 5)
        
        if is_detected: # Solo si hay detección de mano
            hand_landmarks = results.multi_hand_landmarks[0]
            wrist_landmark = hand_landmarks.landmark[HandLandmark.WRIST]
            wrist_x = int(wrist_landmark.x * ANCHO_PANTALLA)
            wrist_y = int(wrist_landmark.y * ALTO_PANTALLA)
            distance = math.hypot(wrist_x - center_x, wrist_y - center_y)
            
            if distance > inner_radius and distance < outer_radius:
                color = (0, 255, 0)
                score += 1
                feedback_text = "¡ROTACIÓN ACTIVA! Mantenlo ahí."
            else:
                color = (255, 100, 0)
                # Caso C: Sale de la zona mientras está detectado: Finaliza la sesión y la guarda
                if score > 0:
                    last_session_score = score # Guarda la sesión completa
                    score = 0 # Resetea para la siguiente sesión
                    feedback_text = "¡FALLO! Reinicia el movimiento."
                else:
                    feedback_text = "Mueve la muñeca al círculo exterior."

            pygame.draw.circle(pantalla, color, (wrist_x, wrist_y), 20)
            text_surface = font_pequena.render(feedback_text, True, color)
            pantalla.blit(text_surface, (10, ALTO_PANTALLA - 50))
            
            try:
                # Dibuja los landmarks de MediaPipe
                mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            except Exception:
                pass
            
            was_detected_last_frame = True
        
        else: # Si NO hay detección
            feedback_text = "Esperando detección de mano..."
            text_surface = font_pequena.render(feedback_text, True, (255, 255, 100))
            pantalla.blit(text_surface, (10, ALTO_PANTALLA - 50))
            
            was_detected_last_frame = False # Asegura el estado

        
        # 3. Dibujo de Cámara y Scores
        try:
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_transposed = frame_rgb.transpose([1, 0, 2])
            cam_surface = pygame.surfarray.make_surface(frame_transposed)
            cam_surface_scaled = pygame.transform.scale(cam_surface, (ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG))
            pantalla.blit(cam_surface_scaled, POS_CAMARA_DEBUG)
            pygame.draw.rect(pantalla, (255, 255, 255), (*POS_CAMARA_DEBUG, ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG), 2)
        except Exception as e:
            pass 
        
        # Mostrar score actual (Tiempo en Zona)
        current_score_sec = score // 60
        text_surface_score = font.render(f"Tiempo en Zona: {current_score_sec}s", True, (255, 255, 255))
        pantalla.blit(text_surface_score, (10, 10))
        
        # MOSTRAR BITÁCORA (Última Sesión)
        if last_session_score > 0:
             last_score_sec = last_session_score // 60
             # Se muestra justo debajo del score actual
             text_last_score = font_pequena.render(f"Última Sesión: {last_score_sec}s", True, (200, 200, 255))
             pantalla.blit(text_last_score, (10, 80)) 

        pygame.display.flip()
    # Si el bucle termina por otras razones, devuelve el score de la última sesión
    return max(score, last_session_score)

# --- BUCLE DE PRUEBA DE VELOCIDAD (MANTIENE DIBUJO ESTÁNDAR) ---
def bucle_prueba_rotacion(pantalla, reloj, hands, cap): # Añadido 'cap'
    TARGET_ANGLE_START = -80  
    TARGET_ANGLE_END = 80     
    state = "READY" 
    start_time = 0.0
    elapsed_time = 0.0
    center_x, center_y = ANCHO_PANTALLA // 2, ALTO_PANTALLA // 2
    text_ready = font.render("Gira la palma hacia el RANGO ROJO para empezar.", True, (255, 50, 50))
    text_go = font.render("¡Gira la palma 180° hacia el RANGO VERDE!", True, (0, 255, 0))
    ejecutando = True
    while ejecutando:
        dt = reloj.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT: ejecutando = False 
        ret, frame = cap.read() # Usar el 'cap' pasado
        if not ret: ejecutando = False; continue
        frame = cv2.flip(frame, 1) 
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        results = hands.process(rgb_frame)
        
        pantalla.fill((30, 30, 30))
        current_angle = None
        
        if results.multi_hand_landmarks and results.multi_hand_landmarks[0]:
            hand_landmarks = results.multi_hand_landmarks[0].landmark
            current_angle = get_wrist_angle(hand_landmarks, ANCHO_PANTALLA, ALTO_PANTALLA)
            
            try:
                # MODO 3: Usar dibujo por defecto de MediaPipe
                mp_drawing.draw_landmarks(frame, results.multi_hand_landmarks[0], mp_hands.HAND_CONNECTIONS)
            except Exception:
                pass 
                
        # --- LÓGICA DE LA PRUEBA DE VELOCIDAD ---
        if current_angle is not None:
            if state == "READY":
                if current_angle < TARGET_ANGLE_START:
                    state = "START"
                    start_time = time.time()
            elif state == "START":
                elapsed_time = time.time() - start_time
                if current_angle > TARGET_ANGLE_END:
                    elapsed_time = time.time() - start_time
                    ejecutando = False 
                pantalla.blit(text_go, (center_x - text_go.get_width() // 2, 100))
            
            text_time = font_pequena.render(f"Tiempo: {elapsed_time:.2f} s", True, (255, 255, 255))
            pantalla.blit(text_time, (10, 10))
            text_angle = font.render(f"Ángulo Actual: {current_angle:.1f}°", True, (255, 255, 255))
            pantalla.blit(text_angle, (center_x - text_angle.get_width() // 2, ALTO_PANTALLA - 100))

        if state == "READY":
            pantalla.blit(text_ready, (center_x - text_ready.get_width() // 2, 100))
        
        try:
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_transposed = frame_rgb.transpose([1, 0, 2])
            cam_surface = pygame.surfarray.make_surface(frame_transposed)
            cam_surface_scaled = pygame.transform.scale(cam_surface, (ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG))
            pantalla.blit(cam_surface_scaled, POS_CAMARA_DEBUG)
            pygame.draw.rect(pantalla, (255, 255, 255), (*POS_CAMARA_DEBUG, ANCHO_CAMARA_DEBUG, ALTO_CAMARA_DEBUG), 2)
        except Exception as e:
            pass 
            
        pygame.display.flip()
    return elapsed_time 

# --- FLUJO PRINCIPAL DEL PROGRAMA (MODIFICADO) ---
def run_game(modo_elegido, cap):
    """Función principal que ejecuta un módulo del juego"""
    
    # Determinar el número de manos para el rastreo
    max_hands_config = 2 if modo_elegido == 1 else 1

    with mp_hands.Hands(min_detection_confidence=0.6, 
                        min_tracking_confidence=0.6, 
                        max_num_hands=max_hands_config) as hands:
        
        score_final = 0
        modo_texto = ""
        resultado_calidad = None
        best_score_display = None # Se inicializa para pasar al final

        if modo_elegido == 1:
            score_final = bucle_dedos(pantalla, reloj, hands, cap)
            modo_texto = "Sincronización de Dedos"
            
            # Clasificación de Sincronización
            if score_final >= 500:
                resultado_calidad = "BUENA"
            elif score_final >= 300:
                resultado_calidad = "MEDIA"
            else: 
                resultado_calidad = "MALA"

        elif modo_elegido == 2:
            score_final = bucle_muñeca(pantalla, reloj, hands, cap)
            modo_texto = "Rotación de Muñeca (Tiempo en Zona)"
            
            # --- LÓGICA DE MEJOR TIEMPO (MODO 2) PERSISTENTE ---
            if score_final > 0 and score_final > BEST_TIME_MUÑECA_TICKS:
                BEST_TIME_MUÑECA_TICKS = score_final
                guardar_record(BEST_TIME_MUÑECA_TICKS)
            best_score_display = BEST_TIME_MUÑECA_TICKS
            
        elif modo_elegido == 3:
            score_final = bucle_prueba_rotacion(pantalla, reloj, hands, cap)
            modo_texto = "Prueba de Velocidad (180°)"
            
            # Clasificación de Velocidad
            if score_final > 0:
                if score_final < 5.0: 
                    resultado_calidad = "BUENA"
                elif score_final < 10.0: 
                    resultado_calidad = "MEDIA"
                else: 
                    resultado_calidad = "MALA"
            
    # 3. Mostrar Resultados Finales
    # El bucle de "mostrar_pantalla_final" se ejecutará hasta que el usuario
    # cierre la ventana (evento QUIT), lo que hará que la función devuelva False.
    # Ya no preguntamos por 'M' o 'S'.
    if 'score_final' in locals():
        mostrar_pantalla_final(score_final, pantalla, font, reloj, modo_texto, resultado_calidad, best_score=best_score_display)


if __name__ == "__main__":
    # --- NUEVA LÓGICA DE INICIO ---
    # 1. Configurar el lector de argumentos
    parser = argparse.ArgumentParser(description="Ejecuta un módulo de terapia de rehabilitación.")
    parser.add_argument("--modo", type=int, required=True, choices=[1, 2, 3],
                        help="El módulo de juego a ejecutar (1, 2, o 3).")
    
    args = parser.parse_args()
    
    # 2. Configurar la cámara y Cargar el récord
    cap = cv2.VideoCapture(1)
    if not cap.isOpened():
        print("❌ Error: No se puede acceder a la cámara. Verifica si otra aplicación la está usando.")
        pygame.quit()
        exit()

    cargar_record()
    print(f"✅ ¡Iniciando Módulo {args.modo}!")

    # 3. Ejecutar el módulo de juego UNA SOLA VEZ
    run_game(args.modo, cap)

    # --- Cierre del Programa ---
    # Cuando el juego y la pantalla final terminan, el script simplemente finaliza.
    cap.release()
    cv2.destroyAllWindows()
    pygame.mixer.music.stop()
    pygame.quit()
    print(f"✅ Módulo {args.modo} terminado. Volviendo al lanzador.")