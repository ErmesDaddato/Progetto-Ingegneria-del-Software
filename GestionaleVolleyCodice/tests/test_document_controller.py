# file: tests/test_document_controller.py
import pytest
from datetime import date, timedelta
from typing import Dict, Any
from unittest.mock import MagicMock
from pytest_mock import MockerFixture

# Importiamo la classe e le eccezioni dal controller
from controller.document_controller import (
    DocumentController,
    ValidazioneDocumentoFallitaError,
    DocumentoNonTrovatoError
)
# Assumiamo che StorageManager sia importabile (usato per il type hinting del mock)
from model.storage import StorageManager
# Importiamo gli Enum utilizzati nel Model per le asserzioni
from model.amministrazione import StatoCertificato
from model.utente import StatoAccount


# ==========================================
# IN QUESTA FASE CONFIGURAIAMO LA SIMULAZIONE PER IL TEST
# ==========================================

@pytest.fixture
def mock_storage(mocker: MockerFixture) -> MagicMock:
    """
    Crea un oggetto simuato (mock) totale dello StorageManager per garantire l'isolamento assoluto dal DB JSON.
    """
    return mocker.MagicMock(spec=StorageManager)


@pytest.fixture
def document_controller(mock_storage: MagicMock, mocker: MockerFixture) -> DocumentController:
    """
    Inizializza il DocumentController iniettando lo StorageManager mockato.
    Inoltre, blocchiamo le operazioni di I/O reali sul File System.
    """
    controller = DocumentController(storage_manager=mock_storage)

    # Patch del metodo privato di I/O per evitare interazioni col file system reale durante i test
    # Restituisce un percorso simulato
    mocker.patch.object(
        controller,
        '_copia_file_locale',
        return_value="storage/docs/certificati/mocked_file_123.pdf"
    )
    return controller


# ==========================================
# SUITE DI TEST: DocumentController
# ==========================================

def test_tc01_carica_certificato_valido(
        document_controller: DocumentController,
        mock_storage: MagicMock
) -> None:
    """
    TC01 (RF08) - Validazione Certificato Valido.
    Verifica che un certificato corretto venga validato e salvato 
    in stato 'ATTESA', aggiornando lo storage.
    """
    # Arrange
    id_utente: int = 1
    id_utente_str: str = str(id_utente)
    oggi = date.today()
    data_emissione: str = oggi.isoformat()
    data_scadenza: str = (oggi + timedelta(days=365)).isoformat()

    # Mockiamo lo storage per restituire un utente esistente
    dati_utente: Dict[str, Any] = {"nome": "Mario", "cognome": "Rossi"}
    mock_storage.leggi_collezione.return_value = {id_utente_str: dati_utente}

    # Act
    risultato = document_controller.caricaCertificato(
        idUtente=id_utente,
        file_path="/fake/path/cert.pdf",
        dataEmissione=data_emissione,
        dataScadenza=data_scadenza
    )

    # Verifica (Assert)
    assert risultato["statoCertificato"] == StatoCertificato.ATTESA.name, "Il certificato non è in stato ATTESA."
    assert risultato[
               "file"] == "storage/docs/certificati/mocked_file_123.pdf", "Il path restituito non è quello atteso."

    # Verifichiamo il salvataggio sul DB
    mock_storage.salva_record.assert_called_once()
    args, _ = mock_storage.salva_record.call_args
    collezione, record_id, record_data = args

    assert collezione == "utenti"
    assert record_id == id_utente_str
    assert "certificatoMedico" in record_data


def test_tc02_scadenze_certificati_blocco_automatico(
        document_controller: DocumentController,
        mock_storage: MagicMock
) -> None:
    """
    TC02 (RF09) - Certificato Scaduto e Blocco Automatico.
    Eseguendo il job di verifica scadenze, un certificato con data passata
    deve portare l'account in stato SOSPESO e il certificato in RIFIUTATO.
    """
    # Arrange
    id_utente_str = "2"
    ieri = (date.today() - timedelta(days=1)).isoformat()

    mock_utenti = {
        id_utente_str: {
            "statoAccount": StatoAccount.ATTIVO.name,
            "certificatoMedico": {
                "statoCertificato": StatoCertificato.VALIDATO.name,
                "dataScadenza": ieri
            }
        }
    }

    # Configuriamo il mock per restituire l'utente in scadenza e nessuna notifica pregressa
    mock_storage.leggi_collezione.side_effect = [mock_utenti, {}]

    # Act
    aggiornamenti = document_controller.avviaVerificaScadenzeCertificati()

    # Assert
    assert aggiornamenti is True, "Il controller non ha rilevato certificati scaduti."

    # Verifichiamo il blocco rigoroso dell'utente
    chiamate_salvataggio = mock_storage.salva_record.call_args_list

    # Il primo salvataggio atteso è l'aggiornamento dell'utente
    args_utente, _ = chiamate_salvataggio[0]
    _, u_id, u_data = args_utente

    assert u_id == id_utente_str
    assert u_data["statoAccount"] == StatoAccount.SOSPESO.name, "L'account non è stato sospeso."
    assert u_data["certificatoMedico"]["statoCertificato"] == StatoCertificato.RIFIUTATO.name


def test_tc03_gestione_errori_caricamento(
        document_controller: DocumentController,
        mock_storage: MagicMock
) -> None:
    """
    TC04 (RF11/RF12/RF13) - Gestione Errori di Caricamento.
    Verifica che input non validi (file path vuoto, data incongruente, utente inesistente)
    sollevino le eccezioni custom appropriate previste dal Controller.
    """
    # Arrange
    id_utente: int = 1
    oggi = date.today().isoformat()
    ieri = (date.today() - timedelta(days=1)).isoformat()

    # Act & Assert 1: File path vuoto
    with pytest.raises(ValidazioneDocumentoFallitaError, match="percorso del file .* vuoto"):
        document_controller.caricaCertificato(id_utente, "   ", oggi, oggi)

    # Act & Assert 2: Scadenza antecedente all'emissione
    with pytest.raises(ValueError, match="antecedente alla data di emissione"):
        document_controller.caricaCertificato(id_utente, "/path.pdf", oggi, ieri)

    # Act & Assert 3: Utente non trovato nel database
    mock_storage.leggi_collezione.return_value = {}  # DB vuoto
    with pytest.raises(DocumentoNonTrovatoError, match="inesistente"):
        document_controller.caricaCertificato(id_utente, "/path.pdf", ieri, oggi)


def test_tc04_modifica_manuale_blocco_certificato(
        document_controller: DocumentController,
        mock_storage: MagicMock
) -> None:
    """
    TC05 (RF14) - Modifica Manuale (Approvazione/Rifiuto).
    Verifica che il rifiuto manuale del certificato modifichi lo stato
    del documento e forzi lo stato dell'account in SOSPESO, generando notifica.
    """
    # Arrange
    id_utente: int = 3
    id_utente_str: str = str(id_utente)

    mock_utenti = {
        id_utente_str: {
            "statoAccount": StatoAccount.ATTIVO.name,
            "certificatoMedico": {
                "statoCertificato": StatoCertificato.ATTESA.name,
                "dataScadenza": "2099-12-31"
            }
        }
    }

    # Restituiamo mock_utenti al primo leggi_collezione("utenti") e dict vuoto per le notifiche
    mock_storage.leggi_collezione.side_effect = [mock_utenti, {}]

    # Act: Forziamo il rifiuto manuale
    document_controller.gestisciApprovazioneCertificato(
        idUtente=id_utente,
        statoCertificato=StatoCertificato.RIFIUTATO.name
    )

    # Assert
    # Devono esserci 2 chiamate di salvataggio: 1 per l'utente, 1 per la notifica
    assert mock_storage.salva_record.call_count == 2

    # Verifica aggiornamento Utente
    args_utente, _ = mock_storage.salva_record.call_args_list[0]
    coll_utente, rec_id, rec_data = args_utente

    assert coll_utente == "utenti"
    assert rec_id == id_utente_str
    assert rec_data["certificatoMedico"]["statoCertificato"] == StatoCertificato.RIFIUTATO.name
    assert rec_data[
               "statoAccount"] == StatoAccount.SOSPESO.name, "Il rifiuto non ha causato la sospensione dell'account."

    # Verifica salvataggio Notifica
    args_notifica, _ = mock_storage.salva_record.call_args_list[1]
    coll_notifica, notifica_id, notifica_data = args_notifica

    assert coll_notifica == "notifiche_documenti"
    assert notifica_id.startswith("NOTD_")
    assert "RIFIUTATO" in notifica_data.get("tipoMessaggio",
                                            ""), "Il messaggio di notifica non contiene il testo atteso."