# file: main.py
import sys
from typing import Dict, Any
from PyQt6.QtWidgets import QApplication, QMessageBox

# Importazione Livello Persistenza (Model)
from model.storage import StorageManager, DatabaseCorrottoError, StorageError

# Importazione Logica di Business (Controller)
from controller.account_controller import AccountController
from controller.document_controller import DocumentController
from controller.payment_controller import PaymentController
from controller.sport_controller import SportController

# Importazione Interfacce Grafiche (View)
from view.auth_view import AuthWindow
from view.admin_dashboard import AdminDashboard
from view.atleta_dashboard import AtletaDashboard
from view.allenatore_dashboard import AllenatoreDashboard

class GestionaleVolleyApp:
    """
    Classe core (Entry Point) che funge da supervisore architetturale MVC.
    Istanzia lo storage, inietta le dipendenze nei controller e smista le view.
    """
    def __init__(self) -> None:
        # Inizializza l'applicazione PyQt6
        self.app = QApplication(sys.argv)
        self.current_window = None

        # 1. Inizializzazione dello StorageManager con gestione errori bulletproof
        try:
            self.storage_manager = StorageManager("database.json")
        except DatabaseCorrottoError as e:
            self._mostra_errore_critico("Ripristino Database di Emergenza", str(e), fatal=False)
            self.storage_manager = StorageManager("database.json")
        except StorageError as e:
            self._mostra_errore_critico("Errore Sistema Fatale", str(e), fatal=True)

        # 2. Istanziazione dei 4 Controller principali iniettando il DAL (Dependency Injection)
        self.account_controller = AccountController(self.storage_manager)
        self.document_controller = DocumentController(self.storage_manager)
        self.payment_controller = PaymentController(self.storage_manager)
        self.sport_controller = SportController(self.storage_manager)

    def _mostra_errore_critico(self, titolo: str, messaggio: str, fatal: bool = False) -> None:
        """Helper centralizzato per visualizzare errori bloccanti al livello più alto del software."""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle(titolo)
        msg_box.setText(messaggio)
        msg_box.exec()
        if fatal:
            sys.exit(1)

    def avvia(self) -> None:
        """Punto di ingresso visivo: mostra la schermata di login e mette in loop l'app."""
        self.mostra_login()
        sys.exit(self.app.exec())

    def mostra_login(self) -> None:
        """Inizializza la finestra di login agganciando il routing post-autenticazione."""
        self.current_window = AuthWindow(
            account_controller=self.account_controller,
            on_login_success=self.gestisci_accesso_avvenuto
        )
        self.current_window.show()

    def gestisci_logout(self) -> None:
        """Callback iniettata nelle View per distruggerle e tornare in sicurezza alla AuthWindow."""
        if self.current_window:
            self.current_window.close()
        self.mostra_login()

    def gestisci_accesso_avvenuto(self, utente_dati: Dict[str, Any]) -> None:
        """
        Callback invocata dalla AuthWindow quando il login va a buon fine.
        Verifica il ruolo dell'utente ed esegue il routing verso la dashboard adeguata.
        """
        ruolo = str(utente_dati.get("ruolo", "")).upper()
        try:
            # Distruzione pulita della finestra di login corrente
            if self.current_window:
                self.current_window.close()

            # --- ROUTING (Pattern Factory Logico) ---
            if ruolo == "AMMINISTRATORE":
                self.current_window = AdminDashboard(
                    account_ctr=self.account_controller,
                    doc_ctr=self.document_controller,
                    pay_ctr=self.payment_controller,
                    sport_ctr=self.sport_controller,
                    on_logout=self.gestisci_logout
                )
            elif ruolo == "ATLETA":
                self.current_window = AtletaDashboard(
                    account_ctr=self.account_controller,
                    doc_ctr=self.document_controller,
                    pay_ctr=self.payment_controller,
                    sport_ctr=self.sport_controller,  # <-- INIEZIONE AGGIUNTA PER RF27 (Calendario Atleta)
                    utente_corrente=utente_dati,
                    on_logout=self.gestisci_logout
                )
            elif ruolo == "ALLENATORE":
                self.current_window = AllenatoreDashboard(
                    sport_ctr=self.sport_controller,
                    account_ctr=self.account_controller,
                    utente_corrente=utente_dati,
                    on_logout=self.gestisci_logout
                )
            else:
                raise ValueError(f"Livello di accesso non autorizzato o sconosciuto: {ruolo}")

            # Mostra la Dashboard preposta
            self.current_window.show()

        except Exception as e:
            self._mostra_errore_critico("Errore di Routing", f"Impossibile caricare il profilo:\n{str(e)}")
            self.mostra_login()

if __name__ == '__main__':
    gestionale = GestionaleVolleyApp()
    gestionale.avvia()