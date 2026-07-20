# file: controller/account_controller.py
import re
from datetime import date
from typing import TYPE_CHECKING, Dict, List, Optional, Any

# Importazione delle classi di dominio (Model) per applicare le regole di business
from model.utente import StatoAccount, Atleta, Allenatore, Amministratore

if TYPE_CHECKING:
    from model.storage import StorageManager

# ==========================================
# ECCEZIONI PERSONALIZZATE DEL CONTROLLER
# ==========================================
class AccountControllerError(Exception):
    """Classe base per le eccezioni dell'AccountController."""
    pass

class AutenticazioneFallitaError(AccountControllerError):
    """Sollevata quando le credenziali inserite non sono corrette."""
    pass

class AccountBloccatoSospesoError(AccountControllerError):
    """Sollevata quando l'account è valido ma risulta BLOCCATO o SOSPESO."""
    pass

class DatiNonValidiError(AccountControllerError):
    """Sollevata quando la validazione dei dati in ingresso fallisce."""
    pass

class UserAlreadyExistsError(AccountControllerError):
    """Sollevata in fase di registrazione se email o codice fiscale sono già presenti."""
    pass

class StorageErroreRete(AccountControllerError):
    """Sollevata per incapsulare errori di I/O o del modulo StorageManager."""
    pass

# ==========================================
# CLASSE CONTROLLER
# ==========================================
class AccountController:
    """
    Controller responsabile della logica di business relativa agli Account.
    Garantisce la validazione dei dati istanziando il Model e interagisce in sicurezza
    con il layer di persistenza JSON.
    """
    def __init__(self, storage_manager: 'StorageManager'):
        """
        Inizializza il controller con l'istanza di persistenza iniettata.
        """
        self._storage = storage_manager
        self.utente_corrente: Optional[Dict[str, Any]] = None

    # ------------------------------------------
    # METODI DI SUPPORTO (PRIVATI)
    # ------------------------------------------
    def _valida_email(self, email: str) -> bool:
        """Verifica che l'email rispetti un formato standard via Regex."""
        pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        return bool(re.match(pattern, email.strip()))

    def _genera_nuovo_id(self, utenti: Dict[str, Any]) -> int:
        """Genera un ID numerico incrementale univoco analizzando lo storage."""
        if not utenti:
            return 1
        id_numerici = []
        for uid in utenti.keys():
            try:
                id_numerici.append(int(uid))
            except ValueError:
                continue
        return max(id_numerici) + 1 if id_numerici else 1

    # ------------------------------------------
    # METODI DI LETTURA (PER LA VIEW)
    # ------------------------------------------
    def get_tutti_utenti(self) -> List[Dict[str, Any]]:
        """
        Recupera la lista di tutti gli utenti formattata per la View.
        Sanitizza l'output rimuovendo le password.
        """
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            lista_utenti = []
            for uid, dati in utenti.items():
                dati_sicuri = dati.copy()
                dati_sicuri["id"] = int(uid)  # Assicura l'iniezione dell'ID nel dizionario
                dati_sicuri.pop("password", None)  # Rimuove dati sensibili per la View
                lista_utenti.append(dati_sicuri)
            return lista_utenti
        except Exception as e:
            raise StorageErroreRete(f"Errore nel recupero della lista utenti: {str(e)}")

    def get_atleti(self) -> List[Dict[str, Any]]:
        """
        Recupera esclusivamente gli utenti con ruolo ATLETA (utile per convocazioni/certificati).
        """
        try:
            tutti = self.get_tutti_utenti()
            return [u for u in tutti if str(u.get("ruolo", "")).upper() == "ATLETA"]
        except AccountControllerError:
            raise
        except Exception as e:
            raise StorageErroreRete(f"Errore nel recupero degli atleti: {str(e)}")

    # ------------------------------------------
    # LOGICA DI BUSINESS (PUBBLICI)
    # ------------------------------------------
    def effettuaLogin(self, email: str, password: str) -> Dict[str, Any]:
        """Gestisce il login di un utente, validando credenziali e stato dell'account."""
        email_clean = email.strip().lower()
        if not self._valida_email(email_clean):
            raise DatiNonValidiError("Il formato dell'indirizzo email non è valido.")

        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
        except Exception as e:
            raise StorageErroreRete(f"Errore di comunicazione con il database: {str(e)}")

        utente_trovato = None
        for uid, dati in utenti.items():
            if dati.get("email", "").strip().lower() == email_clean and dati.get("password") == password:
                utente_trovato = dati.copy()
                try:
                    utente_trovato["id"] = int(uid)
                except ValueError:
                    raise DatiNonValidiError("Rilevato un ID utente non numerico nel database.")
                break

        if not utente_trovato:
            raise AutenticazioneFallitaError("Email o password errati.")

        stato_corrente = utente_trovato.get("statoAccount", StatoAccount.ATTIVO.name)
        if stato_corrente in [StatoAccount.BLOCCATO.name, StatoAccount.SOSPESO.name]:
            raise AccountBloccatoSospesoError(
                f"Accesso negato. Il tuo account risulta attualmente {stato_corrente}."
            )

        self.utente_corrente = utente_trovato.copy()
        dati_sanitizzati = utente_trovato.copy()
        dati_sanitizzati.pop("password", None)
        return dati_sanitizzati

    def effettuaLogout(self) -> None:
        """Effettua il logout dell'utente corrente."""
        self.utente_corrente = None

    def registraUtente(self, ruolo: str, datiPersonali: Dict[str, Any]) -> bool:
        """
        Registra un nuovo utente nel sistema.
        Interfaccia i dati grezzi con le classi del Model per validare la business logic.
        """
        ruolo_upper = ruolo.upper().strip()
        campi_obbligatori = ["nome", "cognome", "email", "password", "cf"]

        if ruolo_upper == "ATLETA":
            campi_obbligatori.append("dataNascita")

        for campo in campi_obbligatori:
            if campo not in datiPersonali or not str(datiPersonali[campo]).strip():
                raise DatiNonValidiError(f"Il campo obbligatorio '{campo}' non può essere vuoto.")

        email_clean = str(datiPersonali["email"]).strip().lower()
        cf_clean = str(datiPersonali["cf"]).strip().upper()

        if not self._valida_email(email_clean):
            raise DatiNonValidiError("Il formato dell'indirizzo email non è valido.")
        if len(datiPersonali["password"]) < 6:
            raise DatiNonValidiError("La password deve contenere almeno 6 caratteri.")

        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
        except Exception as e:
            raise StorageErroreRete(f"Impossibile accedere al database: {str(e)}")

        for dati in utenti.values():
            if dati.get("email", "").strip().lower() == email_clean:
                raise UserAlreadyExistsError("L'indirizzo email inserito è registrato.")
            if dati.get("cf", "").strip().upper() == cf_clean:
                raise UserAlreadyExistsError("Il codice fiscale inserito è presente a sistema.")

        nuovo_id = self._genera_nuovo_id(utenti)

        try:
            if ruolo_upper == "ATLETA":
                data_nascita_input = datiPersonali["dataNascita"]
                if isinstance(data_nascita_input, str):
                    dt_nascita = date.fromisoformat(data_nascita_input)
                elif isinstance(data_nascita_input, date):
                    dt_nascita = data_nascita_input
                else:
                    raise ValueError("Formato data di nascita non riconosciuto.")

                utente_obj = Atleta(
                    id=nuovo_id,
                    nome=datiPersonali["nome"],
                    cognome=datiPersonali["cognome"],
                    email=email_clean,
                    password=datiPersonali["password"],
                    cf=cf_clean,
                    documentoIdentita=datiPersonali.get("documentoIdentita", "N/D"),
                    liberatoriaPrivacy=datiPersonali.get("liberatoriaPrivacy", "N/D"),
                    dataNascita=dt_nascita,
                    campionato=datiPersonali.get("campionato", "N/D"),
                    datiTutore=datiPersonali.get("datiTutore")
                )
            elif ruolo_upper == "ALLENATORE":
                utente_obj = Allenatore(
                    id=nuovo_id,
                    nome=datiPersonali["nome"],
                    cognome=datiPersonali["cognome"],
                    email=email_clean,
                    password=datiPersonali["password"],
                    cf=cf_clean,
                    documentoIdentita=datiPersonali.get("documentoIdentita", "N/D"),
                    liberatoriaPrivacy=datiPersonali.get("liberatoriaPrivacy", "N/D"),
                    qualifica=datiPersonali.get("qualifica", "N/D")
                )
            elif ruolo_upper == "AMMINISTRATORE":
                utente_obj = Amministratore(
                    id=nuovo_id,
                    nome=datiPersonali["nome"],
                    cognome=datiPersonali["cognome"],
                    email=email_clean,
                    password=datiPersonali["password"],
                    cf=cf_clean,
                    documentoIdentita=datiPersonali.get("documentoIdentita", "N/D"),
                    liberatoriaPrivacy=datiPersonali.get("liberatoriaPrivacy", "N/D")
                )
            else:
                raise DatiNonValidiError(f"Ruolo utente non riconosciuto: {ruolo_upper}")

            dati_da_salvare = utente_obj.to_dict()
            dati_da_salvare["ruolo"] = ruolo_upper
            dati_da_salvare["statoAccount"] = StatoAccount.ATTIVO.name

            self._storage.salva_record("utenti", str(nuovo_id), dati_da_salvare)
            return True

        except ValueError as ve:
            raise DatiNonValidiError(str(ve))
        except StorageErroreRete:
            raise
        except Exception as e:
            raise StorageErroreRete(f"Errore durante il salvataggio dei dati: {str(e)}")

    def modificaAccount(self, idUtente: int, nuoviDati: Dict[str, Any]) -> None:
        """Aggiorna i dati di un account esistente ri-passando dal Model per la validazione."""
        if not nuoviDati:
            raise DatiNonValidiError("Nessun dato fornito per l'aggiornamento.")

        id_utente_str = str(idUtente)
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            if id_utente_str not in utenti:
                raise DatiNonValidiError("Impossibile modificare: utente non trovato.")

            utente_esistente = utenti[id_utente_str]
            ruolo_attuale = utente_esistente.get("ruolo", "").upper()

            for chiave, valore in nuoviDati.items():
                if chiave not in ("id", "ruolo", "cf"):
                    if isinstance(valore, date):
                        valore = valore.isoformat()
                    utente_esistente[chiave] = valore

            if ruolo_attuale == "ATLETA":
                utente_validato = Atleta.from_dict(utente_esistente)
            elif ruolo_attuale == "ALLENATORE":
                utente_validato = Allenatore.from_dict(utente_esistente)
            elif ruolo_attuale == "AMMINISTRATORE":
                utente_validato = Amministratore.from_dict(utente_esistente)
            else:
                raise DatiNonValidiError("Ruolo utente compromesso nel database.")

            dati_finali = utente_validato.to_dict()
            dati_finali["ruolo"] = ruolo_attuale
            self._storage.salva_record("utenti", id_utente_str, dati_finali)

            if self.utente_corrente and self.utente_corrente.get("id") == idUtente:
                self.utente_corrente.update(nuoviDati)

        except ValueError as ve:
            raise DatiNonValidiError(f"I dati inseriti non superano la validazione di sicurezza: {str(ve)}")
        except AccountControllerError:
            raise
        except Exception as e:
            raise StorageErroreRete(f"Errore in fase di aggiornamento account: {str(e)}")

    def cambiaStatoAccount(self, idUtente: int, nuovoStato: str) -> None:
        """Forza la variazione dello stato operativo di un utente."""
        stati_ammessi = [StatoAccount.ATTIVO.name, StatoAccount.BLOCCATO.name, StatoAccount.SOSPESO.name]
        nuovo_stato_upper = nuovoStato.upper().strip()

        if nuovo_stato_upper not in stati_ammessi:
            raise DatiNonValidiError(f"Stato '{nuovoStato}' non riconosciuto dal sistema.")

        id_utente_str = str(idUtente)
        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            if id_utente_str not in utenti:
                raise DatiNonValidiError("Impossibile cambiare stato: utente non trovato.")

            utenti[id_utente_str]["statoAccount"] = nuovo_stato_upper
            self._storage.salva_record("utenti", id_utente_str, utenti[id_utente_str])

            if self.utente_corrente and self.utente_corrente.get("id") == idUtente:
                self.utente_corrente["statoAccount"] = nuovo_stato_upper

        except AccountControllerError:
            raise
        except Exception as e:
            raise StorageErroreRete(f"Errore fatale durante l'aggiornamento dello stato: {str(e)}")

    def eliminaAccount(self, idUtente: int) -> bool:
        """
        Elimina fisicamente un account dal sistema ed esegue una CASCADE DELETE
        per rimuovere tutti i dati orfani ad esso associati (pagamenti, eventi, notifiche).
        """
        id_utente_str = str(idUtente)
        try:
            # 1. Eliminazione Entity Principale (Utente)
            esito = self._storage.elimina_record("utenti", id_utente_str)
            if not esito:
                raise DatiNonValidiError(f"Impossibile eliminare: utente con ID {idUtente} non trovato.")

            # 2. Ripristino Integrità: Eliminazione Pagamenti (Rate) Associati
            pagamenti = self._storage.leggi_collezione("pagamenti") or {}
            rate_orfane = [
                pid for pid, p_data in pagamenti.items()
                if str(p_data.get("id_atleta", "")) == id_utente_str
            ]
            for pid in rate_orfane:
                self._storage.elimina_record("pagamenti", pid)

            # 3. Ripristino Integrità: Rimozione da Eventi (Convocazioni e Presenze)
            eventi = self._storage.leggi_collezione("eventi") or {}
            for eid, e_data in eventi.items():
                modificato = False

                # Rimozione dalla lista convocati
                if id_utente_str in e_data.get("convocati", []):
                    e_data["convocati"].remove(id_utente_str)
                    modificato = True

                # Rimozione dal dizionario presenze
                if "presenze" in e_data and id_utente_str in e_data["presenze"]:
                    del e_data["presenze"][id_utente_str]
                    modificato = True

                if modificato:
                    self._storage.salva_record("eventi", eid, e_data)

            # 4. Ripristino Integrità: Rimozione da Notifiche (Destinatari)
            for collezione_notifiche in ["notifiche_documenti", "notifiche_pagamenti"]:
                notifiche = self._storage.leggi_collezione(collezione_notifiche) or {}
                for nid, n_data in notifiche.items():
                    destinatari = n_data.get("destinatario", [])
                    # Gestiamo eventuali disallineamenti di tipo int/str
                    destinatari_str = [str(d) for d in destinatari]
                    if id_utente_str in destinatari_str:
                        destinatari = [d for d in destinatari if str(d) != id_utente_str]
                        n_data["destinatario"] = destinatari
                        self._storage.salva_record(collezione_notifiche, nid, n_data)

            # Se l'utente eliminato è quello attualmente loggato, lo scolleghiamo
            if self.utente_corrente and self.utente_corrente.get("id") == idUtente:
                self.effettuaLogout()

            return True

        except AccountControllerError:
            raise
        except Exception as e:
            raise StorageErroreRete(f"Errore durante l'eliminazione a cascata dell'account: {str(e)}")

    def recuperaCredenziali(self, email: str) -> None:
        """Verifica la presenza di un'email a sistema per eventuale reset."""
        email_clean = email.strip().lower()
        if not self._valida_email(email_clean):
            raise DatiNonValidiError("Formato email non valido.")

        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
        except Exception as e:
            raise StorageErroreRete(f"Errore di comunicazione col database: {str(e)}")

        email_trovata = any(dati.get("email", "").strip().lower() == email_clean for dati in utenti.values())
        if not email_trovata:
            raise DatiNonValidiError("Nessun account associato a questo indirizzo email.")