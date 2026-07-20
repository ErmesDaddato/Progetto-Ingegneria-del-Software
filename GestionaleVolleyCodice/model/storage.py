# file: model/storage.py
import json
import os
import threading
from typing import Dict, Optional, Any

# ==========================================
# ECCEZIONI PERSONALIZZATE DELLO STORAGE
# ==========================================
class StorageError(Exception):
    """Classe base per tutti gli errori del livello di persistenza."""
    pass

class DatabaseCorrottoError(StorageError):
    """Sollevata specificamente quando il file JSON esiste ma è strutturalmente corrotto."""
    pass

# ==========================================
# CLASSE STORAGE MANAGER
# ==========================================
class StorageManager:
    """
    Data Access Layer centralizzato per la gestione del file database.json.
    Funge da Document Store generico con isolamento dei thread tramite Lock.
    """
    def __init__(self, file_path: str = "database.json"):
        """
        Inizializza il manager dello storage impostando il percorso del database.

        Args:
            file_path: Il percorso del file di persistenza JSON.
        """
        self.file_path: str = file_path
        self._lock: threading.Lock = threading.Lock()
        self._initialize_store()

    def _initialize_store(self) -> None:
        """Inizializza la struttura del database se assente o isola il file se corrotto."""
        # FIX: Schema allineato con l'UML e copertura totale notifiche (RF26/RF27)
        default_schema: Dict[str, Dict[str, Any]] = {
            "utenti": {},
            "notifiche_pagamenti": {},
            "notifiche_documenti": {},
            "notifiche_sportive": {}, # Aggiunto schema Notifiche Sportive
            "eventi": {},
            "pagamenti": {}
        }

        with self._lock:
            if not os.path.exists(self.file_path):
                try:
                    self._write_file(default_schema)
                except Exception as e:
                    raise StorageError(f"Impossibile creare il database iniziale vuoto: {str(e)}")
            else:
                try:
                    self._read_file()
                except DatabaseCorrottoError as dce:
                    # Se il file è corrotto, per evitare sovrascritture distruttive dei dati esistenti,
                    # creiamo un file di backup temporaneo prima di rigenerare lo schema pulito.
                    try:
                        if os.path.getsize(self.file_path) > 0:
                            backup_path = f"{self.file_path}.corrupted.bak"
                            if os.path.exists(backup_path):
                                os.remove(backup_path)
                            os.rename(self.file_path, backup_path)
                        self._write_file(default_schema)
                        # Rilanciamo l'eccezione per notificare la View dell'avvenuto ripristino da backup
                        raise DatabaseCorrottoError(
                            f"Database corrotto rilevato e isolato in '{backup_path}'. "
                            f"È stato generato uno schema vuoto di emergenza. Dettaglio: {str(dce)}"
                        )
                    except (IOError, OSError) as e:
                        if isinstance(e, DatabaseCorrottoError):
                            raise
                        raise StorageError(f"Errore fatale durante l'isolamento del database corrotto: {str(e)}")

    def _read_file(self) -> Dict[str, Any]:
        """
        Esegue la lettura fisica del file JSON dal disco.

        Raises:
            DatabaseCorrottoError: Se il file non è un JSON valido (Decodifica fallita).
            StorageError: Per errori di permessi o I/O generici.
        """
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise DatabaseCorrottoError(f"File JSON malformato o corrotto: {str(e)}")
        except PermissionError:
            raise StorageError(f"Permessi di sistema insufficienti per leggere il file '{self.file_path}'.")
        except Exception as e:
            raise StorageError(f"Errore imprevisto di I/O durante la lettura: {str(e)}")

    def _write_file(self, data: Dict[str, Any]) -> None:
        """Esegue la scrittura fisica del dizionario dati sul file JSON."""
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
        except (IOError, OSError) as e:
            raise StorageError(f"Impossibile completare la scrittura sul file di storage: {str(e)}")
        except Exception as e:
            raise StorageError(f"Errore di serializzazione imprevisto durante il salvataggio: {str(e)}")

    # ==========================================
    # METODI CRUD PURI (THREAD-SAFE)
    # ==========================================
    def leggi_collezione(self, nome_collezione: str) -> Dict[str, Any]:
        """Recupera un'intera collezione (es. 'utenti', 'eventi') dallo storage."""
        with self._lock:
            try:
                data = self._read_file()
                return data.get(nome_collezione, {})
            except StorageError:
                raise
            except Exception as e:
                raise StorageError(f"Impossibile leggere la collezione '{nome_collezione}': {str(e)}")

    def salva_record(self, nome_collezione: str, id_record: Any, record_data: Dict[str, Any]) -> None:
        """Inserisce o aggiorna un record specifico dentro una collezione."""
        with self._lock:
            try:
                data = self._read_file()
                if nome_collezione not in data:
                    data[nome_collezione] = {}

                # Forziamo la chiave a stringa per garantire la coerenza dell'albero JSON
                data[nome_collezione][str(id_record)] = record_data
                self._write_file(data)
            except StorageError:
                raise
            except Exception as e:
                raise StorageError(f"Errore nel salvataggio del record '{id_record}' in '{nome_collezione}': {str(e)}")

    def elimina_record(self, nome_collezione: str, id_record: Any) -> bool:
        """Rimuove in modo permanente un record da una collezione."""
        with self._lock:
            try:
                data = self._read_file()
                id_str = str(id_record)

                if nome_collezione in data and id_str in data[nome_collezione]:
                    del data[nome_collezione][id_str]
                    self._write_file(data)
                    return True
                return False
            except StorageError:
                raise
            except Exception as e:
                raise StorageError(f"Impossibile completare l'eliminazione del record '{id_record}': {str(e)}")