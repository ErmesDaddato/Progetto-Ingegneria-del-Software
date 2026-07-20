# file: tests/test_storage_manager.py
import pytest
import json
import threading
from pathlib import Path
from typing import Dict, Any

# Importiamo le classi dal modulo model (aggiusta il percorso se la tua root è diversa)
from model.storage import StorageManager, StorageError, DatabaseCorrottoError


# ==========================================
# SUITE DI TEST: StorageManager
# ==========================================

def test_tc01_inizializzazione_file_mancante(tmp_path: Path) -> None:
    """
    TC01 - Inizializzazione con File Mancante.
    Verifica che, se il file JSON non esiste, lo StorageManager lo crei 
    inizializzandolo con una struttura valida, senza crashare.
    """
    # Arrange: Definiamo un percorso per un file che non esiste ancora
    db_path: Path = tmp_path / "missing_db.json"

    # Act: Inizializziamo il manager
    manager = StorageManager(file_path=str(db_path))

    # Assert: Il file deve essere stato creato e deve contenere JSON valido
    assert db_path.exists(), "Il file JSON di default non è stato creato."

    with open(db_path, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    # Verifichiamo che il file sia un dizionario (struttura base attesa)
    assert isinstance(data, dict), "La struttura inizializzata non è un dizionario JSON valido."


def test_tc02_inizializzazione_file_corrotto(tmp_path: Path) -> None:
    """
    TC02 - Inizializzazione con File Corrotto.
    Verifica che lo StorageManager gestisca correttamente un JSON malformato
    (sollevando DatabaseCorrottoError o isolando il file e ricreandolo, secondo la logica di _initialize_store).
    """
    # Arrange: Creiamo un file con testo che non è JSON valido
    db_path: Path = tmp_path / "corrupt_db.json"
    db_path.write_text("NOT_A_VALID_JSON_STRING", encoding="utf-8")

    # Act & Assert
    # Dato che la docstring indica "isola il file se corrotto", ci aspettiamo 
    # che l'inizializzazione non crashi, MA se l'eccezione viene comunque lanciata, 
    # questo blocco cattura il comportamento. Adattiamo il test alla gestione robusta.
    try:
        manager = StorageManager(file_path=str(db_path))

        # Se non solleva eccezione (isola il file), verifichiamo che il file attivo sia ora un JSON valido
        with open(db_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict), "Il file non è stato ripristinato a una struttura JSON valida."

    except DatabaseCorrottoError:
        # Se il design prevede che l'app si fermi in caso di corruzione all'avvio, 
        # confermiamo che venga sollevata l'eccezione corretta e non un banale json.JSONDecodeError
        assert True


def test_tc03_scrittura_e_lettura_corretta(tmp_path: Path) -> None:
    """
    TC03 - Scrittura e Lettura Corretta (Happy Path).
    Verifica che il salvataggio di un nuovo record aggiorni correttamente la 
    struttura JSON e persista i tipi di dati attesi.
    """
    # Arrange
    db_path: Path = tmp_path / "happy_path_db.json"
    manager = StorageManager(file_path=str(db_path))

    nome_collezione: str = "atleti"
    id_record: int = 101  # Usiamo un int per verificare che venga forzato a stringa come da codice
    record_data: Dict[str, Any] = {
        "nome": "Mario",
        "cognome": "Rossi",
        "ruolo": "Schiacciatore",
        "attivo": True
    }

    # Act
    manager.salva_record(nome_collezione, id_record, record_data)

    # Assert
    # Leggiamo il file crudo aggirando il manager per assicurarci della persistenza fisica
    with open(db_path, "r", encoding="utf-8") as f:
        file_data: Dict[str, Any] = json.load(f)

    assert nome_collezione in file_data, f"La collezione '{nome_collezione}' non è stata creata."
    assert str(id_record) in file_data[nome_collezione], "L'ID del record non è stato salvato o convertito in stringa."

    dati_salvati = file_data[nome_collezione][str(id_record)]
    assert dati_salvati["nome"] == "Mario", "Incongruenza nel dato salvato."
    assert dati_salvati["attivo"] is True, "Il tipo booleano non è stato mantenuto nel JSON."


def test_tc04_gestione_caratteri_speciali_e_utf8(tmp_path: Path) -> None:
    """
    TC04 - Gestione Caratteri Speciali e UTF-8.
    Verifica che lo StorageManager scriva e legga senza corrompere stringhe con accenti o emoji.
    """
    # Arrange
    db_path: Path = tmp_path / "utf8_db.json"
    manager = StorageManager(file_path=str(db_path))

    collezione: str = "allenatori"
    id_record: str = "AL-01"
    record_dati: Dict[str, Any] = {
        "nome": "René",
        "cognome": "Niccolò",
        "note": "🏀 Specialista dell'attacco 🏐"
    }

    # Act
    manager.salva_record(collezione, id_record, record_dati)

    # Assert
    with open(db_path, "r", encoding="utf-8") as f:
        file_data: Dict[str, Any] = json.load(f)

    dati_salvati = file_data[collezione][id_record]
    assert dati_salvati["nome"] == "René", "Carattere accentato 'é' corrotto."
    assert dati_salvati["cognome"] == "Niccolò", "Carattere accentato 'ò' corrotto."
    assert dati_salvati["note"] == "🏀 Specialista dell'attacco 🏐", "Emoji o caratteri speciali corrotti."