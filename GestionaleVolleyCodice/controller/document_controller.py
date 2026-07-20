# file: controller/document_controller.py
import os
import shutil
import time
from datetime import datetime, date
from typing import TYPE_CHECKING, Dict, Any, Optional, List

from model.amministrazione import StatoCertificato, CertificatoMedico, NotificheDocumenti, CanaleComunicazione
from model.utente import StatoAccount

if TYPE_CHECKING:
    from model.storage import StorageManager

# ==========================================
# ECCEZIONI PERSONALIZZATE DEL CONTROLLER
# ==========================================
class DocumentControllerError(Exception):
    pass

class CertificatoScadutoError(DocumentControllerError):
    pass

class ValidazioneDocumentoFallitaError(DocumentControllerError):
    pass

class DocumentoNonTrovatoError(DocumentControllerError):
    pass

class StorageIOPermissionError(DocumentControllerError):
    pass

# ==========================================
# CLASSE CONTROLLER
# ==========================================
class DocumentController:
    """
    Controller responsabile della logica di business dei documenti.
    Gestisce l'approvazione, il salvataggio fisico dei file e i vincoli temporali.
    """
    def __init__(self, storage_manager: 'StorageManager'):
        self._storage = storage_manager

    # ------------------------------------------
    # METODI DI SUPPORTO (PRIVATI)
    # ------------------------------------------
    def _genera_id_notifica(self, notifiche: Dict[str, Any]) -> str:
        if not notifiche:
            return "NOTD_0001"
        id_numerici = []
        for nid in notifiche.keys():
            if nid.startswith("NOTD_"):
                try:
                    id_numerici.append(int(nid.split("_")[1]))
                except ValueError:
                    continue
        nuovo_numero = max(id_numerici) + 1 if id_numerici else 1
        return f"NOTD_{nuovo_numero:04d}"

    def _parse_data(self, data_str: Any) -> date:
        try:
            if isinstance(data_str, (date, datetime)):
                return data_str if isinstance(data_str, date) else data_str.date()
            return datetime.strptime(str(data_str).strip(), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            raise ValidazioneDocumentoFallitaError(f"Formato data non valido: {data_str}. Usare YYYY-MM-DD.")

    def _copia_file_locale(self, idUtente: str, absolute_source_path: str, cartella_destinazione: str) -> str:
        """
        Copia fisicamente il documento selezionato in un folder locale del gestionale per prevenire la perdita
        dei dati nel caso in cui l'utente sposti o elimini l'originale dal suo computer.
        """
        if not os.path.exists(absolute_source_path):
            raise ValidazioneDocumentoFallitaError("Il file sorgente non esiste o è stato rimosso.")

        # Generiamo il path assoluto della cartella di storage interno
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'storage', 'docs', cartella_destinazione))
        os.makedirs(base_dir, exist_ok=True)

        _, ext = os.path.splitext(absolute_source_path)
        timestamp = int(time.time())
        nuovo_nome_file = f"{idUtente}_{timestamp}{ext}"
        dest_path = os.path.join(base_dir, nuovo_nome_file)

        try:
            shutil.copy2(absolute_source_path, dest_path)
            # Ritorna il path relativo per mantenere la portabilità tra OS
            return f"storage/docs/{cartella_destinazione}/{nuovo_nome_file}"
        except Exception as e:
            raise StorageIOPermissionError(f"Impossibile copiare il file nel sistema: {str(e)}")

    # ------------------------------------------
    # METODI DI LETTURA (PER LA VIEW)
    # ------------------------------------------
    def get_tutti_certificati(self) -> List[Dict[str, Any]]:
        """
        Estrae lo stato dei certificati medici di TUTTI gli atleti registrati.
        """
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            lista_certificati = []
            for uid, dati in utenti.items():
                if str(dati.get("ruolo", "")).upper() == "ATLETA":
                    if "certificatoMedico" in dati and isinstance(dati["certificatoMedico"], dict):
                        cert = dati["certificatoMedico"]
                        lista_certificati.append({
                            "id_atleta": int(uid),
                            "data_emissione": cert.get("dataEmissione", ""),
                            "data_scadenza": cert.get("dataScadenza", ""),
                            "stato": cert.get("statoCertificato", "ATTESA")
                        })
                    else:
                        lista_certificati.append({
                            "id_atleta": int(uid),
                            "data_emissione": "N/D",
                            "data_scadenza": "N/D",
                            "stato": "NON CARICATO"
                        })
            return lista_certificati
        except Exception as e:
            raise StorageIOPermissionError(f"Errore durante il caricamento dei certificati: {str(e)}")

    # ------------------------------------------
    # LOGICA DI BUSINESS (PUBBLICI)
    # ------------------------------------------
    def caricaCertificato(self, idUtente: int, file_path: str, dataEmissione: str, dataScadenza: str) -> Dict[str, Any]:
        if not file_path or not file_path.strip():
            raise ValidazioneDocumentoFallitaError("Il percorso del file del certificato non può essere vuoto.")

        dt_emissione = self._parse_data(dataEmissione)
        dt_scadenza = self._parse_data(dataScadenza)

        if dt_scadenza < dt_emissione:
            raise ValueError("La data di scadenza non può essere antecedente alla data di emissione.")

        utente_id_str = str(idUtente)
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            if utente_id_str not in utenti:
                raise DocumentoNonTrovatoError(f"Utente ID {idUtente} inesistente.")

            # Clona fisicamente il file selezionato dalla view
            path_interno_sicuro = self._copia_file_locale(utente_id_str, file_path.strip(), "certificati")

            cert_obj = CertificatoMedico(
                dataEmissione=dt_emissione,
                dataScadenza=dt_scadenza,
                file=path_interno_sicuro, # Salviamo il path relativo gestito
                statoCertificato=StatoCertificato.ATTESA
            )

            certificato_dati = cert_obj.to_dict()
            utenti[utente_id_str]["certificatoMedico"] = certificato_dati
            self._storage.salva_record("utenti", utente_id_str, utenti[utente_id_str])

            return certificato_dati

        except DocumentControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Errore durante l'aggiornamento del certificato: {str(e)}")

    def caricaDocumento(self, idUtente: int, tipoDocumento: str, file_path: str, dataScadenza: Optional[str] = None) -> None:
        if not file_path or not file_path.strip():
            raise ValidazioneDocumentoFallitaError("Percorso file assente o non valido.")
        if not tipoDocumento or not tipoDocumento.strip():
            raise ValidazioneDocumentoFallitaError("Specifica della tipologia di documento mancante.")

        if dataScadenza and dataScadenza.strip():
            self._parse_data(dataScadenza)

        utente_id_str = str(idUtente)
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            if utente_id_str not in utenti:
                raise DocumentoNonTrovatoError(f"Utente ID {idUtente} non trovato.")

            # Clona fisicamente il file selezionato dalla view
            path_interno_sicuro = self._copia_file_locale(utente_id_str, file_path.strip(), "documenti")

            documento_dati = {
                "file_path": path_interno_sicuro,
                "dataScadenza": dataScadenza.strip() if (dataScadenza and dataScadenza.strip()) else "Illimitata"
            }

            utenti[utente_id_str][tipoDocumento] = documento_dati
            self._storage.salva_record("utenti", utente_id_str, utenti[utente_id_str])

        except DocumentControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Errore di sistema nel salvataggio del documento: {str(e)}")

    def gestisciApprovazioneCertificato(self, idUtente: int, statoCertificato: str) -> None:
        stati_ammessi = [StatoCertificato.VALIDATO.name, StatoCertificato.RIFIUTATO.name]

        if statoCertificato not in stati_ammessi:
            raise ValidazioneDocumentoFallitaError(f"Stato certificato non consentito: {statoCertificato}")

        utente_id_str = str(idUtente)
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            notifiche = self._storage.leggi_collezione("notifiche_documenti") or {}

            if utente_id_str not in utenti:
                raise DocumentoNonTrovatoError("L'utente richiesto non è presente nel database.")

            utente = utenti[utente_id_str]
            if "certificatoMedico" not in utente:
                raise DocumentoNonTrovatoError("Nessun certificato medico registrato per questo utente.")

            utente["certificatoMedico"]["statoCertificato"] = statoCertificato
            notifica_obj = NotificheDocumenti(canaleUtilizzato=CanaleComunicazione.MAIL, destinatario=[])

            if statoCertificato == StatoCertificato.RIFIUTATO.name:
                utente["statoAccount"] = StatoAccount.SOSPESO.name
                notifica_obj.tipoMessaggio = (
                    "Il tuo certificato medico è stato RIFIUTATO a seguito delle verifiche. "
                    "L'account è stato SOSPESO. Caricare un nuovo documento idoneo."
                )
            elif statoCertificato == StatoCertificato.VALIDATO.name:
                if utente.get("statoAccount") == StatoAccount.SOSPESO.name:
                    utente["statoAccount"] = StatoAccount.ATTIVO.name
                notifica_obj.tipoMessaggio = "Il tuo certificato medico è stato verificato e VALIDATO con successo."

            self._storage.salva_record("utenti", utente_id_str, utente)

            id_notifica = self._genera_id_notifica(notifiche)
            self._storage.salva_record("notifiche_documenti", id_notifica, notifica_obj.to_dict())

        except DocumentControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Impossibile registrare l'approvazione: {str(e)}")

    def avviaVerificaScadenzeCertificati(self) -> bool:
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            notifiche = self._storage.leggi_collezione("notifiche_documenti") or {}
        except Exception as e:
            raise StorageIOPermissionError(f"Errore di I/O durante job scadenze certificati: {str(e)}")

        oggi = date.today()
        aggiornamenti_effettuati = False
        nuove_notifiche = {}

        for utente_id_str, dati_utente in utenti.items():
            if "certificatoMedico" in dati_utente:
                cert_dati = dati_utente["certificatoMedico"]
                stato_attuale = str(cert_dati.get("statoCertificato", "")).upper()

                if stato_attuale in ["VALIDATO", "ATTESA"]:
                    data_scadenza_str = cert_dati.get("dataScadenza")
                    if data_scadenza_str:
                        try:
                            data_scadenza = date.fromisoformat(str(data_scadenza_str))
                        except (ValueError, TypeError):
                            continue

                        if data_scadenza < oggi:
                            cert_dati["statoCertificato"] = StatoCertificato.RIFIUTATO.name
                            dati_utente["statoAccount"] = StatoAccount.SOSPESO.name
                            aggiornamenti_effettuati = True

                            notifica = NotificheDocumenti(canaleUtilizzato=CanaleComunicazione.MAIL, destinatario=[])
                            notifica.inviaAvvisoScadenzaCertificato(id_atleta=int(utente_id_str))

                            dizionario_cumulativo = {**notifiche, **nuove_notifiche}
                            id_notifica = self._genera_id_notifica(dizionario_cumulativo)
                            nuove_notifiche[id_notifica] = notifica.to_dict()

                            try:
                                self._storage.salva_record("utenti", utente_id_str, dati_utente)
                            except Exception as e:
                                raise StorageIOPermissionError(f"Impossibile sospendere utente {utente_id_str}: {str(e)}")

        if nuove_notifiche:
            try:
                for not_id, not_data in nuove_notifiche.items():
                    self._storage.salva_record("notifiche_documenti", not_id, not_data)
            except Exception as e:
                raise StorageIOPermissionError(f"Errore nel salvataggio avvisi: {str(e)}")

        return aggiornamenti_effettuati