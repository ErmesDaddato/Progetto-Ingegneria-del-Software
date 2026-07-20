# file: controller/payment_controller.py
from datetime import date, timedelta
from typing import TYPE_CHECKING, Dict, Any, List

# Importazione rigorosa dei Model per la Business Logic
from model.utente import StatoAccount
from model.amministrazione import (
    Rata,
    GenerazioneRata,
    StatoPagamento,
    NotifichePagamenti,
    CanaleComunicazione
)

if TYPE_CHECKING:
    from model.storage import StorageManager

# ==========================================
# ECCEZIONI PERSONALIZZATE DEL CONTROLLER
# ==========================================
class PaymentControllerError(Exception):
    """Eccezione base per il modulo pagamenti."""
    pass

class PagamentoNonTrovatoError(PaymentControllerError):
    """Sollevata quando si cerca di incassare una rata inesistente."""
    pass

class ValidazionePagamentoFallitaError(PaymentControllerError):
    """Sollevata per errori di input o logici (es. rata già pagata)."""
    pass

class StorageIOPermissionError(PaymentControllerError):
    """Sollevata per incapsulare errori del database o problemi di I/O."""
    pass

# ==========================================
# CLASSE CONTROLLER
# ==========================================
class PaymentController:
    """
    Gestisce la logica di business dei pagamenti.
    Genera piani rateali avvalendosi del Model, registra gli incassi,
    verifica le morosità e genera le Notifiche di Sistema (RF15 - RF21).
    """
    def __init__(self, storage_manager: 'StorageManager'):
        self._storage = storage_manager

    # ------------------------------------------
    # METODI DI SUPPORTO (PRIVATI)
    # ------------------------------------------
    def _genera_id_rata(self, pagamenti: Dict[str, Any]) -> str:
        """Genera un ID incrementale per le rate (es. RAT_0001)."""
        if not pagamenti:
            return "RAT_0001"
        id_numerici = []
        for pid in pagamenti.keys():
            if pid.startswith("RAT_"):
                try:
                    id_numerici.append(int(pid.split("_")[1]))
                except ValueError:
                    continue
        nuovo_numero = max(id_numerici) + 1 if id_numerici else 1
        return f"RAT_{nuovo_numero:04d}"

    def _genera_id_notifica(self, notifiche: Dict[str, Any]) -> str:
        """Genera un ID incrementale univoco per le notifiche contabili."""
        if not notifiche:
            return "NOTP_0001"
        id_numerici = []
        for nid in notifiche.keys():
            if nid.startswith("NOTP_"):
                try:
                    id_numerici.append(int(nid.split("_")[1]))
                except ValueError:
                    continue
        nuovo_numero = max(id_numerici) + 1 if id_numerici else 1
        return f"NOTP_{nuovo_numero:04d}"

    # ------------------------------------------
    # METODI DI LETTURA (PER LA VIEW)
    # ------------------------------------------
    def get_tutti_pagamenti(self) -> List[Dict[str, Any]]:
        """
        Recupera la lista di tutti i pagamenti formattata in sola lettura per la View.
        """
        try:
            pagamenti = self._storage.leggi_collezione("pagamenti") or {}
            lista_pagamenti = []
            for pid, dati in pagamenti.items():
                p = dati.copy()
                p["id_rata"] = pid
                lista_pagamenti.append(p)
            return lista_pagamenti
        except Exception as e:
            raise StorageIOPermissionError(f"Errore nel recupero dei pagamenti: {str(e)}")

    # ------------------------------------------
    # LOGICA DI BUSINESS (PUBBLICI)
    # ------------------------------------------
    def generaPianoStagionale(self, idAtleta: str) -> List[Dict[str, Any]]:
        """
        RF17, RF19: Istanzia un service GenerazioneRata dal Model,
        calcola il tariffario e genera 3 quote stagionali.
        """
        id_atleta_str = str(idAtleta).strip()
        if not id_atleta_str:
            raise ValidazionePagamentoFallitaError("L'ID Atleta fornito è mancante o nullo.")

        try:
            utenti = self._storage.leggi_collezione("utenti") or {}
            if id_atleta_str not in utenti:
                raise ValidazionePagamentoFallitaError(f"Atleta con ID {id_atleta_str} non trovato a sistema.")

            pagamenti = self._storage.leggi_collezione("pagamenti") or {}
            oggi = date.today()
            nuove_rate = []

            # Iniezione della Business Logic pura dal Model
            generatore = GenerazioneRata(
                tariffarioBase=150.00,
                maggiorazioneCampionato=0.0,
                idAtleta=int(id_atleta_str)
            )

            for i in range(3):
                scadenza = oggi + timedelta(days=30 * (i+1))
                nuovo_id_str = self._genera_id_rata(pagamenti)
                # Estraiamo l'intero per l'entità di dominio
                id_rata_int = int(nuovo_id_str.split("_")[1])

                # Creazione strutturale attraverso la factory del Model
                rata_obj = generatore.emettiRata(
                    id_rata=id_rata_int,
                    data_emissione=oggi,
                    data_scadenza=scadenza
                )

                # Serializzazione e retrocompatibilità per i dizionari JSON
                rata_dict = rata_obj.to_dict()
                rata_dict["id_rata"] = nuovo_id_str
                rata_dict["id_atleta"] = rata_obj.idAtleta
                rata_dict["data_emissione"] = rata_obj.dataEmissione.isoformat()
                rata_dict["data_scadenza"] = rata_obj.dataScadenza.isoformat()
                rata_dict["stato"] = "PENDENTE"

                pagamenti[nuovo_id_str] = rata_dict
                nuove_rate.append(rata_dict)

            # Persistenza dati iterativa
            for rata in nuove_rate:
                self._storage.salva_record("pagamenti", rata["id_rata"], rata)

            return nuove_rate

        except ValueError as ve:
            raise ValidazionePagamentoFallitaError(f"Parametri tariffari non validi: {str(ve)}")
        except PaymentControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Errore durante la generazione del piano stagionale: {str(e)}")

    def registraIncassoRata(self, idRata: str) -> bool:
        """
        RF15: Registra il pagamento di una rata. Se l'atleta era moroso, sblocca l'account.
        """
        id_rata_str = str(idRata).strip()
        if not id_rata_str:
            raise ValidazionePagamentoFallitaError("L'ID della rata non può essere vuoto.")

        try:
            pagamenti = self._storage.leggi_collezione("pagamenti") or {}
            if id_rata_str not in pagamenti:
                raise PagamentoNonTrovatoError(f"Rata {id_rata_str} inesistente nel database.")

            rata = pagamenti[id_rata_str]
            if rata.get("stato") == "PAGATA":
                raise ValidazionePagamentoFallitaError(f"La rata {id_rata_str} risulta già regolarmente saldata.")

            rata["stato"] = "PAGATA"
            rata["statoPagamento"] = StatoPagamento.PAGATO.value
            rata["data_pagamento"] = date.today().isoformat()

            self._storage.salva_record("pagamenti", id_rata_str, rata)

            # Sblocco account automatico in caso di regolarizzazione morosità
            id_atleta_str = str(rata.get("id_atleta", ""))
            if id_atleta_str:
                utenti = self._storage.leggi_collezione("utenti") or {}
                if id_atleta_str in utenti:
                    utente = utenti[id_atleta_str]
                    if utente.get("statoAccount") == StatoAccount.BLOCCATO.name:
                        utente["statoAccount"] = StatoAccount.ATTIVO.name
                        self._storage.salva_record("utenti", id_atleta_str, utente)

            return True

        except PaymentControllerError:
            raise
        except Exception as e:
            raise StorageIOPermissionError(f"Impossibile registrare l'incasso: {str(e)}")

    def avviaVerificaScadenzePagamenti(self) -> bool:
        """
        RF16, RF18: Job Batch. Controlla le rate scadute.
        Blocca automaticamente gli utenti morosi e istanzia NotifichePagamenti.
        """
        try:
            pagamenti = self._storage.leggi_collezione("pagamenti") or {}
            utenti = self._storage.leggi_collezione("utenti") or {}
            notifiche = self._storage.leggi_collezione("notifiche_pagamenti") or {}
        except Exception as e:
            raise StorageIOPermissionError(f"Errore di I/O nel recupero dati per la verifica batch: {str(e)}")

        oggi = date.today()
        modifiche = False

        for id_rata_str, rata_dict in pagamenti.items():
            if rata_dict.get("stato", "") == "PENDENTE" or rata_dict.get("statoPagamento") == StatoPagamento.DA_PAGARE.value:
                scadenza_str = rata_dict.get("data_scadenza")
                if scadenza_str:
                    try:
                        scadenza = date.fromisoformat(str(scadenza_str))
                    except (ValueError, TypeError):
                        continue

                    if scadenza < oggi:
                        # 1. Aggiorna lo stato contabile
                        rata_dict["stato"] = "SCADUTA"
                        rata_dict["statoPagamento"] = StatoPagamento.SCADUTO.value
                        modifiche = True

                        id_atleta_str = str(rata_dict.get("id_atleta", "0"))
                        id_atleta_int = int(id_atleta_str) if id_atleta_str.isdigit() else 0
                        id_rata_int = int(id_rata_str.replace("RAT_", "")) if "RAT_" in id_rata_str else 0

                        # 2. Genera l'entità di dominio NotifichePagamenti (RF18)
                        rata_obj = Rata(
                            idRata=id_rata_int,
                            idAtleta=id_atleta_int,
                            dataEmissione=date.fromisoformat(rata_dict.get("data_emissione", oggi.isoformat())),
                            dataScadenza=scadenza,
                            importo=float(rata_dict.get("importo", 0.0)),
                            statoPagamento=StatoPagamento.SCADUTO
                        )

                        notifica = NotifichePagamenti(canaleUtilizzato=CanaleComunicazione.MAIL)
                        notifica.inviaAvvisoRataScaduta(rata=rata_obj, id_atleta=id_atleta_int)

                        id_notifica = self._genera_id_notifica(notifiche)
                        notifiche[id_notifica] = notifica.to_dict()

                        try:
                            self._storage.salva_record("pagamenti", id_rata_str, rata_dict)
                            self._storage.salva_record("notifiche_pagamenti", id_notifica, notifica.to_dict())
                        except Exception as e:
                            raise StorageIOPermissionError(f"Impossibile salvare i log morosità per {id_rata_str}: {str(e)}")

                        # 3. Blocco Account Atleta (RF16)
                        if id_atleta_str in utenti:
                            dati_utente = utenti[id_atleta_str]
                            if dati_utente.get("statoAccount") != StatoAccount.BLOCCATO.name:
                                dati_utente["statoAccount"] = StatoAccount.BLOCCATO.name
                                try:
                                    self._storage.salva_record("utenti", id_atleta_str, dati_utente)
                                except Exception as e:
                                    raise StorageIOPermissionError(f"Impossibile bloccare l'utente {id_atleta_str}: {str(e)}")

        return modifiche