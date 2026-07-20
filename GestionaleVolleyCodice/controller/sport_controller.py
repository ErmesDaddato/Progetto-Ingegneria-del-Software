# file: controller/sport_controller.py
from datetime import datetime
from typing import TYPE_CHECKING, Dict, Any, List

# Importazione dal Model per la corretta gestione delle Business Logic
from model.sport import NotificaSportiva
from model.amministrazione import CanaleComunicazione

if TYPE_CHECKING:
    from model.storage import StorageManager


# ==========================================
# ECCEZIONI PERSONALIZZATE
# ==========================================

class SportControllerError(Exception):
    pass

class EventoSportivoError(SportControllerError):
    pass

class ValidazioneEventoFallitaError(SportControllerError):
    pass

class EventoNonTrovatoError(SportControllerError):
    pass

class StorageIOPermissionError(SportControllerError):
    pass


# ==========================================
# CLASSE CONTROLLER
# ==========================================

class SportController:
    """
    Gestisce la logica di business relativa agli eventi sportivi.
    Si occupa di programmazione, convocazioni, rilevamento presenze e invio notifiche sportive.
    """

    def __init__(self, storage_manager: 'StorageManager'):
        self._storage = storage_manager

    # ------------------------------------------
    # METODI DI SUPPORTO
    # ------------------------------------------

    def _genera_id_evento(self, eventi: Dict[str, Any]) -> str:
        if not eventi:
            return "EV_0001"
        id_numerici = []
        for eid in eventi.keys():
            if eid.startswith("EV_"):
                try:
                    id_numerici.append(int(eid.split("_")[1]))
                except ValueError:
                    continue
        nuovo_numero = max(id_numerici) + 1 if id_numerici else 1
        return f"EV_{nuovo_numero:04d}"

    def _genera_id_notifica(self, notifiche: Dict[str, Any]) -> str:
        """Genera un ID univoco per le notifiche sportive (es. NOTS_0001)."""
        if not notifiche:
            return "NOTS_0001"
        id_numerici = []
        for nid in notifiche.keys():
            if nid.startswith("NOTS_"):
                try:
                    id_numerici.append(int(nid.split("_")[1]))
                except ValueError:
                    continue
        nuovo_numero = max(id_numerici) + 1 if id_numerici else 1
        return f"NOTS_{nuovo_numero:04d}"

    def _valida_data(self, data_str: str) -> str:
        try:
            dt = datetime.strptime(data_str.strip(), "%Y-%m-%d")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            raise ValidazioneEventoFallitaError("La data deve essere nel formato YYYY-MM-DD.")

    # ------------------------------------------
    # METODI DI LETTURA (PER LA VIEW)
    # ------------------------------------------

    def get_tutti_eventi(self) -> List[Dict[str, Any]]:
        """Recupera la lista di tutti gli eventi sportivi in calendario."""
        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            lista_eventi = []
            for eid, dati in eventi.items():
                dati_ev = dati.copy()
                dati_ev["id"] = eid
                lista_eventi.append(dati_ev)
            return lista_eventi
        except Exception as e:
            raise StorageIOPermissionError(f"Errore nel recupero degli eventi: {str(e)}")

    def get_atleti_convocati(self, id_evento: str) -> List[Dict[str, Any]]:
        """
        Recupera gli atleti (con id, nome e cognome) che sono stati convocati
        per uno specifico evento, incrociando i dati con la collezione utenti.
        """
        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            if id_evento not in eventi:
                raise EventoNonTrovatoError(f"L'evento {id_evento} non è presente a sistema.")

            lista_id_convocati = eventi[id_evento].get("convocati", [])
            utenti = self._storage.leggi_collezione("utenti") or {}

            atleti_dettaglio = []
            for uid in lista_id_convocati:
                uid_str = str(uid)
                if uid_str in utenti:
                    dati_atleta = utenti[uid_str]
                    atleti_dettaglio.append({
                        "id": int(uid_str),
                        "nome": dati_atleta.get("nome", ""),
                        "cognome": dati_atleta.get("cognome", "")
                    })
            return atleti_dettaglio
        except SportControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Impossibile recuperare i convocati: {str(e)}")

    # ------------------------------------------
    # LOGICA DI BUSINESS (PUBBLICI)
    # ------------------------------------------

    def creaCalendarioEventi(self, datiEvento: Dict[str, Any]) -> str:
        campi_richiesti = ["tipo", "data", "luogo"]
        for c in campi_richiesti:
            if c not in datiEvento or not str(datiEvento[c]).strip():
                raise ValidazioneEventoFallitaError(f"Il campo '{c}' è obbligatorio.")

        datiEvento["data"] = self._valida_data(datiEvento["data"])
        datiEvento["convocati"] = []
        datiEvento["presenze"] = {}

        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            nuovo_id = self._genera_id_evento(eventi)
            self._storage.salva_record("eventi", nuovo_id, datiEvento)
            return nuovo_id
        except Exception as e:
            raise StorageIOPermissionError(f"Errore durante il salvataggio dell'evento: {str(e)}")

    def annullaSessioneSportiva(self, idEvento: str) -> bool:
        """Annulla un evento e notifica automaticamente gli atleti che erano stati convocati (RF26)."""
        id_ev = str(idEvento).strip()
        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            if id_ev not in eventi:
                raise EventoNonTrovatoError(f"Impossibile annullare: Evento {id_ev} non trovato.")

            # Estraiamo i convocati per avvisarli dell'annullamento
            atleti_da_avvisare = eventi[id_ev].get("convocati", [])

            esito = self._storage.elimina_record("eventi", id_ev)
            if not esito:
                raise EventoNonTrovatoError(f"Errore imprevisto durante l'eliminazione dell'Evento {id_ev}.")

            # Generazione ed invio notifiche di variazione/annullamento (RF26)
            if atleti_da_avvisare:
                notifiche_sportive = self._storage.leggi_collezione("notifiche_sportive") or {}
                for uid in atleti_da_avvisare:
                    notifica = NotificaSportiva(canaleUtilizzato=CanaleComunicazione.MAIL)
                    notifica.inviaNotificaVariazioneEvento("L'evento è stato ufficialmente ANNULLATO.", id_ev, int(uid))
                    id_notifica = self._genera_id_notifica(notifiche_sportive)
                    notifiche_sportive[id_notifica] = notifica.to_dict()
                    self._storage.salva_record("notifiche_sportive", id_notifica, notifica.to_dict())

            return True
        except SportControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Errore fatale in fase di eliminazione evento: {str(e)}")

    def gestisciConvocazioniGara(self, idEvento: str, listaAtleti: List[Any]) -> bool:
        """Aggiorna le convocazioni e notifica automaticamente i giocatori selezionati (RF27)."""
        if not isinstance(listaAtleti, list):
            raise ValidazioneEventoFallitaError("La lista degli atleti deve essere una lista valida.")

        id_ev = str(idEvento).strip()
        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            if id_ev not in eventi:
                raise EventoNonTrovatoError(f"Evento {id_ev} inesistente.")

            utenti = self._storage.leggi_collezione("utenti") or {}
            lista_pulita = []

            # Validazione rigorosa dello stato operativo per ogni atleta selezionato
            for a in listaAtleti:
                uid_str = str(a).strip()
                if not uid_str:
                    continue

                if uid_str not in utenti:
                    raise ValidazioneEventoFallitaError(f"Impossibile convocare: l'atleta con ID {uid_str} non esiste a sistema.")

                stato_account = utenti[uid_str].get("statoAccount", "ATTIVO").upper()
                if stato_account in ["BLOCCATO", "SOSPESO"]:
                    raise ValidazioneEventoFallitaError(f"Impossibile convocare l'atleta {uid_str}: l'account risulta {stato_account}.")

                lista_pulita.append(uid_str)

            eventi[id_ev]["convocati"] = lista_pulita
            self._storage.salva_record("eventi", id_ev, eventi[id_ev])

            # Generazione ed invio notifiche di convocazione (RF27)
            if lista_pulita:
                notifiche_sportive = self._storage.leggi_collezione("notifiche_sportive") or {}
                for uid in lista_pulita:
                    notifica = NotificaSportiva(canaleUtilizzato=CanaleComunicazione.MAIL)
                    notifica.inviaNotificaConvocazione(id_ev, int(uid))
                    id_notifica = self._genera_id_notifica(notifiche_sportive)
                    notifiche_sportive[id_notifica] = notifica.to_dict()
                    self._storage.salva_record("notifiche_sportive", id_notifica, notifica.to_dict())

            return True

        except SportControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Impossibile salvare le convocazioni: {str(e)}")

    def salvaPresenze(self, idEvento: str, idUtente: str, statoPresenza: str) -> bool:
        stati_ammessi = ["Presente", "Assente"]
        if statoPresenza not in stati_ammessi:
            raise ValidazioneEventoFallitaError(f"Stato presenza non valido: {statoPresenza}")

        id_ev = str(idEvento).strip()
        id_ut = str(idUtente).strip()

        try:
            eventi = self._storage.leggi_collezione("eventi") or {}
            if id_ev not in eventi:
                raise EventoNonTrovatoError(f"Evento {id_ev} inesistente.")

            evento = eventi[id_ev]
            if "presenze" not in evento or not isinstance(evento["presenze"], dict):
                evento["presenze"] = {}

            evento["presenze"][id_ut] = statoPresenza
            self._storage.salva_record("eventi", id_ev, evento)
            return True
        except SportControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Errore di sistema nel salvare la presenza: {str(e)}")