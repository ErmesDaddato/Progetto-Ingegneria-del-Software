"""
Modulo View: Autenticazione
Gestisce l'interfaccia grafica per il Login e il Recupero Password tramite PyQt6.
Cattura e gestisce graficamente le eccezioni provenienti dall'AccountController.
"""

from typing import TYPE_CHECKING, Callable, Dict, Any
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox, QStackedWidget
)
from PyQt6.QtCore import Qt

# Import delle eccezioni specifiche dal controller per la gestione mirata
from controller.account_controller import (
    AutenticazioneFallitaError,
    DatiNonValidiError,
    StorageErroreRete,
    AccountBloccatoSospesoError
)

if TYPE_CHECKING:
    from controller.account_controller import AccountController


class AuthWindow(QWidget):
    """
    Finestra principale di autenticazione.
    Usa un QStackedWidget per alternare tra form di Login e form di Recupero Password.
    """

    def __init__(self, account_controller: 'AccountController', on_login_success: Callable[[Dict[str, Any]], None]):
        """
        Inizializza la view di autenticazione.

        Args:
            account_controller: Istanza del controller per la logica utente.
            on_login_success: Callback da invocare (es. dal main) quando il login va a buon fine,
                              passando i dati dell'utente loggato per aprire la dashboard corretta.
        """
        super().__init__()
        self.controller = account_controller
        self.on_login_success = on_login_success

        self.setWindowTitle("GestionaleVolley - Autenticazione")
        self.resize(400, 300)

        # Layout principale
        self.main_layout = QVBoxLayout(self)

        # Stack per gestire le due schermate nella stessa finestra
        self.stack = QStackedWidget(self)
        self.main_layout.addWidget(self.stack)

        # Inizializzazione delle due view secondarie
        self._setup_login_ui()
        self._setup_recovery_ui()

    def _setup_login_ui(self) -> None:
        """Costruisce il form di Login."""
        login_widget = QWidget()
        layout = QVBoxLayout(login_widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("<h2>Accesso Gestionale</h2>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Inserisci la tua email")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Inserisci la tua password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)

        login_btn = QPushButton("Login")
        login_btn.clicked.connect(self.handle_login)

        recovery_btn = QPushButton("Password Dimenticata?")
        recovery_btn.setFlat(True)
        recovery_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))

        layout.addWidget(title)
        layout.addWidget(QLabel("Email:"))
        layout.addWidget(self.email_input)
        layout.addWidget(QLabel("Password:"))
        layout.addWidget(self.password_input)
        layout.addSpacing(15)
        layout.addWidget(login_btn)
        layout.addWidget(recovery_btn)

        self.stack.addWidget(login_widget)

    def _setup_recovery_ui(self) -> None:
        """Costruisce il form di Recupero Password."""
        recovery_widget = QWidget()
        layout = QVBoxLayout(recovery_widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("<h2>Recupero Credenziali</h2>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info_label = QLabel("Inserisci l'email associata al tuo account.\nRiceverai le istruzioni per il recupero.")
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.recovery_email_input = QLineEdit()
        self.recovery_email_input.setPlaceholderText("La tua email")

        recover_btn = QPushButton("Invia Richiesta")
        recover_btn.clicked.connect(self.handle_recovery)

        back_btn = QPushButton("Torna al Login")
        back_btn.setFlat(True)
        back_btn.clicked.connect(lambda: self.stack.setCurrentIndex(0))

        layout.addWidget(title)
        layout.addWidget(info_label)
        layout.addSpacing(10)
        layout.addWidget(self.recovery_email_input)
        layout.addSpacing(15)
        layout.addWidget(recover_btn)
        layout.addWidget(back_btn)

        self.stack.addWidget(recovery_widget)

    def handle_login(self) -> None:
        """Raccoglie i dati della GUI, chiama il controller e gestisce esiti o errori in modo bulletproof."""
        email = self.email_input.text().strip()
        password = self.password_input.text()

        if not email or not password:
            QMessageBox.warning(self, "Campi Incompleti", "Per favore, compila sia l'email che la password.")
            return

        try:
            # Chiamata al layer di business
            utente_dati = self.controller.effettuaLogin(email, password)

            # Se arriviamo qui, il login è andato a buon fine
            QMessageBox.information(self, "Login Effettuato", f"Benvenuto, {utente_dati.get('nome')}!")

            # Deleghiamo al main la logica di apertura della dashboard corretta in base al ruolo
            if self.on_login_success:
                self.on_login_success(utente_dati)

        except DatiNonValidiError as e:
            QMessageBox.warning(self, "Errore di Validazione", str(e))
        except AutenticazioneFallitaError as e:
            QMessageBox.critical(self, "Accesso Negato", str(e))
        except AccountBloccatoSospesoError as e:
            # Cattura specifica per gli account BLOCCATI o SOSPESI
            QMessageBox.critical(self, "Account Temporaneamente Inattivo", str(e))
        except StorageErroreRete as e:
            QMessageBox.critical(self, "Errore di Sistema", f"Impossibile accedere ai dati:\n{str(e)}")
        except Exception as e:
            # Fallback generico per evitare crash
            QMessageBox.critical(self, "Errore Fatale", f"Si è verificato un errore imprevisto:\n{str(e)}")

    def handle_recovery(self) -> None:
        """Gestisce la richiesta di recupero credenziali interrogando il controller."""
        email = self.recovery_email_input.text().strip()

        if not email:
            QMessageBox.warning(self, "Campo Incompleto", "Inserisci un'email valida per il recupero.")
            return

        try:
            self.controller.recuperaCredenziali(email)
            QMessageBox.information(
                self,
                "Richiesta Inviata",
                "Se l'indirizzo è presente nei nostri sistemi, riceverai a breve un'email."
            )
            # Svuota il campo e torna al login
            self.recovery_email_input.clear()
            self.stack.setCurrentIndex(0)

        except DatiNonValidiError as e:
            QMessageBox.warning(self, "Errore", str(e))
        except StorageErroreRete as e:
            QMessageBox.critical(self, "Errore di Sistema", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore Fatale", f"Si è verificato un errore imprevisto:\n{str(e)}")