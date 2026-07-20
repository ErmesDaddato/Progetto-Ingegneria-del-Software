# file: view/gestione_sportiva_view.py

from typing import TYPE_CHECKING, Optional, List, Dict, Any
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QWidget, QLabel, QComboBox
)
from PyQt6.QtCore import Qt

# Import tipizzati per Dependency Injection pura (evita import circolari a runtime)
if TYPE_CHECKING:
    from controller.sport_controller import SportController
    from controller.account_controller import AccountController


class DialogGestioneConvocazioni(QDialog):
    """
    Finestra di dialogo avanzata per gestire le convocazioni a un evento.
    Permette di selezionare gli atleti disponibili tramite checkbox integrate in una tabella.
    """

    def __init__(self, sport_ctr: 'SportController', account_ctr: 'AccountController',
                 id_evento: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.sport_ctr = sport_ctr
        self.account_ctr = account_ctr
        self.id_evento = id_evento

        self.setWindowTitle(f"Gestione Convocazioni - Evento: {self.id_evento}")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)

        self._setup_ui()
        self._carica_dati()

    def _setup_ui(self) -> None:
        """Costruisce l'interfaccia della finestra di dialogo."""
        layout = QVBoxLayout(self)

        info_label = QLabel(f"Seleziona gli atleti da convocare per l'evento <b>{self.id_evento}</b>:")
        layout.addWidget(info_label)

        # Setup Tabella
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Convocato", "ID Atleta", "Nominativo Completo"])

        # Configurazione visiva tabella
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        # Permette l'edit solo per la colonna delle checkbox, bloccando le altre
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        layout.addWidget(self.table)

        # Setup Bottoni
        btn_layout = QHBoxLayout()
        self.btn_salva = QPushButton("Salva Convocazioni")
        self.btn_salva.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 6px;")
        self.btn_annulla = QPushButton("Annulla")

        self.btn_salva.clicked.connect(self._on_salva)
        self.btn_annulla.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_salva)
        btn_layout.addWidget(self.btn_annulla)

        layout.addLayout(btn_layout)

    def _carica_dati(self) -> None:
        """Carica gli atleti dal DB e pre-seleziona quelli già convocati."""
        self.table.setRowCount(0)
        try:
            # Recupero tutti gli atleti
            atleti_disponibili = self.account_ctr.get_atleti()

            # Recupero i convocati attuali per pre-compilare le checkbox
            convocati_dettaglio = self.sport_ctr.get_atleti_convocati(self.id_evento)
            id_convocati_attuali = [str(a.get("id")) for a in convocati_dettaglio]

            for r_idx, atleta in enumerate(atleti_disponibili):
                self.table.insertRow(r_idx)

                id_atleta_str = str(atleta.get("id", ""))
                nome_completo = f"{atleta.get('nome', '')} {atleta.get('cognome', '')}"

                # Checkbox item
                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                # Imposta lo stato della checkbox
                if id_atleta_str in id_convocati_attuali:
                    chk_item.setCheckState(Qt.CheckState.Checked)
                else:
                    chk_item.setCheckState(Qt.CheckState.Unchecked)

                self.table.setItem(r_idx, 0, chk_item)

                # Dati riga (Sola lettura)
                item_id = QTableWidgetItem(id_atleta_str)
                item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r_idx, 1, item_id)

                self.table.setItem(r_idx, 2, QTableWidgetItem(nome_completo))

        except Exception as e:
            QMessageBox.critical(self, "Errore Dati", f"Impossibile caricare gli atleti:\n{str(e)}")

    def _on_salva(self) -> None:
        """Itera sulla tabella, estrae i selezionati e invia al controller."""
        atleti_selezionati: List[str] = []

        for row in range(self.table.rowCount()):
            chk_item = self.table.item(row, 0)
            id_item = self.table.item(row, 1)

            if chk_item and id_item and chk_item.checkState() == Qt.CheckState.Checked:
                atleti_selezionati.append(id_item.text().strip())

        try:
            # Import a runtime per catturare le eccezioni custom definite nel controller
            from controller.sport_controller import ValidazioneEventoFallitaError, EventoNonTrovatoError, \
                StorageIOPermissionError

            self.sport_ctr.gestisciConvocazioniGara(self.id_evento, atleti_selezionati)
            QMessageBox.information(self, "Successo",
                                    f"Lista convocati aggiornata con successo ({len(atleti_selezionati)} atleti).")
            self.accept()

        except ValidazioneEventoFallitaError as e:
            QMessageBox.warning(self, "Validazione Fallita", str(e))
        except EventoNonTrovatoError as e:
            QMessageBox.warning(self, "Dati Incoerenti", str(e))
        except StorageIOPermissionError as e:
            QMessageBox.critical(self, "Errore Storage", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore di Sistema", f"Impossibile salvare le convocazioni:\n{str(e)}")


class DialogRilevazionePresenze(QDialog):
    """
    Finestra di dialogo interattiva per la gestione delle presenze.
    Utilizza un QComboBox integrato in ogni riga della tabella per modifiche rapide e sicure.
    """

    def __init__(self, sport_ctr: 'SportController', id_evento: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.sport_ctr = sport_ctr
        self.id_evento = id_evento

        self.setWindowTitle(f"Rilevazione Presenze - Evento: {self.id_evento}")
        self.setMinimumWidth(550)
        self.setMinimumHeight(400)

        self._comboboxes: Dict[int, QComboBox] = {}  # Mappa riga -> ComboBox per estrazione dati

        self._setup_ui()
        self._carica_dati()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        info_label = QLabel(f"Aggiorna le presenze per gli atleti convocati all'evento <b>{self.id_evento}</b>:")
        layout.addWidget(info_label)

        # Setup Tabella
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ID Atleta", "Nominativo Completo", "Stato Presenza"])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        layout.addWidget(self.table)

        # Setup Bottoni
        btn_layout = QHBoxLayout()
        self.btn_salva = QPushButton("Registra Presenze")
        self.btn_salva.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold; padding: 6px;")
        self.btn_annulla = QPushButton("Annulla")

        self.btn_salva.clicked.connect(self._on_salva)
        self.btn_annulla.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_salva)
        btn_layout.addWidget(self.btn_annulla)

        layout.addLayout(btn_layout)

    def _carica_dati(self) -> None:
        """Scarica i convocati e inserisce dinamicamente i QComboBox nella tabella."""
        self.table.setRowCount(0)
        self._comboboxes.clear()

        try:
            convocati = self.sport_ctr.get_atleti_convocati(self.id_evento)
            if not convocati:
                QMessageBox.information(self, "Nessun Convocato", "Non ci sono atleti convocati per questo evento.")
                self.btn_salva.setEnabled(False)
                return

            for r_idx, atleta in enumerate(convocati):
                self.table.insertRow(r_idx)

                id_atleta_str = str(atleta.get("id", ""))
                nome_completo = f"{atleta.get('nome', '')} {atleta.get('cognome', '')}"

                # ID e Nome
                item_id = QTableWidgetItem(id_atleta_str)
                item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_id.setFlags(Qt.ItemFlag.ItemIsEnabled)  # Sola lettura
                self.table.setItem(r_idx, 0, item_id)

                item_nome = QTableWidgetItem(nome_completo)
                item_nome.setFlags(Qt.ItemFlag.ItemIsEnabled)  # Sola lettura
                self.table.setItem(r_idx, 1, item_nome)

                # ComboBox Interattivo per le Presenze
                cmb_stato = QComboBox()
                # Valori allineati rigidamente a quanto previsto in sport_controller.py
                cmb_stato.addItems(["Presente", "Assente"])

                # Stile per renderlo più visibile nella cella
                cmb_stato.setStyleSheet("padding: 2px; margin: 2px;")

                self.table.setCellWidget(r_idx, 2, cmb_stato)
                self._comboboxes[r_idx] = cmb_stato

        except Exception as e:
            QMessageBox.critical(self, "Errore Caricamento", f"Impossibile caricare il foglio presenze:\n{str(e)}")

    def _on_salva(self) -> None:
        """Estrae i valori dai QComboBox e li salva iterativamente tramite il Controller."""
        try:
            from controller.sport_controller import ValidazioneEventoFallitaError, EventoNonTrovatoError, \
                StorageIOPermissionError

            errori = 0
            # Itera su tutte le righe estraendo ID e valore dal widget associato
            for row in range(self.table.rowCount()):
                item_id = self.table.item(row, 0)
                if not item_id:
                    continue

                id_atleta = item_id.text().strip()
                cmb_widget = self._comboboxes.get(row)

                if cmb_widget:
                    stato_selezionato = cmb_widget.currentText()
                    try:
                        self.sport_ctr.salvaPresenze(self.id_evento, id_atleta, stato_selezionato)
                    except Exception as e:
                        print(f"Errore salvataggio presenza per {id_atleta}: {str(e)}")
                        errori += 1

            if errori > 0:
                QMessageBox.warning(self, "Attenzione", f"Salvataggio completato con {errori} errori parziali.")
            else:
                QMessageBox.information(self, "Presenze Registrate",
                                        "Tutte le presenze sono state aggiornate con successo nel database.")

            self.accept()

        except ValidazioneEventoFallitaError as e:
            QMessageBox.warning(self, "Validazione Fallita", str(e))
        except EventoNonTrovatoError as e:
            QMessageBox.warning(self, "Errore Evento", str(e))
        except StorageIOPermissionError as e:
            QMessageBox.critical(self, "Errore Storage", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore di Sistema", f"Impossibile completare l'operazione:\n{str(e)}")