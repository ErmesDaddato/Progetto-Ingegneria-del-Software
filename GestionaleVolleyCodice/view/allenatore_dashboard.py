# file: view/allenatore_dashboard.py

from typing import TYPE_CHECKING, Optional, Dict, Any, List, Callable
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QDialog, QDialogButtonBox,
    QCheckBox, QScrollArea, QButtonGroup, QRadioButton, QFormLayout
)
from PyQt6.QtCore import Qt

# Import tipizzati per Dependency Injection (risoluzione riferimenti circolari)
if TYPE_CHECKING:
    from controller.sport_controller import SportController
    from controller.account_controller import AccountController


# =========================================================================
# FINESTRE DI DIALOGO (DIALOGS) PER L'ALLENATORE
# =========================================================================

class ConvocazioniCoachDialog(QDialog):
    """Dialog per consentire all'allenatore di selezionare gli atleti da convocare."""

    def __init__(self, atleti: List[Dict[str, Any]], selezionati_precedenti: List[int] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Gestione Convocazioni - Area Coach")
        self.setMinimumWidth(350)
        self.atleti = atleti
        self.selezionati_precedenti = selezionati_precedenti or []
        self.checkboxes: Dict[str, QCheckBox] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        info_label = QLabel("Seleziona gli atleti da convocare per questo evento:")
        layout.addWidget(info_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)

        for atleta in self.atleti:
            id_atleta_int = atleta.get("id")
            id_atleta = str(id_atleta_int) if id_atleta_int is not None else ""
            nome_completo = f"[{id_atleta}] {atleta.get('nome', '')} {atleta.get('cognome', '')}"

            chk = QCheckBox(nome_completo)
            if id_atleta_int in self.selezionati_precedenti:
                chk.setChecked(True)

            self.checkboxes[id_atleta] = chk
            scroll_layout.addWidget(chk)

        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_selezionati(self) -> List[str]:
        """Ritorna la lista degli ID atleti le cui checkbox sono spuntate."""
        return [id_atl for id_atl, chk in self.checkboxes.items() if chk.isChecked()]


class PresenzeCoachDialog(QDialog):
    """Dialog per la rilevazione delle presenze (riservato agli atleti già convocati)."""

    def __init__(self, atleti_convocati: List[Dict[str, Any]], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rilevazione Presenze - Area Coach")
        self.setMinimumWidth(450)
        self.atleti = atleti_convocati
        self.button_groups: Dict[str, QButtonGroup] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        info_label = QLabel("Segna la presenza o l'assenza per gli atleti convocati:")
        layout.addWidget(info_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QFormLayout(scroll_widget)

        for atleta in self.atleti:
            id_atleta = str(atleta.get("id", ""))
            nome_completo = f"[{id_atleta}] {atleta.get('nome', '')} {atleta.get('cognome', '')}"

            group = QButtonGroup(self)
            rb_presente = QRadioButton("Presente")
            rb_assente = QRadioButton("Assente")
            rb_assente.setChecked(True)  # Default: Assente se non diversamente specificato

            group.addButton(rb_presente, 1)
            group.addButton(rb_assente, 2)
            self.button_groups[id_atleta] = group

            row_layout = QHBoxLayout()
            row_layout.addWidget(rb_presente)
            row_layout.addWidget(rb_assente)
            scroll_layout.addRow(QLabel(nome_completo), row_layout)

        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_presenze(self) -> Dict[str, str]:
        """Ritorna un dizionario con mappatura {id_atleta: StatoPresenza}."""
        presenze: Dict[str, str] = {}
        for id_atleta, group in self.button_groups.items():
            checked_id = group.checkedId()
            presenze[id_atleta] = "Presente" if checked_id == 1 else "Assente"
        return presenze


# =========================================================================
# MAIN WINDOW: DASHBOARD ALLENATORE
# =========================================================================

class AllenatoreDashboard(QMainWindow):
    """
    View principale riservata all'Allenatore.
    Permette la visualizzazione del calendario eventi, gestione convocazioni e presenze.
    """

    def __init__(
            self,
            sport_ctr: 'SportController',
            account_ctr: 'AccountController',
            utente_corrente: Dict[str, Any],
            on_logout: Callable[[], None],
            parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)

        # Iniezione delle dipendenze
        self.sport_ctr = sport_ctr
        self.account_ctr = account_ctr
        self.utente_corrente = utente_corrente
        self.on_logout = on_logout

        self.setWindowTitle(
            f"GestionaleVolley - Area Coach - {self.utente_corrente.get('nome', '')} {self.utente_corrente.get('cognome', '')}")
        self.resize(900, 600)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        self._setup_ui()
        self._refresh_eventi()

    def _setup_ui(self) -> None:
        """Costruisce l'interfaccia principale della dashboard."""

        # --- SETUP TOP BAR E LOGOUT ---
        top_bar = QHBoxLayout()
        header = QLabel("<h2>Calendario Eventi Sportivi e Allenamenti</h2>")
        btn_logout = QPushButton("Logout")
        btn_logout.setStyleSheet("background-color: #F44336; color: white; font-weight: bold; padding: 6px 15px;")
        btn_logout.clicked.connect(self._on_logout)

        top_bar.addWidget(header)
        top_bar.addStretch()
        top_bar.addWidget(btn_logout)
        self.main_layout.addLayout(top_bar)

        # Tabella eventi
        self.table_eventi = QTableWidget(0, 4)
        self.table_eventi.setHorizontalHeaderLabels(["ID Evento", "Tipo", "Data", "Luogo"])
        self.table_eventi.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_eventi.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.main_layout.addWidget(self.table_eventi)

        # Pannello Bottoni
        actions_layout = QHBoxLayout()

        btn_refresh = QPushButton("Aggiorna Calendario")
        btn_convocazioni = QPushButton("Gestisci Convocazioni")
        btn_presenze = QPushButton("Rileva Presenze")

        btn_refresh.clicked.connect(self._refresh_eventi)
        btn_convocazioni.clicked.connect(self._on_gestisci_convocazioni)
        btn_presenze.clicked.connect(self._on_rileva_presenze)

        actions_layout.addWidget(btn_refresh)
        actions_layout.addStretch()
        actions_layout.addWidget(btn_convocazioni)
        actions_layout.addWidget(btn_presenze)

        self.main_layout.addLayout(actions_layout)

    # ---------------------------------------------------------
    # GESTIONE LOGOUT (RF32)
    # ---------------------------------------------------------
    def _on_logout(self) -> None:
        """Richiede conferma e propaga l'evento di disconnessione."""
        reply = QMessageBox.question(
            self, "Conferma Disconnessione", "Vuoi davvero uscire dall'area allenatore?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.account_ctr.effettuaLogout()
            self.on_logout()

    # ---------------------------------------------------------
    # METODI HELPER PRIVATI ("BULLETPROOF")
    # ---------------------------------------------------------

    def _get_cell_text(self, row: int, col: int) -> str:
        """Estrae in sicurezza il testo da una cella della tabella eventi."""
        item = self.table_eventi.item(row, col)
        return item.text().strip() if item is not None else ""

    def _refresh_eventi(self) -> None:
        """Ricarica la lista degli eventi interrogando lo SportController."""
        self.table_eventi.setRowCount(0)
        try:
            eventi = self.sport_ctr.get_tutti_eventi()
            for r_idx, ev in enumerate(eventi):
                self.table_eventi.insertRow(r_idx)
                self.table_eventi.setItem(r_idx, 0, QTableWidgetItem(str(ev.get("id", ""))))
                self.table_eventi.setItem(r_idx, 1, QTableWidgetItem(str(ev.get("tipo", ""))))
                self.table_eventi.setItem(r_idx, 2, QTableWidgetItem(str(ev.get("data", ""))))
                self.table_eventi.setItem(r_idx, 3, QTableWidgetItem(str(ev.get("luogo", ""))))
        except Exception as e:
            QMessageBox.critical(self, "Errore Caricamento", f"Impossibile scaricare il calendario eventi:\n{str(e)}")

    def _on_gestisci_convocazioni(self) -> None:
        """Apre il dialog per stilare l'elenco convocati dell'evento selezionato."""
        try:
            row = self.table_eventi.currentRow()
            if row < 0:
                QMessageBox.warning(self, "Selezione Mancante", "Seleziona un evento dalla tabella prima di procedere.")
                return

            id_evento = self._get_cell_text(row, 0)

            # 1. Recupero la lista di tutti gli atleti registrati
            atleti_disponibili = self.account_ctr.get_atleti()
            if not atleti_disponibili:
                QMessageBox.information(self, "Info", "Non ci sono atleti registrati a sistema da poter convocare.")
                return

            # 2. Recupero chi è già stato convocato per pre-selezionarlo
            convocati_dettaglio = self.sport_ctr.get_atleti_convocati(id_evento)
            id_convocati_precedenti = [a.get("id") for a in convocati_dettaglio if a.get("id") is not None]

            # 3. Avvio il Dialog
            dialog = ConvocazioniCoachDialog(atleti_disponibili, id_convocati_precedenti, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                selezionati = dialog.get_selezionati()

                # 4. Delego al Controller il salvataggio
                self.sport_ctr.gestisciConvocazioniGara(id_evento, selezionati)
                QMessageBox.information(self, "Convocazioni Aggiornate",
                                        f"Lista convocazioni salvata con successo per l'evento {id_evento}.")

        except Exception as e:
            QMessageBox.critical(self, "Errore Operazione", f"Impossibile gestire le convocazioni:\n{str(e)}")

    def _on_rileva_presenze(self) -> None:
        """Apre il dialog per confermare o smentire la presenza degli atleti convocati."""
        try:
            row = self.table_eventi.currentRow()
            if row < 0:
                QMessageBox.warning(self, "Selezione Mancante",
                                    "Seleziona un evento dalla tabella per rilevare le presenze.")
                return

            id_evento = self._get_cell_text(row, 0)

            # 1. Recupero ESCLUSIVAMENTE gli atleti convocati a questo evento
            convocati = self.sport_ctr.get_atleti_convocati(id_evento)
            if not convocati:
                QMessageBox.warning(self, "Nessun Convocato",
                                    "Nessun atleta risulta attualmente convocato per questo evento.")
                return

            # 2. Avvio il Dialog
            dialog = PresenzeCoachDialog(convocati, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                presenze_rilevate = dialog.get_presenze()

                # 3. Delego al Controller l'aggiornamento, iterando i dati
                for id_atl_str, stato_presenza in presenze_rilevate.items():
                    self.sport_ctr.salvaPresenze(id_evento, id_atl_str, stato_presenza)

                QMessageBox.information(self, "Presenze Salvate",
                                        "Il foglio presenze è stato registrato correttamente.")

        except Exception as e:
            QMessageBox.critical(self, "Errore Operazione",
                                 f"Si è verificato un errore nel salvataggio presenze:\n{str(e)}")