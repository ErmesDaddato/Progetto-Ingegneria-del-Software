# file: view/gestione_utenti_view.py

from datetime import date
from typing import TYPE_CHECKING, Dict, Any, Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QPushButton, QMessageBox, QGroupBox,
    QDateEdit, QComboBox, QWidget, QCheckBox
)
from PyQt6.QtCore import Qt, QDate, QRegularExpression
from PyQt6.QtGui import QRegularExpressionValidator

if TYPE_CHECKING:
    from controller.account_controller import AccountController
    from controller.account_controller import (
        UserAlreadyExistsError, DatiNonValidiError, StorageErroreRete
    )


class DialogAggiungiAtleta(QDialog):
    """
    Finestra di dialogo per la registrazione di un nuovo Atleta.
    Implementa controlli dinamici per i dati del tutore in caso di minorenni
    e validatori Regex per prevenire input errati (RF01).
    """

    def __init__(self, account_ctr: 'AccountController', parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.account_ctr = account_ctr
        self.setWindowTitle("Aggiungi Nuovo Atleta")
        self.setMinimumWidth(450)
        self._setup_ui()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)

        # Definizioni RegEx per Validazione UI
        regex_email = QRegularExpression(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
        regex_cf = QRegularExpression(r"^[A-Za-z]{6}[0-9]{2}[A-Za-z]{1}[0-9]{2}[A-Za-z]{1}[0-9]{3}[A-Za-z]{1}$")

        # --- Dati Anagrafici Atleta ---
        grp_atleta = QGroupBox("Dati Anagrafici Atleta")
        form_atleta = QFormLayout()

        self.in_nome = QLineEdit()
        self.in_cognome = QLineEdit()

        self.in_cf = QLineEdit()
        self.in_cf.setValidator(QRegularExpressionValidator(regex_cf, self.in_cf))
        self.in_cf.setPlaceholderText("Es. RSSMRA80A01H501Z")
        # Forza il testo in maiuscolo dinamicamente per il Codice Fiscale
        self.in_cf.textChanged.connect(lambda text: self.in_cf.setText(text.upper()) if text != text.upper() else None)

        self.in_email = QLineEdit()
        self.in_email.setValidator(QRegularExpressionValidator(regex_email, self.in_email))
        self.in_email.setPlaceholderText("email@esempio.it")

        self.in_password = QLineEdit()
        self.in_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.in_password.setPlaceholderText("Min. 6 caratteri")

        self.in_data_nascita = QDateEdit()
        self.in_data_nascita.setCalendarPopup(True)
        self.in_data_nascita.setDate(QDate.currentDate().addYears(-15))  # Default 15 anni fa

        self.cmb_campionato = QComboBox()
        self.cmb_campionato.addItems(["Under 14", "Under 16", "Under 18", "Serie C", "Serie B"])

        form_atleta.addRow("Nome*:", self.in_nome)
        form_atleta.addRow("Cognome*:", self.in_cognome)
        form_atleta.addRow("Codice Fiscale*:", self.in_cf)
        form_atleta.addRow("Data di Nascita*:", self.in_data_nascita)
        form_atleta.addRow("Campionato:", self.cmb_campionato)
        form_atleta.addRow("Email*:", self.in_email)
        form_atleta.addRow("Password*:", self.in_password)
        grp_atleta.setLayout(form_atleta)
        main_layout.addWidget(grp_atleta)

        # --- Dati Tutore Legale (Per Minorenni) ---
        self.grp_tutore = QGroupBox("Dati Tutore Legale (Obbligatori per < 18 anni)")
        self.grp_tutore.setCheckable(True)
        self.grp_tutore.setChecked(False)
        form_tutore = QFormLayout()

        self.in_nome_tutore = QLineEdit()
        self.in_cognome_tutore = QLineEdit()

        self.in_cf_tutore = QLineEdit()
        self.in_cf_tutore.setValidator(QRegularExpressionValidator(regex_cf, self.in_cf_tutore))
        self.in_cf_tutore.textChanged.connect(
            lambda text: self.in_cf_tutore.setText(text.upper()) if text != text.upper() else None)

        form_tutore.addRow("Nome Tutore:", self.in_nome_tutore)
        form_tutore.addRow("Cognome Tutore:", self.in_cognome_tutore)
        form_tutore.addRow("Codice Fiscale Tutore:", self.in_cf_tutore)
        self.grp_tutore.setLayout(form_tutore)
        main_layout.addWidget(self.grp_tutore)

        # --- Bottoni Azione ---
        btn_layout = QHBoxLayout()
        self.btn_salva = QPushButton("Registra Atleta")
        self.btn_annulla = QPushButton("Annulla")

        self.btn_salva.clicked.connect(self._on_salva)
        self.btn_annulla.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_salva)
        btn_layout.addWidget(self.btn_annulla)
        main_layout.addLayout(btn_layout)

    def _on_salva(self) -> None:
        """Raccoglie i dati, effettua la validazione e impedisce la chiusura del form in caso di errore."""
        dati: Dict[str, Any] = {
            "nome": self.in_nome.text().strip(),
            "cognome": self.in_cognome.text().strip(),
            "cf": self.in_cf.text().strip().upper(),
            "dataNascita": self.in_data_nascita.date().toPyDate(),
            "campionato": self.cmb_campionato.currentText(),
            "email": self.in_email.text().strip().lower(),
            "password": self.in_password.text(),
            "documentoIdentita": "N/D",
            "liberatoriaPrivacy": "N/D",
            "certificatoMedico": None,
            "listaRate": []
        }

        # Se il check tutore è attivo, aggiungiamo i dati
        if self.grp_tutore.isChecked():
            dati["datiTutore"] = {
                "nome": self.in_nome_tutore.text().strip(),
                "cognome": self.in_cognome_tutore.text().strip(),
                "codiceFiscale": self.in_cf_tutore.text().strip().upper()
            }

        try:
            # L'import specifico qui è necessario per catturare le eccezioni custom a runtime
            from controller.account_controller import DatiNonValidiError, UserAlreadyExistsError, StorageErroreRete

            # Delega la logica e il salvataggio al Controller
            esito = self.account_ctr.registraUtente(ruolo="ATLETA", datiPersonali=dati)

            if esito:
                QMessageBox.information(self, "Successo", "Atleta registrato con successo a sistema.")
                self.accept()  # Chiude la finestra solo se tutto è andato a buon fine

        except DatiNonValidiError as e:
            QMessageBox.warning(self, "Errore di Validazione", str(e))
        except UserAlreadyExistsError as e:
            QMessageBox.warning(self, "Dati Duplicati", str(e))
        except StorageErroreRete as e:
            QMessageBox.critical(self, "Errore di Sistema", f"Problema di I/O col database:\n{str(e)}")
        except Exception as e:
            QMessageBox.critical(self, "Errore Imprevisto", f"Si è verificato un errore critico:\n{str(e)}")


class DialogAggiungiAllenatore(QDialog):
    """
    Finestra di dialogo per la registrazione di un membro dello Staff Tecnico (Allenatore).
    """

    def __init__(self, account_ctr: 'AccountController', parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.account_ctr = account_ctr
        self.setWindowTitle("Aggiungi Nuovo Allenatore")
        self.setMinimumWidth(400)
        self._setup_ui()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        grp_coach = QGroupBox("Dati Profilo Allenatore")
        form_coach = QFormLayout()

        # Definizioni RegEx
        regex_email = QRegularExpression(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
        regex_cf = QRegularExpression(r"^[A-Za-z]{6}[0-9]{2}[A-Za-z]{1}[0-9]{2}[A-Za-z]{1}[0-9]{3}[A-Za-z]{1}$")

        self.in_nome = QLineEdit()
        self.in_cognome = QLineEdit()

        self.in_cf = QLineEdit()
        self.in_cf.setValidator(QRegularExpressionValidator(regex_cf, self.in_cf))
        self.in_cf.setPlaceholderText("Es. RSSMRA80A01H501Z")
        self.in_cf.textChanged.connect(lambda text: self.in_cf.setText(text.upper()) if text != text.upper() else None)

        self.in_email = QLineEdit()
        self.in_email.setValidator(QRegularExpressionValidator(regex_email, self.in_email))
        self.in_email.setPlaceholderText("email@esempio.it")

        self.in_password = QLineEdit()
        self.in_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.in_password.setPlaceholderText("Min. 6 caratteri")

        self.cmb_qualifica = QComboBox()
        self.cmb_qualifica.addItems(["1° Grado", "2° Grado", "3° Grado", "Allievo Allenatore", "Smart Coach"])

        form_coach.addRow("Nome*:", self.in_nome)
        form_coach.addRow("Cognome*:", self.in_cognome)
        form_coach.addRow("Codice Fiscale*:", self.in_cf)
        form_coach.addRow("Qualifica:", self.cmb_qualifica)
        form_coach.addRow("Email*:", self.in_email)
        form_coach.addRow("Password*:", self.in_password)

        grp_coach.setLayout(form_coach)
        main_layout.addWidget(grp_coach)

        btn_layout = QHBoxLayout()
        self.btn_salva = QPushButton("Registra Allenatore")
        self.btn_annulla = QPushButton("Annulla")

        self.btn_salva.clicked.connect(self._on_salva)
        self.btn_annulla.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_salva)
        btn_layout.addWidget(self.btn_annulla)
        main_layout.addLayout(btn_layout)

    def _on_salva(self) -> None:
        dati: Dict[str, Any] = {
            "nome": self.in_nome.text().strip(),
            "cognome": self.in_cognome.text().strip(),
            "cf": self.in_cf.text().strip().upper(),
            "qualifica": self.cmb_qualifica.currentText(),
            "email": self.in_email.text().strip().lower(),
            "password": self.in_password.text(),
            "documentoIdentita": "N/D",
            "liberatoriaPrivacy": "N/D"
        }

        try:
            from controller.account_controller import DatiNonValidiError, UserAlreadyExistsError, StorageErroreRete
            esito = self.account_ctr.registraUtente(ruolo="ALLENATORE", datiPersonali=dati)

            if esito:
                QMessageBox.information(self, "Successo", "Allenatore inserito correttamente a sistema.")
                self.accept()

        except DatiNonValidiError as e:
            QMessageBox.warning(self, "Errore di Validazione", str(e))
        except UserAlreadyExistsError as e:
            QMessageBox.warning(self, "Dati Duplicati", str(e))
        except StorageErroreRete as e:
            QMessageBox.critical(self, "Errore di Sistema", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore Imprevisto", str(e))


class DialogModificaUtente(QDialog):
    """
    Finestra avanzata per la modifica dei dati di un utente esistente e il cambio di stato.
    I campi strutturali (come il CF) sono resi di sola lettura per coerenza dei dati.
    """

    def __init__(self, account_ctr: 'AccountController', dati_utente: Dict[str, Any],
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.account_ctr = account_ctr
        self.dati_utente = dati_utente
        self.id_utente = self.dati_utente.get("id")
        self.setWindowTitle(
            f"Modifica Profilo: {self.dati_utente.get('nome', '')} {self.dati_utente.get('cognome', '')}")
        self.setMinimumWidth(400)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.in_nome = QLineEdit(self.dati_utente.get("nome", ""))
        self.in_cognome = QLineEdit(self.dati_utente.get("cognome", ""))

        # Il Codice Fiscale è usato come chiave strutturale insieme all'email, ne blocchiamo la modifica manuale
        self.in_cf = QLineEdit(self.dati_utente.get("cf", ""))
        self.in_cf.setReadOnly(True)
        self.in_cf.setStyleSheet("background-color: #f0f0f0; color: #555;")

        # Applico comunque la validazione regex sull'email
        regex_email = QRegularExpression(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
        self.in_email = QLineEdit(self.dati_utente.get("email", ""))
        self.in_email.setValidator(QRegularExpressionValidator(regex_email, self.in_email))

        self.cmb_stato = QComboBox()
        self.cmb_stato.addItems(["ATTIVO", "SOSPESO", "BLOCCATO"])
        stato_corr = str(self.dati_utente.get("statoAccount", "ATTIVO")).upper()
        idx = self.cmb_stato.findText(stato_corr)
        if idx >= 0:
            self.cmb_stato.setCurrentIndex(idx)

        form_layout.addRow("Nome:", self.in_nome)
        form_layout.addRow("Cognome:", self.in_cognome)
        form_layout.addRow("Codice Fiscale (Solo lettura):", self.in_cf)
        form_layout.addRow("Email:", self.in_email)
        form_layout.addRow("Stato Operativo Account:", self.cmb_stato)

        layout.addLayout(form_layout)

        btn_layout = QHBoxLayout()
        btn_salva = QPushButton("Salva Modifiche")
        btn_annulla = QPushButton("Annulla")

        btn_salva.clicked.connect(self._on_salva)
        btn_annulla.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_salva)
        btn_layout.addWidget(btn_annulla)
        layout.addLayout(btn_layout)

    def _on_salva(self) -> None:
        nuovi_dati: Dict[str, Any] = {
            "nome": self.in_nome.text().strip(),
            "cognome": self.in_cognome.text().strip(),
            "email": self.in_email.text().strip().lower()
        }
        nuovo_stato = self.cmb_stato.currentText()
        stato_precedente = self.dati_utente.get("statoAccount", "ATTIVO")

        try:
            from controller.account_controller import DatiNonValidiError, StorageErroreRete

            # Aggiorniamo prima le info anagrafiche
            self.account_ctr.modificaAccount(self.id_utente, nuovi_dati)

            # Se l'admin ha variato lo stato operativo (es: da BLOCCATO ad ATTIVO), invochiamo il metodo specifico
            if nuovo_stato != stato_precedente:
                self.account_ctr.cambiaStatoAccount(self.id_utente, nuovo_stato)

            QMessageBox.information(self, "Profilo Aggiornato", "Modifiche salvate con successo.")
            self.accept()

        except DatiNonValidiError as e:
            QMessageBox.warning(self, "Validazione Fallita", str(e))
        except StorageErroreRete as e:
            QMessageBox.critical(self, "Errore Database", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore Fatale", str(e))