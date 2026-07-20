# file: view/atleta_dashboard.py
from typing import TYPE_CHECKING, Optional, Dict, Any, Callable
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QFormLayout,
    QGroupBox, QLineEdit, QFileDialog, QDateEdit
)
from PyQt6.QtCore import Qt, QDate

# Import tipizzati per Dependency Injection pura
if TYPE_CHECKING:
    from controller.account_controller import AccountController
    from controller.document_controller import DocumentController
    from controller.payment_controller import PaymentController
    from controller.sport_controller import SportController


class AtletaDashboard(QMainWindow):
    """
    View principale riservata all'Atleta.
    Gestisce Profilo, Certificati Medici (RF08, RF11), Documenti Generici (RF12, RF13),
    Pagamenti Rateali (RF15) e Calendario Convocazioni.
    """

    def __init__(
            self,
            account_ctr: 'AccountController',
            doc_ctr: 'DocumentController',
            pay_ctr: 'PaymentController',
            sport_ctr: 'SportController',  # <- Aggiunto per il calendario
            utente_corrente: Dict[str, Any],
            on_logout: Callable[[], None],
            parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)

        self.account_ctr = account_ctr
        self.doc_ctr = doc_ctr
        self.pay_ctr = pay_ctr
        self.sport_ctr = sport_ctr
        self.utente_corrente = utente_corrente
        self.on_logout = on_logout

        self.setWindowTitle(
            f"GestionaleVolley - Area Atleta - "
            f"{self.utente_corrente.get('nome', '')} {self.utente_corrente.get('cognome', '')}"
        )
        self.resize(900, 650)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # --- SETUP TOP BAR E LOGOUT ---
        top_bar = QHBoxLayout()
        lbl_title = QLabel("<h2>Pannello di Controllo Atleta</h2>")
        btn_logout = QPushButton("Logout")
        btn_logout.setStyleSheet("background-color: #F44336; color: white; font-weight: bold; padding: 6px 15px;")
        btn_logout.clicked.connect(self._on_logout)

        top_bar.addWidget(lbl_title)
        top_bar.addStretch()
        top_bar.addWidget(btn_logout)
        self.main_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        self.main_layout.addWidget(self.tabs)

        # Inizializzazione Tab MVC
        self._setup_tab_profilo()
        self._setup_tab_certificato()
        self._setup_tab_documenti_generici()  # RF12, RF13
        self._setup_tab_pagamenti()
        self._setup_tab_calendario()

        self._refresh_tutti_i_dati()

    def _on_logout(self) -> None:
        reply = QMessageBox.question(
            self, "Conferma Disconnessione", "Vuoi davvero uscire dall'area atleta?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.account_ctr.effettuaLogout()
            self.on_logout()

    # ---------------------------------------------------------
    # COSTRUZIONE UI (TABS)
    # ---------------------------------------------------------
    def _setup_tab_profilo(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group_box = QGroupBox("Informazioni Anagrafiche e Stato")
        form_layout = QFormLayout()

        self.lbl_nome = QLabel(f"{self.utente_corrente.get('nome', '')} {self.utente_corrente.get('cognome', '')}")
        self.lbl_cf = QLabel(str(self.utente_corrente.get('cf', 'N/D')))
        self.lbl_stato = QLabel(str(self.utente_corrente.get('statoAccount', 'SCONOSCIUTO')))

        font_stato = self.lbl_stato.font()
        font_stato.setBold(True)
        self.lbl_stato.setFont(font_stato)

        form_layout.addRow("Atleta:", self.lbl_nome)
        form_layout.addRow("Codice Fiscale:", self.lbl_cf)
        form_layout.addRow("Stato Account:", self.lbl_stato)

        group_box.setLayout(form_layout)
        layout.addWidget(group_box)
        layout.addStretch()
        self.tabs.addTab(tab, "Profilo")

    def _setup_tab_certificato(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.group_stato_cert = QGroupBox("Stato Certificato Medico Attuale")
        form_stato = QFormLayout()
        self.lbl_stato_cert = QLabel("N/D")
        self.lbl_scadenza_cert = QLabel("N/D")
        form_stato.addRow("Stato Approvazione:", self.lbl_stato_cert)
        form_stato.addRow("Data di Scadenza:", self.lbl_scadenza_cert)
        self.group_stato_cert.setLayout(form_stato)
        layout.addWidget(self.group_stato_cert)

        group_upload = QGroupBox("Carica Nuovo Certificato Medico")
        form_upload = QFormLayout()

        file_layout = QHBoxLayout()
        self.in_file_path_cert = QLineEdit()
        self.in_file_path_cert.setReadOnly(True)
        btn_sfoglia_cert = QPushButton("Sfoglia...")
        btn_sfoglia_cert.clicked.connect(lambda: self._on_seleziona_file(self.in_file_path_cert))
        file_layout.addWidget(self.in_file_path_cert)
        file_layout.addWidget(btn_sfoglia_cert)

        self.date_emissione = QDateEdit()
        self.date_emissione.setCalendarPopup(True)
        self.date_emissione.setDate(QDate.currentDate())

        self.date_scadenza = QDateEdit()
        self.date_scadenza.setCalendarPopup(True)
        self.date_scadenza.setDate(QDate.currentDate().addYears(1))

        form_upload.addRow("File Certificato (PDF/IMG):", file_layout)
        form_upload.addRow("Data di Emissione:", self.date_emissione)
        form_upload.addRow("Data di Scadenza:", self.date_scadenza)

        btn_carica_cert = QPushButton("Invia per Approvazione")
        btn_carica_cert.clicked.connect(self._on_carica_certificato)
        form_upload.addRow("", btn_carica_cert)

        group_upload.setLayout(form_upload)
        layout.addWidget(group_upload)
        layout.addStretch()
        self.tabs.addTab(tab, "Certificato Medico")

    def _setup_tab_documenti_generici(self) -> None:
        """RF12, RF13: Caricamento Liberatoria Privacy e Doc. Identità."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Box Liberatoria Privacy
        grp_privacy = QGroupBox("Liberatoria Privacy")
        form_privacy = QFormLayout()
        self.lbl_stato_privacy = QLabel("Stato: N/D")

        layout_file_priv = QHBoxLayout()
        self.in_file_privacy = QLineEdit()
        self.in_file_privacy.setReadOnly(True)
        btn_sfoglia_priv = QPushButton("Sfoglia...")
        btn_sfoglia_priv.clicked.connect(lambda: self._on_seleziona_file(self.in_file_privacy))
        layout_file_priv.addWidget(self.in_file_privacy)
        layout_file_priv.addWidget(btn_sfoglia_priv)

        btn_carica_priv = QPushButton("Carica Liberatoria")
        btn_carica_priv.clicked.connect(self._on_carica_liberatoria)

        form_privacy.addRow(self.lbl_stato_privacy)
        form_privacy.addRow("Seleziona File:", layout_file_priv)
        form_privacy.addRow("", btn_carica_priv)
        grp_privacy.setLayout(form_privacy)
        layout.addWidget(grp_privacy)

        # Box Documento Identità
        grp_id = QGroupBox("Documento d'Identità")
        form_id = QFormLayout()
        self.lbl_stato_id = QLabel("Stato: N/D")

        layout_file_id = QHBoxLayout()
        self.in_file_id = QLineEdit()
        self.in_file_id.setReadOnly(True)
        btn_sfoglia_id = QPushButton("Sfoglia...")
        btn_sfoglia_id.clicked.connect(lambda: self._on_seleziona_file(self.in_file_id))
        layout_file_id.addWidget(self.in_file_id)
        layout_file_id.addWidget(btn_sfoglia_id)

        btn_carica_id = QPushButton("Carica Documento")
        btn_carica_id.clicked.connect(self._on_carica_doc_identita)

        form_id.addRow(self.lbl_stato_id)
        form_id.addRow("Seleziona File:", layout_file_id)
        form_id.addRow("", btn_carica_id)
        grp_id.setLayout(form_id)
        layout.addWidget(grp_id)

        layout.addStretch()
        self.tabs.addTab(tab, "Documenti Amministrativi")

    def _setup_tab_pagamenti(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Elenco delle rate stagionali emesse:"))

        self.table_pagamenti = QTableWidget(0, 4)
        self.table_pagamenti.setHorizontalHeaderLabels(["ID Rata", "Scadenza", "Importo (€)", "Stato"])
        self.table_pagamenti.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_pagamenti.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_pagamenti.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table_pagamenti)

        btn_refresh = QPushButton("Aggiorna Pagamenti")
        btn_refresh.clicked.connect(self._refresh_pagamenti)
        layout.addWidget(btn_refresh, alignment=Qt.AlignmentFlag.AlignRight)
        self.tabs.addTab(tab, "Gestione Pagamenti")

    def _setup_tab_calendario(self) -> None:
        """Visualizza gli eventi a cui l'atleta è convocato."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Il tuo Calendario Convocazioni:"))

        self.table_eventi = QTableWidget(0, 4)
        self.table_eventi.setHorizontalHeaderLabels(["ID Evento", "Tipo", "Data", "Luogo"])
        self.table_eventi.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_eventi.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_eventi.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table_eventi)

        btn_refresh = QPushButton("Aggiorna Calendario")
        btn_refresh.clicked.connect(self._refresh_calendario)
        layout.addWidget(btn_refresh, alignment=Qt.AlignmentFlag.AlignRight)
        self.tabs.addTab(tab, "Calendario")

    # ---------------------------------------------------------
    # METODI DI AGGIORNAMENTO DATI
    # ---------------------------------------------------------
    def _refresh_tutti_i_dati(self) -> None:
        self._refresh_utente_corrente()
        self._refresh_certificato()
        self._refresh_documenti_generici()
        self._refresh_pagamenti()
        self._refresh_calendario()

    def _refresh_utente_corrente(self) -> None:
        try:
            id_utente = self.utente_corrente.get("id")
            if not id_utente: return
            utenti = self.account_ctr.get_tutti_utenti()
            utente_aggiornato = next((u for u in utenti if u.get("id") == id_utente), None)
            if utente_aggiornato:
                self.utente_corrente = utente_aggiornato
                stato = str(self.utente_corrente.get("statoAccount", "SCONOSCIUTO"))
                self.lbl_stato.setText(stato)
                self.lbl_stato.setStyleSheet("color: green;" if stato == "ATTIVO" else "color: red;")
        except Exception as e:
            QMessageBox.warning(self, "Attenzione", f"Impossibile aggiornare i dati profilo:\n{str(e)}")

    def _refresh_certificato(self) -> None:
        cert_dati = self.utente_corrente.get("certificatoMedico")
        if cert_dati and isinstance(cert_dati, dict):
            stato = cert_dati.get("statoCertificato", "ATTESA")
            self.lbl_stato_cert.setText(stato)
            self.lbl_scadenza_cert.setText(cert_dati.get("dataScadenza", "N/D"))
            if stato == "VALIDATO":
                self.lbl_stato_cert.setStyleSheet("color: green; font-weight: bold;")
            elif stato == "RIFIUTATO":
                self.lbl_stato_cert.setStyleSheet("color: red; font-weight: bold;")
            else:
                self.lbl_stato_cert.setStyleSheet("color: orange; font-weight: bold;")
        else:
            self.lbl_stato_cert.setText("NON CARICATO")
            self.lbl_stato_cert.setStyleSheet("color: red; font-weight: bold;")

    def _refresh_documenti_generici(self) -> None:
        doc_id = self.utente_corrente.get("documentoIdentita")
        if isinstance(doc_id, dict) and doc_id.get("file_path"):
            self.lbl_stato_id.setText("Stato: CARICATO")
            self.lbl_stato_id.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.lbl_stato_id.setText("Stato: MANCANTE")
            self.lbl_stato_id.setStyleSheet("color: red; font-weight: bold;")

        doc_priv = self.utente_corrente.get("liberatoriaPrivacy")
        if isinstance(doc_priv, dict) and doc_priv.get("file_path"):
            self.lbl_stato_privacy.setText("Stato: CARICATO")
            self.lbl_stato_privacy.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.lbl_stato_privacy.setText("Stato: MANCANTE")
            self.lbl_stato_privacy.setStyleSheet("color: red; font-weight: bold;")

    def _refresh_pagamenti(self) -> None:
        self.table_pagamenti.setRowCount(0)
        try:
            self.pay_ctr.avviaVerificaScadenzePagamenti()
            id_atleta_str = str(self.utente_corrente.get("id", ""))
            rate_atleta = [p for p in self.pay_ctr.get_tutti_pagamenti() if
                           str(p.get("id_atleta", "")) == id_atleta_str]

            for r_idx, rata in enumerate(rate_atleta):
                self.table_pagamenti.insertRow(r_idx)
                self.table_pagamenti.setItem(r_idx, 0, QTableWidgetItem(str(rata.get("id_rata", ""))))
                self.table_pagamenti.setItem(r_idx, 1, QTableWidgetItem(str(rata.get("data_scadenza", ""))))
                importo_str = f"{float(rata.get('importo', 0.0)):.2f}"
                self.table_pagamenti.setItem(r_idx, 2, QTableWidgetItem(importo_str))

                stato = str(rata.get("stato", ""))
                item_stato = QTableWidgetItem(stato)
                item_stato.setForeground(
                    Qt.GlobalColor.green if stato == "PAGATA" else Qt.GlobalColor.red if stato == "SCADUTA" else Qt.GlobalColor.black)
                self.table_pagamenti.setItem(r_idx, 3, item_stato)
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile scaricare le rate:\n{str(e)}")

    def _refresh_calendario(self) -> None:
        self.table_eventi.setRowCount(0)
        try:
            id_atleta_str = str(self.utente_corrente.get("id", ""))
            tutti_eventi = self.sport_ctr.get_tutti_eventi()

            # Filtro eventi dove l'atleta è tra i convocati
            eventi_atleta = [ev for ev in tutti_eventi if id_atleta_str in ev.get("convocati", [])]

            for r_idx, ev in enumerate(eventi_atleta):
                self.table_eventi.insertRow(r_idx)
                self.table_eventi.setItem(r_idx, 0, QTableWidgetItem(str(ev.get("id", ""))))
                self.table_eventi.setItem(r_idx, 1, QTableWidgetItem(str(ev.get("tipo", ""))))
                self.table_eventi.setItem(r_idx, 2, QTableWidgetItem(str(ev.get("data", ""))))
                self.table_eventi.setItem(r_idx, 3, QTableWidgetItem(str(ev.get("luogo", ""))))
        except Exception as e:
            QMessageBox.critical(self, "Errore Calendario", f"Impossibile recuperare gli eventi:\n{str(e)}")

    # ---------------------------------------------------------
    # HANDLERS (LOGICA EVENTI)
    # ---------------------------------------------------------
    def _on_seleziona_file(self, target_line_edit: QLineEdit) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Seleziona File", "", "Documenti PDF (*.pdf);;Immagini (*.png *.jpg *.jpeg);;Tutti i file (*.*)"
        )
        if file_path:
            target_line_edit.setText(file_path)

    def _on_carica_certificato(self) -> None:
        file_path = self.in_file_path_cert.text().strip()
        if not file_path:
            QMessageBox.warning(self, "Attenzione", "Seleziona un file prima di procedere.")
            return

        data_em = self.date_emissione.date().toString("yyyy-MM-dd")
        data_sc = self.date_scadenza.date().toString("yyyy-MM-dd")
        id_atleta = self.utente_corrente.get("id")

        try:
            self.doc_ctr.caricaCertificato(id_atleta, file_path, data_em, data_sc)
            QMessageBox.information(self, "Successo", "Certificato caricato in stato 'ATTESA'.")
            self.in_file_path_cert.clear()
            self._refresh_tutti_i_dati()
        except ValueError as ve:
            QMessageBox.warning(self, "Dati Non Validi", str(ve))
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile caricare il certificato:\n{str(e)}")

    def _on_carica_liberatoria(self) -> None:
        file_path = self.in_file_privacy.text().strip()
        if not file_path: return
        try:
            self.doc_ctr.caricaDocumento(self.utente_corrente.get("id"), "liberatoriaPrivacy", file_path)
            QMessageBox.information(self, "Successo", "Liberatoria Privacy salvata correttamente.")
            self.in_file_privacy.clear()
            self._refresh_tutti_i_dati()
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile caricare il documento:\n{str(e)}")

    def _on_carica_doc_identita(self) -> None:
        file_path = self.in_file_id.text().strip()
        if not file_path: return
        try:
            self.doc_ctr.caricaDocumento(self.utente_corrente.get("id"), "documentoIdentita", file_path)
            QMessageBox.information(self, "Successo", "Documento d'Identità salvato correttamente.")
            self.in_file_id.clear()
            self._refresh_tutti_i_dati()
        except Exception as e:
            QMessageBox.critical(self, "Errore", f"Impossibile caricare il documento:\n{str(e)}")