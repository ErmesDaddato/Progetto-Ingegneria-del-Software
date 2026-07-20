# file: view/admin_dashboard.py
from typing import TYPE_CHECKING, Optional, Dict, Any, Callable
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QComboBox, QAbstractItemView, QDialog
)
from PyQt6.QtCore import Qt

# Importazione corretta dei Form Avanzati (Casi d'Uso)
from view.gestione_utenti_view import DialogAggiungiAtleta, DialogAggiungiAllenatore, DialogModificaUtente
from view.gestione_documenti_view import DialogApprovazioneCertificati
from view.gestione_pagamenti_view import TabelloneContabileDialog
from view.gestione_sportiva_view import DialogGestioneConvocazioni, DialogRilevazionePresenze

if TYPE_CHECKING:
    from controller.account_controller import AccountController
    from controller.document_controller import DocumentController
    from controller.payment_controller import PaymentController
    from controller.sport_controller import SportController


class AdminDashboard(QMainWindow):
    """
    View principale dell'Amministratore.
    Smista le azioni verso le finestre di dialogo specializzate, gestisce il logout
    e funge da pannello di monitoraggio globale (incluso il Centro Notifiche).
    """

    def __init__(
            self,
            account_ctr: 'AccountController',
            doc_ctr: 'DocumentController',
            pay_ctr: 'PaymentController',
            sport_ctr: 'SportController',
            on_logout: Callable[[], None],
            parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.account_ctr = account_ctr
        self.doc_ctr = doc_ctr
        self.pay_ctr = pay_ctr
        self.sport_ctr = sport_ctr
        self.on_logout = on_logout

        self.setWindowTitle("GestionaleVolley - Area Amministratore")
        self.resize(1100, 750)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # --- SETUP TOP BAR E LOGOUT ---
        top_bar = QHBoxLayout()
        lbl_title = QLabel("<h2>Pannello di Controllo Amministratore</h2>")
        btn_logout = QPushButton("Logout e Cambia Utente")
        btn_logout.setStyleSheet("background-color: #F44336; color: white; font-weight: bold; padding: 6px 15px;")
        btn_logout.clicked.connect(self._on_logout)

        top_bar.addWidget(lbl_title)
        top_bar.addStretch()
        top_bar.addWidget(btn_logout)
        self.main_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        self.main_layout.addWidget(self.tabs)

        # Setup dei Tab di Navigazione
        self._setup_tab_utenti()
        self._setup_tab_certificati()
        self._setup_tab_pagamenti()
        self._setup_tab_sport()
        self._setup_tab_notifiche()  # Tab per RF10, RF18, RF26, RF27

        # Caricamento dati iniziale
        self._refresh_utenti()
        self._refresh_eventi()
        self._refresh_notifiche()

    # ---------------------------------------------------------
    # GESTIONE LOGOUT (RF32)
    # ---------------------------------------------------------
    def _on_logout(self) -> None:
        reply = QMessageBox.question(
            self, "Conferma Disconnessione", "Vuoi davvero uscire dall'area amministratore?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.account_ctr.effettuaLogout()
            self.on_logout()

    # ---------------------------------------------------------
    # METODI HELPER
    # ---------------------------------------------------------
    def _get_cell_text(self, table: QTableWidget, row: int, col: int) -> str:
        item = table.item(row, col)
        return item.text().strip() if item is not None else ""

    def _parse_id_to_int(self, id_str: str, contesto: str = "ID") -> int:
        id_str_clean = id_str.strip()
        if not id_str_clean:
            raise ValueError(f"Il campo {contesto} è vuoto.")
        if not id_str_clean.isdigit():
            raise ValueError(f"Il valore estratto non è un {contesto} numerico valido.")
        return int(id_str_clean)

    # ---------------------------------------------------------
    # TAB 1: GESTIONE UTENTI (RF01, RF02, RF04, RF05)
    # ---------------------------------------------------------
    def _setup_tab_utenti(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.table_utenti = QTableWidget(0, 5)
        self.table_utenti.setHorizontalHeaderLabels(["ID", "Nome", "Cognome", "Ruolo", "Stato"])
        self.table_utenti.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_utenti.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_utenti.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table_utenti)

        actions_layout = QHBoxLayout()
        btn_add_atleta = QPushButton("Aggiungi Atleta")
        btn_add_allenatore = QPushButton("Aggiungi Allenatore")
        btn_modifica = QPushButton("Modifica Dati e Stato")
        btn_elimina = QPushButton("Elimina Utente")

        btn_add_atleta.clicked.connect(self._on_aggiungi_atleta)
        btn_add_allenatore.clicked.connect(self._on_aggiungi_allenatore)
        btn_modifica.clicked.connect(self._on_modifica_utente)
        btn_elimina.clicked.connect(self._on_elimina_utente)

        actions_layout.addWidget(btn_add_atleta)
        actions_layout.addWidget(btn_add_allenatore)
        actions_layout.addWidget(btn_modifica)
        actions_layout.addWidget(btn_elimina)
        layout.addLayout(actions_layout)
        self.tabs.addTab(tab, "Gestione Utenti")

    def _refresh_utenti(self) -> None:
        self.table_utenti.setRowCount(0)
        try:
            utenti = self.account_ctr.get_tutti_utenti()
            for r_idx, u in enumerate(utenti):
                self.table_utenti.insertRow(r_idx)
                self.table_utenti.setItem(r_idx, 0, QTableWidgetItem(str(u.get("id", ""))))
                self.table_utenti.setItem(r_idx, 1, QTableWidgetItem(str(u.get("nome", ""))))
                self.table_utenti.setItem(r_idx, 2, QTableWidgetItem(str(u.get("cognome", ""))))
                self.table_utenti.setItem(r_idx, 3, QTableWidgetItem(str(u.get("ruolo", ""))))

                # Colorazione Stato
                item_stato = QTableWidgetItem(str(u.get("statoAccount", "")))
                if item_stato.text() == "ATTIVO":
                    item_stato.setForeground(Qt.GlobalColor.darkGreen)
                else:
                    item_stato.setForeground(Qt.GlobalColor.red)
                self.table_utenti.setItem(r_idx, 4, item_stato)
        except Exception as e:
            QMessageBox.critical(self, "Errore Caricamento", str(e))

    def _on_aggiungi_atleta(self) -> None:
        dialog = DialogAggiungiAtleta(self.account_ctr, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh_utenti()

    def _on_aggiungi_allenatore(self) -> None:
        dialog = DialogAggiungiAllenatore(self.account_ctr, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh_utenti()

    def _on_modifica_utente(self) -> None:
        row = self.table_utenti.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Attenzione", "Seleziona un utente dalla tabella.")
            return
        try:
            id_utente = self._parse_id_to_int(self._get_cell_text(self.table_utenti, row, 0))
            utenti = self.account_ctr.get_tutti_utenti()
            utente_completo = next((u for u in utenti if u.get("id") == id_utente), None)

            if utente_completo:
                dialog = DialogModificaUtente(self.account_ctr, utente_completo, self)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    self._refresh_utenti()
        except Exception as e:
            QMessageBox.critical(self, "Errore Modifica", str(e))

    def _on_elimina_utente(self) -> None:
        row = self.table_utenti.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Attenzione", "Seleziona un utente dalla tabella.")
            return
        try:
            id_utente = self._parse_id_to_int(self._get_cell_text(self.table_utenti, row, 0))
            reply = QMessageBox.question(self, "Conferma Eliminazione", f"Vuoi eliminare l'utente ID {id_utente}?")
            if reply == QMessageBox.StandardButton.Yes:
                self.account_ctr.eliminaAccount(id_utente)
                QMessageBox.information(self, "Eliminato", "Utente rimosso con successo.")
                self._refresh_utenti()
        except Exception as e:
            QMessageBox.critical(self, "Errore Eliminazione", str(e))

    # ---------------------------------------------------------
    # TAB 2: CERTIFICATI E DOCUMENTI (RF08)
    # ---------------------------------------------------------
    def _setup_tab_certificati(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        lbl = QLabel(
            "<h3>Modulo Gestione Documentale</h3>\nGestisci qui l'approvazione dei Certificati Medici degli Atleti in stato di ATTESA.")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)

        btn_apri = QPushButton("Apri Pannello di Approvazione Certificati")
        btn_apri.setStyleSheet(
            "padding: 15px; font-size: 14px; font-weight: bold; background-color: #2196F3; color: white;")
        btn_apri.clicked.connect(self._apri_pannello_certificati)
        layout.addWidget(btn_apri, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.tabs.addTab(tab, "Certificati Medici")

    def _apri_pannello_certificati(self) -> None:
        dialog = DialogApprovazioneCertificati(self.doc_ctr, self.account_ctr, self)
        dialog.exec()
        self._refresh_utenti()
        self._refresh_notifiche()

    # ---------------------------------------------------------
    # TAB 3: PAGAMENTI E RATE (RF15 - RF21)
    # ---------------------------------------------------------
    def _setup_tab_pagamenti(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        lbl = QLabel(
            "<h3>Modulo Gestione Contabile</h3>\nGenera Piani Stagionali per gli Atleti e Registra l'incasso delle Rate emesse.")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)

        btn_apri = QPushButton("Apri Tabellone Contabile Rate")
        btn_apri.setStyleSheet(
            "padding: 15px; font-size: 14px; font-weight: bold; background-color: #FF9800; color: white;")
        btn_apri.clicked.connect(self._apri_tabellone_contabile)
        layout.addWidget(btn_apri, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.tabs.addTab(tab, "Gestione Pagamenti")

    def _apri_tabellone_contabile(self) -> None:
        dialog = TabelloneContabileDialog(self.pay_ctr, self.account_ctr, self)
        dialog.exec()
        self._refresh_utenti()
        self._refresh_notifiche()

    # ---------------------------------------------------------
    # TAB 4: EVENTI E CONVOCAZIONI
    # ---------------------------------------------------------
    def _setup_tab_sport(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form_layout = QHBoxLayout()
        self.in_data_evento = QLineEdit()
        self.in_data_evento.setPlaceholderText("Data (YYYY-MM-DD)")
        self.in_luogo = QLineEdit()
        self.in_luogo.setPlaceholderText("Luogo evento")
        self.cmb_tipo = QComboBox()
        self.cmb_tipo.addItems(["Allenamento", "Partita"])
        btn_crea = QPushButton("Programma Evento")
        btn_crea.clicked.connect(self._on_crea_evento)

        form_layout.addWidget(self.in_data_evento)
        form_layout.addWidget(self.in_luogo)
        form_layout.addWidget(self.cmb_tipo)
        form_layout.addWidget(btn_crea)
        layout.addLayout(form_layout)

        self.table_eventi = QTableWidget(0, 4)
        self.table_eventi.setHorizontalHeaderLabels(["ID Evento", "Tipo", "Data", "Luogo"])
        self.table_eventi.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_eventi.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_eventi.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table_eventi)

        actions_layout = QHBoxLayout()
        btn_convocazioni = QPushButton("Gestisci Convocazioni Atleti")
        btn_presenze = QPushButton("Rileva Foglio Presenze")
        btn_annulla = QPushButton("Annulla Evento")

        btn_convocazioni.clicked.connect(self._on_gestisci_convocazioni)
        btn_presenze.clicked.connect(self._on_rileva_presenze)
        btn_annulla.clicked.connect(self._on_annulla_evento)

        actions_layout.addWidget(btn_convocazioni)
        actions_layout.addWidget(btn_presenze)
        actions_layout.addStretch()
        actions_layout.addWidget(btn_annulla)
        layout.addLayout(actions_layout)

        self.tabs.addTab(tab, "Calendario Eventi")

    def _refresh_eventi(self) -> None:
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
            QMessageBox.critical(self, "Errore Caricamento", str(e))

    def _on_crea_evento(self) -> None:
        try:
            dati = {
                "data": self.in_data_evento.text().strip(),
                "luogo": self.in_luogo.text().strip(),
                "tipo": self.cmb_tipo.currentText()
            }
            self.sport_ctr.creaCalendarioEventi(dati)
            self.in_data_evento.clear()
            self.in_luogo.clear()
            self._refresh_eventi()
            QMessageBox.information(self, "Successo", "Evento creato in calendario.")
        except Exception as e:
            QMessageBox.critical(self, "Errore Creazione", str(e))

    def _on_gestisci_convocazioni(self) -> None:
        row = self.table_eventi.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Attenzione", "Seleziona un evento dalla tabella.")
            return
        id_evento = self._get_cell_text(self.table_eventi, row, 0)
        dialog = DialogGestioneConvocazioni(self.sport_ctr, self.account_ctr, id_evento, self)
        dialog.exec()

    def _on_rileva_presenze(self) -> None:
        row = self.table_eventi.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Attenzione", "Seleziona un evento dalla tabella.")
            return
        id_evento = self._get_cell_text(self.table_eventi, row, 0)
        dialog = DialogRilevazionePresenze(self.sport_ctr, id_evento, self)
        dialog.exec()

    def _on_annulla_evento(self) -> None:
        row = self.table_eventi.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Attenzione", "Seleziona un evento dalla tabella.")
            return
        id_evento = self._get_cell_text(self.table_eventi, row, 0)
        reply = QMessageBox.question(self, "Conferma", f"Annullare l'evento {id_evento}?")
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.sport_ctr.annullaSessioneSportiva(id_evento)
                self._refresh_eventi()
                self._refresh_notifiche()  # Ricarica per mostrare l'avviso generato
            except Exception as e:
                QMessageBox.critical(self, "Errore Sistema", str(e))

    # ---------------------------------------------------------
    # TAB 5: CENTRO NOTIFICHE (RF09, RF10, RF16, RF18, RF26, RF27)
    # ---------------------------------------------------------
    def _setup_tab_notifiche(self) -> None:
        """Costruisce il tab per la visualizzazione delle notifiche di sistema salvate nei JSON."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        lbl = QLabel(
            "<h3>Centro Notifiche di Sistema</h3>\nVisualizza gli avvisi generati automaticamente dal sistema (Scadenze, Sospensioni, Morosità, Variazioni Calendario).")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)

        self.table_notifiche = QTableWidget(0, 4)
        self.table_notifiche.setHorizontalHeaderLabels(["ID Notifica", "Categoria", "Data Invio", "Messaggio"])
        self.table_notifiche.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_notifiche.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_notifiche.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table_notifiche)

        btn_refresh = QPushButton("Aggiorna Registro Notifiche")
        btn_refresh.clicked.connect(self._refresh_notifiche)
        layout.addWidget(btn_refresh, alignment=Qt.AlignmentFlag.AlignRight)

        self.tabs.addTab(tab, "Notifiche Sistema")

    def _refresh_notifiche(self) -> None:
        """Carica le notifiche estraendole in sola lettura dallo StorageManager condiviso."""
        self.table_notifiche.setRowCount(0)
        try:
            # Sfruttiamo lo storage condiviso iniettato nei controller per accedere ai log
            storage = self.account_ctr._storage
            notif_doc = storage.leggi_collezione("notifiche_documenti") or {}
            notif_pag = storage.leggi_collezione("notifiche_pagamenti") or {}
            notif_sport = storage.leggi_collezione("notifiche_sportive") or {}  # Inclusione Notifiche Sportive

            tutte_le_notifiche = []

            # Normalizzazione dati per la tabella
            for nid, dati in notif_doc.items():
                dati_sicuri = dati.copy()
                dati_sicuri["id"] = str(nid)
                dati_sicuri["categoria"] = "DOCUMENTI"
                tutte_le_notifiche.append(dati_sicuri)

            for nid, dati in notif_pag.items():
                dati_sicuri = dati.copy()
                dati_sicuri["id"] = str(nid)
                dati_sicuri["categoria"] = "PAGAMENTI"
                tutte_le_notifiche.append(dati_sicuri)

            for nid, dati in notif_sport.items():
                dati_sicuri = dati.copy()
                dati_sicuri["id"] = str(nid)
                dati_sicuri["categoria"] = "SPORTIVE"
                tutte_le_notifiche.append(dati_sicuri)

            # Ordinamento decrescente (le più recenti in alto) in base alla stringa ID
            tutte_le_notifiche.sort(key=lambda x: str(x.get("id", "")), reverse=True)

            for r_idx, notifica in enumerate(tutte_le_notifiche):
                self.table_notifiche.insertRow(r_idx)
                self.table_notifiche.setItem(r_idx, 0, QTableWidgetItem(str(notifica.get("id", ""))))

                # Applico colori visivi in base alla tipologia di notifica
                cat_item = QTableWidgetItem(str(notifica.get("categoria", "")))
                if notifica.get("categoria") == "DOCUMENTI":
                    cat_item.setForeground(Qt.GlobalColor.darkBlue)
                elif notifica.get("categoria") == "PAGAMENTI":
                    cat_item.setForeground(Qt.GlobalColor.darkMagenta)
                else:  # SPORTIVE
                    cat_item.setForeground(Qt.GlobalColor.darkCyan)
                self.table_notifiche.setItem(r_idx, 1, cat_item)

                self.table_notifiche.setItem(r_idx, 2, QTableWidgetItem(str(notifica.get("ultimoInvio", "N/D"))))

                # Permettiamo messaggi lunghi grazie al resize 'Stretch' dell'header
                msg_item = QTableWidgetItem(str(notifica.get("tipoMessaggio", "Nessun messaggio.")))
                msg_item.setToolTip(str(notifica.get("tipoMessaggio", "")))  # Mostra tutto all'hover
                self.table_notifiche.setItem(r_idx, 3, msg_item)

        except Exception as e:
            QMessageBox.critical(self, "Errore Caricamento Notifiche",
                                 f"Impossibile leggere il registro avvisi:\n{str(e)}")