# file: view/gestione_documenti_view.py

from typing import TYPE_CHECKING, Optional
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QWidget, QLabel
)
from PyQt6.QtCore import Qt

# Type hinting per Dependency Injection pura senza import circolari a runtime
if TYPE_CHECKING:
    from controller.document_controller import DocumentController
    from controller.account_controller import AccountController


class DialogApprovazioneCertificati(QDialog):
    """
    Finestra di dialogo per la gestione rapida dei certificati medici in sospeso.
    Mostra solo i certificati in 'ATTESA' e ne permette l'approvazione o il rifiuto.
    Gestisce l'incapsulamento degli errori e la validazione della view.
    """

    def __init__(self, doc_ctr: 'DocumentController', account_ctr: 'AccountController',
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.doc_ctr = doc_ctr
        self.account_ctr = account_ctr
        self.setWindowTitle("Approvazione Certificati in Attesa")
        self.setMinimumWidth(650)
        self.setMinimumHeight(400)

        self._setup_ui()
        self._refresh_data()

    def _setup_ui(self) -> None:
        """Costruisce l'interfaccia utente in modo dichiarativo e modulare."""
        layout = QVBoxLayout(self)

        info_label = QLabel("Elenco dei certificati medici caricati dagli atleti e in attesa di validazione:")
        layout.addWidget(info_label)

        # Setup Tabella Dati
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID Atleta", "Nome Atleta", "Emissione", "Scadenza"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        # Setup Bottoni Operativi
        btn_layout = QHBoxLayout()
        self.btn_approva = QPushButton("Approva Certificato")
        self.btn_approva.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 6px;")

        self.btn_rifiuta = QPushButton("Rifiuta Certificato")
        self.btn_rifiuta.setStyleSheet("background-color: #F44336; color: white; font-weight: bold; padding: 6px;")

        self.btn_chiudi = QPushButton("Chiudi Finestra")

        # Segnali
        self.btn_approva.clicked.connect(self._on_approva)
        self.btn_rifiuta.clicked.connect(self._on_rifiuta)
        self.btn_chiudi.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_approva)
        btn_layout.addWidget(self.btn_rifiuta)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_chiudi)

        layout.addLayout(btn_layout)

    def _get_nome_atleta(self, id_atleta: int) -> str:
        """Metodo helper per incrociare l'ID con l'AccountController ed estrarre il nominativo."""
        if not self.account_ctr:
            return "N/D"
        try:
            utenti = self.account_ctr.get_tutti_utenti()
            for u in utenti:
                if u.get("id") == id_atleta:
                    return f"{u.get('nome', '')} {u.get('cognome', '')}"
        except Exception:
            # Fallback silente per non bloccare la UI di fronte ad atleti non trovati
            pass
        return "Atleta Eliminato/Non Trovato"

    def _refresh_data(self) -> None:
        """Aggiorna la vista recuperando dal Controller solo i record in ATTESA."""
        self.table.setRowCount(0)
        try:
            tutti_certificati = self.doc_ctr.get_tutti_certificati()
            # Logica lato View: filtro grafico limitato solo alle pratiche aperte
            cert_attesa = [c for c in tutti_certificati if str(c.get("stato")).upper() == "ATTESA"]

            for r_idx, c in enumerate(cert_attesa):
                self.table.insertRow(r_idx)
                id_atl = c.get("id_atleta", "")

                # Cast sicuro a intero per l'incrocio coi nomi
                try:
                    id_int = int(id_atl)
                    nome_atleta = self._get_nome_atleta(id_int)
                except ValueError:
                    nome_atleta = "N/D"

                self.table.setItem(r_idx, 0, QTableWidgetItem(str(id_atl)))
                self.table.setItem(r_idx, 1, QTableWidgetItem(nome_atleta))
                self.table.setItem(r_idx, 2, QTableWidgetItem(str(c.get("data_emissione", ""))))
                self.table.setItem(r_idx, 3, QTableWidgetItem(str(c.get("data_scadenza", ""))))

        except Exception as e:
            QMessageBox.critical(self, "Errore Caricamento",
                                 f"Impossibile contattare lo storage per i certificati:\n{str(e)}")

    def _get_selected_id(self) -> Optional[int]:
        """Estrae e valida in modo sicuro l'ID selezionato dall'Admin."""
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selezione Necessaria", "Seleziona un certificato dalla tabella per procedere.")
            return None

        item = self.table.item(row, 0)
        if item:
            try:
                return int(item.text().strip())
            except ValueError:
                pass

        QMessageBox.critical(self, "Errore", "L'ID estratto dalla tabella risulta corrotto o mancante.")
        return None

    def _on_approva(self) -> None:
        """Raccoglie la volontà di approvazione e la demanda al Controller con gestione errori."""
        id_atleta = self._get_selected_id()
        if not id_atleta:
            return

        try:
            # Import a runtime per il pattern Architetturale
            from controller.document_controller import ValidazioneDocumentoFallitaError, DocumentoNonTrovatoError, \
                StorageIOPermissionError

            self.doc_ctr.gestisciApprovazioneCertificato(id_atleta, "VALIDATO")
            QMessageBox.information(self, "Successo", f"Il certificato per l'Atleta ID [{id_atleta}] è stato VALIDATO.")
            self._refresh_data()

        except ValidazioneDocumentoFallitaError as e:
            QMessageBox.warning(self, "Operazione Rifiutata", str(e))
        except DocumentoNonTrovatoError as e:
            QMessageBox.warning(self, "Dati Incoerenti", str(e))
        except StorageIOPermissionError as e:
            QMessageBox.critical(self, "Storage Offline", f"Errore critico di database:\n{str(e)}")
        except Exception as e:
            QMessageBox.critical(self, "Errore Critico", f"Errore software imprevisto:\n{str(e)}")

    def _on_rifiuta(self) -> None:
        """Rifiuta il documento. Richiede una conferma visiva prima della sospensione account."""
        id_atleta = self._get_selected_id()
        if not id_atleta:
            return

        reply = QMessageBox.question(
            self,
            "Conferma Azione Distruttiva",
            f"Confermi di voler RIFIUTARE il documento?\nAttenzione: l'account dell'Atleta ID [{id_atleta}] verrà SOSPESO.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                from controller.document_controller import ValidazioneDocumentoFallitaError, DocumentoNonTrovatoError, \
                    StorageIOPermissionError

                self.doc_ctr.gestisciApprovazioneCertificato(id_atleta, "RIFIUTATO")
                QMessageBox.information(self, "Documento Rifiutato",
                                        "Il certificato è stato bocciato e l'atleta è stato temporaneamente sospeso.")
                self._refresh_data()

            except ValidazioneDocumentoFallitaError as e:
                QMessageBox.warning(self, "Validazione Fallita", str(e))
            except DocumentoNonTrovatoError as e:
                QMessageBox.warning(self, "Mancanza Dati", str(e))
            except StorageIOPermissionError as e:
                QMessageBox.critical(self, "Errore Sistema", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Errore Irreversibile", str(e))