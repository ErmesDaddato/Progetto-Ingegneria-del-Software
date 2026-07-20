# file: view/gestione_pagamenti_view.py

from typing import TYPE_CHECKING, Optional, Dict, Any, List
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QWidget, QLabel, QInputDialog, QGroupBox, QFormLayout
)
from PyQt6.QtCore import Qt

# Import per il Type Hinting (Dependency Injection)
if TYPE_CHECKING:
    from controller.payment_controller import PaymentController
    from controller.account_controller import AccountController


class TabelloneContabileDialog(QDialog):
    """
    Finestra di dialogo avanzata per la gestione completa dei pagamenti (RF15-RF21).
    Funge da 'Tabellone Contabile', permettendo di visualizzare tutte le rate,
    generare piani stagionali e registrare gli incassi.
    """

    def __init__(
            self,
            pay_ctr: 'PaymentController',
            account_ctr: 'AccountController',
            parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.pay_ctr = pay_ctr
        self.account_ctr = account_ctr

        self.setWindowTitle("Tabellone Contabile - Gestione Pagamenti e Rate")
        self.setMinimumWidth(850)
        self.setMinimumHeight(500)

        # Mappa per la cache dei nomi utente per evitare query continue
        self._cache_nomi_utenti: Dict[int, str] = {}

        self._setup_ui()
        self._refresh_data()

    def _setup_ui(self) -> None:
        """Costruisce l'interfaccia utente in modo dichiarativo e modulare."""
        layout = QVBoxLayout(self)

        # --- SEZIONE SUPERIORE: Azioni Globali ---
        top_layout = QHBoxLayout()
        info_label = QLabel("<b>Elenco Globale Rate e Situazione Contabile</b>")

        self.btn_genera_piano = QPushButton("Genera Piano Stagionale per Atleta")
        self.btn_genera_piano.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
        self.btn_genera_piano.clicked.connect(self._on_genera_piano)

        self.btn_verifica_scadenze = QPushButton("Forza Verifica Scadenze (Batch)")
        self.btn_verifica_scadenze.clicked.connect(self._on_verifica_scadenze)

        top_layout.addWidget(info_label)
        top_layout.addStretch()
        top_layout.addWidget(self.btn_genera_piano)
        top_layout.addWidget(self.btn_verifica_scadenze)
        layout.addLayout(top_layout)

        # --- SEZIONE CENTRALE: Tabella Dati ---
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "ID Rata", "Atleta", "Importo (€)", "Emissione", "Scadenza", "Stato"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        # Permette l'ordinamento cliccando sugli header
        self.table.setSortingEnabled(True)
        layout.addWidget(self.table)

        # --- SEZIONE INFERIORE: Azioni su Singola Rata ---
        btn_layout = QHBoxLayout()

        self.btn_incassa = QPushButton("Registra Pagamento Selezionato")
        self.btn_incassa.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;")
        self.btn_incassa.clicked.connect(self._on_registra_incasso)

        self.btn_chiudi = QPushButton("Chiudi Tabellone")
        self.btn_chiudi.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_incassa)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_chiudi)
        layout.addLayout(btn_layout)

    # ---------------------------------------------------------
    # METODI HELPER PRIVATI (BULLETPROOF)
    # ---------------------------------------------------------
    def _get_nome_atleta(self, id_atleta: int) -> str:
        """Risolve l'ID Atleta nel suo nome completo, usando una cache in memoria."""
        if id_atleta in self._cache_nomi_utenti:
            return self._cache_nomi_utenti[id_atleta]

        try:
            utenti = self.account_ctr.get_tutti_utenti()
            for u in utenti:
                if u.get("id") == id_atleta:
                    nome_completo = f"[{id_atleta}] {u.get('nome', '')} {u.get('cognome', '')}"
                    self._cache_nomi_utenti[id_atleta] = nome_completo
                    return nome_completo
        except Exception:
            pass  # Ignora errori DB qui, usiamo il fallback

        return f"ID: {id_atleta} (Sconosciuto)"

    def _refresh_data(self) -> None:
        """Interroga il Controller e aggiorna la UI, disabilitando temporaneamente il sorting per evitare bug."""
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)

        try:
            pagamenti = self.pay_ctr.get_tutti_pagamenti()
            for r_idx, p in enumerate(pagamenti):
                self.table.insertRow(r_idx)

                # ID Rata
                self.table.setItem(r_idx, 0, QTableWidgetItem(str(p.get("id_rata", ""))))

                # Nome Atleta
                try:
                    id_atleta = int(p.get("id_atleta", 0))
                    nome_atleta = self._get_nome_atleta(id_atleta)
                except ValueError:
                    nome_atleta = "N/D"
                self.table.setItem(r_idx, 1, QTableWidgetItem(nome_atleta))

                # Importo formattato
                try:
                    importo = float(p.get("importo", 0.0))
                    importo_str = f"{importo:.2f} €"
                except ValueError:
                    importo_str = str(p.get("importo", ""))

                # Allinea l'importo a destra
                item_importo = QTableWidgetItem(importo_str)
                item_importo.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r_idx, 2, item_importo)

                # Date
                self.table.setItem(r_idx, 3, QTableWidgetItem(str(p.get("data_emissione", ""))))
                self.table.setItem(r_idx, 4, QTableWidgetItem(str(p.get("data_scadenza", ""))))

                # Stato con colorazione visiva
                stato = str(p.get("stato", "")).upper()
                item_stato = QTableWidgetItem(stato)
                item_stato.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if stato == "PAGATA":
                    item_stato.setForeground(Qt.GlobalColor.darkGreen)
                    item_stato.setFont(self._get_bold_font())
                elif stato == "SCADUTA":
                    item_stato.setForeground(Qt.GlobalColor.red)
                    item_stato.setFont(self._get_bold_font())
                elif stato == "PENDENTE":
                    item_stato.setForeground(Qt.GlobalColor.darkYellow)

                self.table.setItem(r_idx, 5, item_stato)

        except Exception as e:
            QMessageBox.critical(self, "Errore di Rete", f"Impossibile caricare il tabellone contabile:\n{str(e)}")
        finally:
            self.table.setSortingEnabled(True)

    def _get_bold_font(self):
        """Restituisce un font in grassetto."""
        font = self.table.font()
        font.setBold(True)
        return font

    # ---------------------------------------------------------
    # HANDLERS DELLA LOGICA DI BUSINESS
    # ---------------------------------------------------------
    def _on_verifica_scadenze(self) -> None:
        """Forza l'esecuzione del job di verifica morosità (RF16)."""
        try:
            from controller.payment_controller import StorageIOPermissionError

            esito = self.pay_ctr.avviaVerificaScadenzePagamenti()
            if esito:
                QMessageBox.warning(
                    self,
                    "Scadenze Rilevate",
                    "Sono state rilevate rate scadute non pagate.\nGli account dei relativi atleti sono stati BLOCCATI automaticamente."
                )
            else:
                QMessageBox.information(self, "Controllo Terminato",
                                        "Nessuna nuova rata scaduta rilevata. Tutti in regola.")

            self._refresh_data()

        except StorageIOPermissionError as e:
            QMessageBox.critical(self, "Errore Storage", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore Imprevisto", f"Impossibile eseguire il batch:\n{str(e)}")

    def _on_genera_piano(self) -> None:
        """Richiede l'ID Atleta e invoca il Controller per generare il piano stagionale."""
        # Usa QInputDialog per una UX veloce per l'admin
        id_str, ok = QInputDialog.getText(
            self,
            "Generazione Piano Stagionale",
            "Inserisci l'ID dell'Atleta per cui generare le rate:"
        )

        if not ok or not id_str.strip():
            return

        id_str = id_str.strip()
        if not id_str.isdigit():
            QMessageBox.warning(self, "Validazione", "L'ID Atleta deve essere un numero intero valido.")
            return

        try:
            from controller.payment_controller import ValidazionePagamentoFallitaError, StorageIOPermissionError

            rate_generate = self.pay_ctr.generaPianoStagionale(id_str)
            QMessageBox.information(
                self,
                "Successo",
                f"Piano stagionale generato con successo.\nEmesse {len(rate_generate)} nuove rate."
            )
            self._refresh_data()

        except ValidazionePagamentoFallitaError as e:
            QMessageBox.warning(self, "Operazione Negata", str(e))
        except StorageIOPermissionError as e:
            QMessageBox.critical(self, "Errore Database", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Errore Fatale", f"Si è verificato un errore di sistema:\n{str(e)}")

    def _on_registra_incasso(self) -> None:
        """Legge la rata selezionata dalla tabella e ne registra l'incasso, gestendo gli sblocchi."""
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Nessuna Selezione",
                                "Seleziona una rata dal tabellone per registrarne l'incasso.")
            return

        item_id = self.table.item(row, 0)
        item_stato = self.table.item(row, 5)

        if not item_id or not item_stato:
            QMessageBox.critical(self, "Errore View", "Dati riga non leggibili.")
            return

        id_rata = item_id.text().strip()
        stato = item_stato.text().strip()

        if stato == "PAGATA":
            QMessageBox.information(self, "Già Saldata", f"La rata {id_rata} risulta già regolarmente pagata.")
            return

        # Chiede conferma, specialmente se la rata era scaduta (per sblocco account)
        msg = f"Confermi di aver ricevuto il pagamento per la rata {id_rata}?"
        if stato == "SCADUTA":
            msg += "\n\nNota: La registrazione di questo pagamento sbloccherà automaticamente l'account dell'atleta se era bloccato per morosità."

        reply = QMessageBox.question(
            self,
            "Conferma Incasso",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                from controller.payment_controller import PagamentoNonTrovatoError, ValidazionePagamentoFallitaError, \
                    StorageIOPermissionError

                self.pay_ctr.registraIncassoRata(id_rata)
                QMessageBox.information(self, "Pagamento Registrato", "Incasso registrato con successo a sistema.")
                self._refresh_data()

            except PagamentoNonTrovatoError as e:
                QMessageBox.critical(self, "Errore Dati", str(e))
            except ValidazionePagamentoFallitaError as e:
                QMessageBox.warning(self, "Operazione Rifiutata", str(e))
            except StorageIOPermissionError as e:
                QMessageBox.critical(self, "Errore Storage", str(e))
            except Exception as e:
                QMessageBox.critical(self, "Errore Imprevisto", f"Errore durante l'incasso:\n{str(e)}")