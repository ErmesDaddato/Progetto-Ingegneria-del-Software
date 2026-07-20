"""
Modulo Model: Amministrazione
Gestisce le entità di business per certificati medici, rate e notifiche.
Architettura: MVC Puro - Nessuna interazione con View o file system locale.
"""

import datetime
from datetime import date
from enum import Enum
from abc import ABC
from typing import Any, Dict, List, Optional


class StatoCertificato(Enum):
    """Enumerazione per gestire il ciclo di vita di un certificato medico."""
    ATTESA = "ATTESA"
    VALIDATO = "VALIDATO"
    RIFIUTATO = "RIFIUTATO"


class StatoPagamento(Enum):
    """Enumerazione per tracciare lo stato contabile di una singola rata."""
    PAGATO = "PAGATO"
    DA_PAGARE = "DA_PAGARE"
    SCADUTO = "SCADUTO"


class CanaleComunicazione(Enum):
    """Enumerazione dei canali di invio per il sistema di notifiche."""
    MAIL = "MAIL"
    SMS = "SMS"
    WHATSAPP = "WHATSAPP"


class CertificatoMedico:
    """Rappresenta un certificato medico associato ad un atleta."""

    def __init__(self, dataEmissione: date, dataScadenza: date, file: str, statoCertificato: StatoCertificato = StatoCertificato.ATTESA):
        # Validazione Mandatoria (Bulletproof)
        if dataScadenza < dataEmissione:
            raise ValueError("Errore di validazione: La data di scadenza del certificato non può essere antecedente alla data di emissione.")

        self.dataEmissione: date = dataEmissione
        self.dataScadenza: date = dataScadenza
        self.file: str = file
        self.statoCertificato: StatoCertificato = statoCertificato

    def to_dict(self) -> Dict[str, Any]:
        """Serializza l'oggetto in un dizionario compatibile con JSON."""
        return {
            "dataEmissione": self.dataEmissione.isoformat(),
            "dataScadenza": self.dataScadenza.isoformat(),
            "file": self.file,
            "statoCertificato": self.statoCertificato.value
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CertificatoMedico':
        """Ricostruisce l'oggetto CertificatoMedico partendo da un dizionario JSON."""
        return cls(
            dataEmissione=date.fromisoformat(data["dataEmissione"]),
            dataScadenza=date.fromisoformat(data["dataScadenza"]),
            file=data["file"],
            statoCertificato=StatoCertificato(data["statoCertificato"])
        )


class Rata:
    """Rappresenta una singola rata di pagamento per un atleta."""

    def __init__(self, idRata: int, idAtleta: int, dataEmissione: date, dataScadenza: date, importo: float, statoPagamento: StatoPagamento = StatoPagamento.DA_PAGARE):
        # Validazione robusta delle date per la contabilità
        if dataScadenza < dataEmissione:
            raise ValueError("Errore di validazione: La data di scadenza della rata non può precedere l'emissione.")

        self.idRata: int = idRata
        self.idAtleta: int = idAtleta
        self.dataEmissione: date = dataEmissione
        self.dataScadenza: date = dataScadenza
        self.importo: float = importo
        self.statoPagamento: StatoPagamento = statoPagamento

    def to_dict(self) -> Dict[str, Any]:
        """Serializza la rata in formato JSON-ready."""
        return {
            "idRata": self.idRata,
            "idAtleta": self.idAtleta,
            "dataEmissione": self.dataEmissione.isoformat(),
            "dataScadenza": self.dataScadenza.isoformat(),
            "importo": self.importo,
            "statoPagamento": self.statoPagamento.value
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Rata':
        """Deserilizza la rata da un dizionario JSON."""
        return cls(
            idRata=data["idRata"],
            idAtleta=data["idAtleta"],
            dataEmissione=date.fromisoformat(data["dataEmissione"]),
            dataScadenza=date.fromisoformat(data["dataScadenza"]),
            importo=float(data["importo"]),
            statoPagamento=StatoPagamento(data["statoPagamento"])
        )


class GenerazioneRata:
    """Service Model object per generare le rate applicando le regole di business."""

    def __init__(self, tariffarioBase: float, maggiorazioneCampionato: float, idAtleta: int):
        if tariffarioBase < 0 or maggiorazioneCampionato < 0:
            raise ValueError("Tariffario e maggiorazioni non possono essere valori negativi.")

        self.tariffarioBase: float = tariffarioBase
        self.maggiorazioneCampionato: float = maggiorazioneCampionato
        self.idAtleta: int = idAtleta

    def calcolaTariffa(self) -> float:
        """Ritorna la somma del tariffario base e dell'eventuale maggiorazione."""
        return self.tariffarioBase + self.maggiorazioneCampionato

    def emettiRata(self, id_rata: int, data_emissione: date, data_scadenza: date) -> Rata:
        """Istanzia e ritorna un oggetto Rata calcolato in modo dinamico."""
        importo_calcolato = self.calcolaTariffa()
        return Rata(
            idRata=id_rata,
            idAtleta=self.idAtleta,
            dataEmissione=data_emissione,
            dataScadenza=data_scadenza,
            importo=importo_calcolato
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tariffarioBase": self.tariffarioBase,
            "maggiorazioneCampionato": self.maggiorazioneCampionato,
            "idAtleta": self.idAtleta
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'GenerazioneRata':
        return cls(
            tariffarioBase=float(data["tariffarioBase"]),
            maggiorazioneCampionato=float(data["maggiorazioneCampionato"]),
            idAtleta=data["idAtleta"]
        )


# ==========================================
# GERARCHIA DELLE NOTIFICHE
# ==========================================

class Notifiche(ABC):
    """Classe Astratta base per il sistema di notifiche."""

    def __init__(self, canaleUtilizzato: CanaleComunicazione, destinatario: Optional[List[int]] = None, tipoMessaggio: str = "", ultimoInvio: Optional[date] = None):
        self.canaleUtilizzato: CanaleComunicazione = canaleUtilizzato
        # Usa il pattern Optional per evitare il difetto di python sulle liste condivise
        self.destinatario: List[int] = destinatario if destinatario is not None else []
        self.tipoMessaggio: str = tipoMessaggio
        self.ultimoInvio: Optional[date] = ultimoInvio

    def to_dict(self) -> Dict[str, Any]:
        """Serializza gli attributi base di una Notifica."""
        return {
            "canaleUtilizzato": self.canaleUtilizzato.value,
            "destinatario": self.destinatario,
            "tipoMessaggio": self.tipoMessaggio,
            "ultimoInvio": self.ultimoInvio.isoformat() if self.ultimoInvio else None
        }


class NotificheDocumenti(Notifiche):
    """Concrete class per le notifiche relative allo stato dei documenti."""

    def __init__(self, canaleUtilizzato: CanaleComunicazione = CanaleComunicazione.MAIL, destinatario: Optional[List[int]] = None, tipoMessaggio: str = "", ultimoInvio: Optional[date] = None):
        super().__init__(canaleUtilizzato, destinatario, tipoMessaggio, ultimoInvio)

    def inviaAvvisoScadenzaCertificato(self, id_atleta: int) -> None:
        """Aggiorna i metadati per segnalare l'invio dell'avviso di scadenza del certificato."""
        self.ultimoInvio = date.today()
        self.tipoMessaggio = f"AVVISO URGENTE: Il certificato medico dell'atleta ID [{id_atleta}] è in scadenza o scaduto. Si prega di provvedere al rinnovo."

        if id_atleta not in self.destinatario:
            self.destinatario.append(id_atleta)

    def to_dict(self) -> Dict[str, Any]:
        """Override per iniettare il tag di deserializzazione JSON polimorfica."""
        data = super().to_dict()
        data["tipo_notifica"] = "DOCUMENTI"
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NotificheDocumenti':
        """Ricostruisce un oggetto NotificheDocumenti dal dizionario."""
        ultimo_invio = date.fromisoformat(data["ultimoInvio"]) if data.get("ultimoInvio") else None
        return cls(
            canaleUtilizzato=CanaleComunicazione(data["canaleUtilizzato"]),
            destinatario=data.get("destinatario", []),
            tipoMessaggio=data.get("tipoMessaggio", ""),
            ultimoInvio=ultimo_invio
        )


class NotifichePagamenti(Notifiche):
    """Concrete class per le notifiche riguardanti il ciclo di vita delle rate."""

    def __init__(self, canaleUtilizzato: CanaleComunicazione = CanaleComunicazione.MAIL, destinatario: Optional[List[int]] = None, tipoMessaggio: str = "", ultimoInvio: Optional[date] = None):
        super().__init__(canaleUtilizzato, destinatario, tipoMessaggio, ultimoInvio)

    def inviaAvvisoRataScaduta(self, rata: Rata, id_atleta: int) -> None:
        """Genera un messaggio formale per intimare il pagamento di una rata già scaduta."""
        self.ultimoInvio = date.today()
        self.tipoMessaggio = (f"SOLLECITO DI PAGAMENTO: La rata ID [{rata.idRata}] dell'importo di "
                              f"€{rata.importo:.2f} è risultata scaduta il {rata.dataScadenza.strftime('%d/%m/%Y')}.")

        if id_atleta not in self.destinatario:
            self.destinatario.append(id_atleta)

    def inviaAvvisoScadenzaRata(self, rata: Rata, id_atleta: int) -> None:
        """Genera un messaggio di promemoria amichevole preventivo alla scadenza della rata."""
        self.ultimoInvio = date.today()
        self.tipoMessaggio = (f"PROMEMORIA: Si ricorda che la rata ID [{rata.idRata}] dell'importo di "
                              f"€{rata.importo:.2f} scadrà a breve, in data {rata.dataScadenza.strftime('%d/%m/%Y')}.")

        if id_atleta not in self.destinatario:
            self.destinatario.append(id_atleta)

    def to_dict(self) -> Dict[str, Any]:
        """Override per iniettare il tag di deserializzazione JSON polimorfica."""
        data = super().to_dict()
        data["tipo_notifica"] = "PAGAMENTI"
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NotifichePagamenti':
        """Ricostruisce un oggetto NotifichePagamenti dal dizionario."""
        ultimo_invio = date.fromisoformat(data["ultimoInvio"]) if data.get("ultimoInvio") else None
        return cls(
            canaleUtilizzato=CanaleComunicazione(data["canaleUtilizzato"]),
            destinatario=data.get("destinatario", []),
            tipoMessaggio=data.get("tipoMessaggio", ""),
            ultimoInvio=ultimo_invio
        )