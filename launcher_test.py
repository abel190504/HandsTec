import sys
import subprocess
import os
import random
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, 
    QPushButton, QLabel, QFrame
)
from PySide6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, Property, QRect, QSize,
    QThread, Signal
)
from PySide6.QtGui import QColor, QMovie # QMovie ya no es necesario, pero no estorba

# --- ESTILOS QSS (CSS para Qt) ---
# ... (STYLESHEET sin cambios) ...
STYLESHEET = """
    /* Fondo base de la ventana */
    QMainWindow#MainWindow {
        /* Este gradiente será animado por el código */
        background-color: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 #0a0a1a, stop: 1 #1a1a2e
        );
    }

    /* Título principal */
    #TitleLabel {
        font-size: 52px;
        font-weight: bold;
        color: #ffffff;
        padding-bottom: 5px;
    }
    
    /* Subtítulo */
    #SubtitleLabel {
        font-size: 24px;
        color: #c0c0e0;
        padding-bottom: 25px;
    }

    /* Estilo de los Botones "3D" */
    QPushButton {
        font-size: 22px;
        font-weight: bold;
        color: #e0e0ff;
        
        /* Gradiente para dar volumen */
        background-color: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 #5a5a7a, stop:1 #4a4a6a
        );
        
        padding: 15px;
        border-radius: 18px; /* Bordes redondeados */
        min-width: 600px;
        min-height: 50px;
        margin-bottom: 10px;
        
        /* Efecto 3D con bordes de 2px */
        border: 2px solid #3a3a5a;
        border-top-color: #6a6a8a;  /* Borde superior más claro */
    }

    /* Efecto "Brillo" al pasar el mouse (hover) */
    QPushButton:hover {
        background-color: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 #6a6a8a, stop:1 #5a5a7a
        );
        color: #ffffff;
        
        /* Borde de "brillo" cian */
        border: 2px solid #33ccff;
    }
    
    /* Efecto al presionar */
    QPushButton:pressed {
        /* Se invierte el gradiente y el borde para simular presión */
        background-color: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 #4a4a6a, stop:1 #5a5a7a
        );
        border: 2px solid #6a6a8a;
        border-top-color: #3a3a5a;
        padding-top: 18px; /* Mueve el texto */
        padding-bottom: 12px;
    }
"""

# --- (MODIFICADA) Clase para la Pantalla de Carga ---
class LoadingWindow(QWidget):
    """
    Una ventana sin bordes a pantalla completa que muestra una BARRA ANIMADA y texto.
    """
    def __init__(self, text="Cargando..."):
        super().__init__()
        
        # --- Configuración de la Ventana ---
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("""
            QWidget {
                background-color: #1a1a2e; /* Fondo oscuro (como el menú) */
            }
            QLabel#LoadingText {
                color: #ffffff;
                font-size: 24px;
                font-weight: bold;
            }
        """)
        
        # --- Layout Centrado ---
        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.setContentsMargins(30, 30, 30, 30)
        self.layout.setSpacing(25) # Espacio entre texto y barra

        # --- Texto de Carga ---
        self.label_texto = QLabel(text)
        self.label_texto.setObjectName("LoadingText")
        self.label_texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.addWidget(self.label_texto)

        # --- Contenedor de la Barra de Carga (el "carril") ---
        # Ancho total de la barra
        self.bar_width = 500
        self.bar_height = 20
        
        self.progress_bar_container = QFrame(self)
        self.progress_bar_container.setMinimumSize(QSize(self.bar_width, self.bar_height))
        self.progress_bar_container.setMaximumSize(QSize(self.bar_width, self.bar_height))
        self.progress_bar_container.setStyleSheet(f"""
            QFrame {{
                background-color: #4a4a6a; /* Fondo gris oscuro */
                border-radius: {self.bar_height // 2}px; /* Redondeado */
            }}
        """)

        # --- Barra Animada (el bloque que se mueve) ---
        self.animated_bar_width = 150 # Ancho del bloque
        
        self.animated_bar = QFrame(self.progress_bar_container)
        self.animated_bar.setGeometry(-self.animated_bar_width, 0, self.animated_bar_width, self.bar_height)
        self.animated_bar.setStyleSheet(f"""
            QFrame {{
                background-color: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0, 
                    stop:0 #33ccff, stop:1 #0077aa
                ); /* Gradiente cian */
                border-radius: {self.bar_height // 2}px;
            }}
        """)
        
        self.layout.addWidget(self.progress_bar_container)
        self.setLayout(self.layout)

        # --- Configurar Animación ---
        self.anim = QPropertyAnimation(self.animated_bar, b"geometry")
        self.anim.setDuration(1500) # 1.5 segundos por ciclo
        
        # Inicia fuera de la pantalla (izquierda)
        self.anim.setStartValue(QRect(-self.animated_bar_width, 0, self.animated_bar_width, self.bar_height))
        # Termina fuera de la pantalla (derecha)
        self.anim.setEndValue(QRect(self.bar_width, 0, self.animated_bar_width, self.bar_height))
        
        self.anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.anim.setLoopCount(-1) # Bucle infinito
        self.anim.start()


# --- Clase Hilo "Worker" ---
# ... (GameWorker sin cambios) ...
class GameWorker(QThread):
    finished = Signal()
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
    def run(self):
        print(f"DEBUG (Worker): Hilo iniciado. Cargando Módulo {self.mode}...")
        script_path = os.path.join(os.path.dirname(__file__), "juego_rehabilitacion.py")
        python_executable_path = sys.executable 
        try:
            subprocess.run(
                [python_executable_path, script_path, "--modo", str(self.mode)],
                check=True
            )
        except subprocess.CalledProcessError as e:
            print(f"Error al ejecutar el juego: {e}")
        except FileNotFoundError:
            print(f"Error: No se encontró el archivo 'juego_rehabilitacion.py' en {script_path}")
        print(f"DEBUG (Worker): Juego terminado. Emitiendo señal 'finished'.")
        self.finished.emit()


# --- Clase Principal del Lanzador ---
# ... (MainLauncher sin cambios) ...
class MainLauncher(QMainWindow):
    def getBackgroundColor(self):
        return self._backgroundColor

    def setBackgroundColor(self, color):
        self._backgroundColor = color
        self.setStyleSheet(
            f"""
            QMainWindow#MainWindow {{
                background-color: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 {color.name()}, stop: 1 #1a1a2e
                );
            }}
            """
        )
    
    backgroundColor = Property(QColor, getBackgroundColor, setBackgroundColor)

    def __init__(self):
        print("DEBUG: Iniciando __init__ de la ventana")
        super().__init__()
        
        # Obtenemos la geometría de la pantalla principal
        self.screen_geometry = QApplication.primaryScreen().geometry()
        
        self.setObjectName("MainWindow") 
        self.setWindowTitle("Lanzador de Terapia de Rehabilitación")
        # self.setGeometry(100, 100, 1280, 720) # <-- ELIMINADO: Ya no se usa un tamaño fijo

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)

        title = QLabel("Terapia de Rehabilitación")
        title.setObjectName("TitleLabel")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        subtitle = QLabel("Selecciona el Módulo a Practicar")
        subtitle.setObjectName("SubtitleLabel")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(title)
        layout.addWidget(subtitle)

        btn_dedos = QPushButton("1. Rehabilitación de Dedos (Sincronización)")
        btn_muneca = QPushButton("2. Rehabilitación de Muñeca (Tiempo en Zona)")
        btn_velocidad = QPushButton("3. Prueba de Velocidad (Rotación 180°)")
        btn_salir = QPushButton("Salir del Programa")
        
        btn_dedos.clicked.connect(lambda: self.start_game(1))
        btn_muneca.clicked.connect(lambda: self.start_game(2))
        btn_velocidad.clicked.connect(lambda: self.start_game(3))
        btn_salir.clicked.connect(self.close)
        
        layout.addWidget(btn_dedos)
        layout.addWidget(btn_muneca)
        layout.addWidget(btn_velocidad)
        layout.addSpacing(40)
        layout.addWidget(btn_salir)
        
        self.init_particles()
        
        self._backgroundColor = QColor("#0a0a1a")
        self.anim = QPropertyAnimation(self, b"backgroundColor")
        self.anim.setStartValue(QColor("#0a0a1a"))
        self.anim.setEndValue(QColor("#2a2a4a"))
        self.anim.setDuration(5000)
        self.anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.anim.setLoopCount(-1)
        self.anim.setDirection(QPropertyAnimation.Direction.Forward)
        self.anim.finished.connect(
            lambda: self.anim.setDirection(
                QPropertyAnimation.Direction.Backward if self.anim.direction() == QPropertyAnimation.Direction.Forward else QPropertyAnimation.Direction.Forward
            ) or self.anim.start()
        )
        self.anim.start()

        self.game_worker = None
        self.loading_screen = None
        
        print("DEBUG: __init__ de la ventana completado")

    def init_particles(self):
        """Crea y anima múltiples 'partículas' (QFrames)"""
        self.particles = []
        self.particle_anims = []
        
        # Usamos la geometría de la pantalla que obtuvimos en __init__
        window_width = self.screen_geometry.width()
        window_height = self.screen_geometry.height()

        for _ in range(30): # Crear 30 partículas
            size = random.randint(5, 20)
            opacity = random.randint(20, 70) # Opacidad baja (de 0 a 255)
            
            p = QFrame(self) # Padre es la QMainWindow
            
            p.setStyleSheet(f"""
                background-color: qradialgradient(
                    cx:0.5, cy:0.5, radius: 0.5,
                    fx:0.5, fy:0.5,
                    stop:0 rgba(200, 220, 255, {opacity}), 
                    stop:1 rgba(200, 220, 255, 0)
                );
                border-radius: {size // 2}px;
            """)
            
            startX = random.randint(0, window_width)
            startY = window_height + random.randint(10, 100)
            p.setGeometry(startX, startY, size, size)

            anim = QPropertyAnimation(p, b"geometry")
            
            duration = random.randint(10000, 30000) # 10 a 30 segundos
            anim.setDuration(duration)
            
            anim.setStartValue(QRect(startX, startY, size, size))
            
            endX = startX + random.randint(-window_width // 4, window_width // 4) # Deriva horizontal
            endY = -size # Mover hasta arriba y fuera
            
            endX = max(0, min(endX, window_width - size)) 
            
            anim.setEndValue(QRect(endX, endY, size, size))
            anim.setEasingCurve(QEasingCurve.Type.InOutSine)
            anim.setLoopCount(-1) # Bucle infinito
            anim.start()

            self.particles.append(p)
            self.particle_anims.append(anim)
            
            p.lower() # <-- MUY IMPORTANTE: Pone la partícula detrás del widget central

    def start_game(self, mode):
        print(f"DEBUG (GUI): Botón presionado. Iniciando módulo {mode}...")
        
        self.hide()
        
        self.loading_screen = LoadingWindow(f"Cargando Módulo {mode}...")
        self.loading_screen.showFullScreen()
        
        self.game_worker = GameWorker(mode)
        self.game_worker.finished.connect(self.on_game_finished)
        self.game_worker.start()
        
    def on_game_finished(self):
        print("DEBUG (GUI): Señal 'finished' recibida. Limpiando...")
        
        self.loading_screen.close()
        self.show()
        
        self.loading_screen = None
        self.game_worker = None


# --- Bucle principal de la aplicación ---
if __name__ == "__main__":
    # ... (código de __main__ sin cambios) ...
    print("DEBUG: 1. Creando QApplication")
    app = QApplication(sys.argv)
    
    app.setStyleSheet(STYLESHEET) 
    
    print("DEBUG: 2. Creando la ventana (MainLauncher)")
    window = MainLauncher()
    
    print("DEBUG: 3. Mostrando la ventana (window.show())")
    # window.show() # <-- CAMBIADO
    window.showFullScreen() # <-- AHORA SE MUESTRA EN PANTALLA COMPLETA
    
    print("DEBUG: 4. Iniciando bucle de eventos (app.exec())")
    sys.exit(app.exec())