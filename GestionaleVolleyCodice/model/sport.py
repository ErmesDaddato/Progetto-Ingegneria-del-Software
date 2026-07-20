"""
Modulo Model: Sport
Gestisce le entità di business per la pianificazione, gli eventi sportivi, le convocazioni e le presenze.
Architettura: MVC Puro - Logica di business, validazione e serializzazione nativa JSON.
"""

import datetime
from abc import ABC, abstractmethod
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from model.amministrazione import Notifiche, CanaleComunicazione

if TYPE_CHECKING:
    from model.utente import Atleta


class StatoConvocazione(Enum):
    """Enumerazione per gestire lo stato della comunicazione delle convocazioni."""
    INVIATA = "INVIATA"
    NON_INVIATA = "NON INVIATA"


class StatoPresenza(Enum):
    """Enumerazione per il tracking delle presenze degli atleti agli eventi."""
    PRESENTE = "PRESENTE"
    ASSENTE = "ASSENTE"
    GIUSTIFICATO = "GIUSTIFICATO"
    RITARDO = "RITARDO"


class Convocazione:
    """Rappresenta una lista di convocati per un evento e il relativo stato di presenza."""

    def __init__(self, atletiConvocati: Optional[Dict['Atleta', StatoPresenza]] = None,
                 statoConvocazione: StatoConvocazione = StatoConvocazione.NON_INVIATA):
        self.atletiConvocati: Dict['Atleta', StatoPresenza] = {}
        self.statoConvocazione: StatoConvocazione = (
            statoConvocazione if isinstance(statoConvocazione, StatoConvocazione)
            else StatoConvocazione(statoConvocazione)
        )

        if atletiConvocati:
            for atleta, presenza in atletiConvocati.items():
                self.aggiungi_atleta(atleta, presenza)

    def aggiungi_atleta(self, atleta: 'Atleta', presenza: StatoPresenza = StatoPresenza.ASSENTE) -> None:
        """Aggiunge o aggiorna lo stato di un atleta all'interno della convocazione con validazione difensiva."""
        from model.utente import Atleta

        if not isinstance(atleta, Atleta):
            raise TypeError("Errore di tipo: Gli elementi convocati devono essere istanze valide della classe Atleta.")

        self.atletiConvocati[atleta] = presenza if isinstance(presenza, StatoPresenza) else StatoPresenza(presenza)

    def to_dict(self) -> Dict[str, Any]:
        """Serializza la convocazione salvando gli ID degli atleti come stringhe (standard JSON requisiti)."""
        atleti_dict = {str(atleta.id): presenza.value for atleta, presenza in self.atletiConvocati.items()}
        return {
            "__classe__": self.__class__.__name__,
            "atletiConvocati": atleti_dict,
            "statoConvocazione": self.statoConvocazione.name
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any],
                  atleti_disponibili: Optional[Dict[int, 'Atleta']] = None) -> 'Convocazione':
        """Ricostruisce la convocazione ripristinando i collegamenti agli oggetti Atleta in memoria."""
        stato_raw = data.get("statoConvocazione", "NON_INVIATA")
        try:
            stato_conv = StatoConvocazione[stato_raw]
        except KeyError:
            stato_conv = StatoConvocazione(stato_raw)

        istanza = cls(statoConvocazione=stato_conv)

        if atleti_disponibili and "atletiConvocati" in data:
            for id_str, presenza_str in data["atletiConvocati"].items():
                atleta_id = int(id_str)
                if atleta_id in atleti_disponibili:
                    atleta_obj = atleti_disponibili[atleta_id]
                    istanza.aggiungi_atleta(atleta_obj, StatoPresenza(presenza_str))

        return istanza


class Evento(ABC):
    """Classe base astratta per la pianificazione e rendicontazione di tutti gli eventi sportivi."""

    def __init__(self, idEvento: int, data: Any, luogo: str, oraInizio: str, convocati: Convocazione):
        self.idEvento: int = int(idEvento)
        self.data: datetime.date = data if isinstance(data, datetime.date) else datetime.date.fromisoformat(data)
        self.luogo: str = luogo.strip()
        self.oraInizio: str = oraInizio.strip()
        self.convocati: Convocazione = convocati

    def annullaEvento(self) -> None:
        """Logica di business per annullare l'evento svuotando le convocazioni attuali."""
        self.convocati.atletiConvocati.clear()

    def registraPresenza(self, idAtleta: int, statoPresenza: StatoPresenza) -> None:
        """Aggiorna lo stato della presenza di un atleta iscritto alla convocazione."""
        id_target = int(idAtleta)
        stato_enum = statoPresenza if isinstance(statoPresenza, StatoPresenza) else StatoPresenza(statoPresenza)

        for atleta in self.convocati.atletiConvocati.keys():
            if atleta.id == id_target:
                self.convocati.atletiConvocati[atleta] = stato_enum
                return
        raise KeyError(f"Atleta con ID {id_target} non trovato nella lista dei convocati per questo evento.")

    def to_dict(self) -> Dict[str, Any]:
        """Metodo base per la serializzazione parziale di un Evento."""
        return {
            "__classe__": self.__class__.__name__,
            "idEvento": self.idEvento,
            "data": self.data.isoformat(),
            "luogo": self.luogo,
            "oraInizio": self.oraInizio,
            "convocati": self.convocati.to_dict()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any],
                  atleti_disponibili: Optional[Dict[int, 'Atleta']] = None) -> 'Evento':
        """Factory Method polimorfico per istanziare la specifica sottoclasse di evento dal DB."""
        classe_target = data.get("__classe__")
        if not classe_target:
            raise ValueError("Impossibile deserializzare l'evento: metadato '__classe__' assente.")

        if classe_target == "EventoSportivo":
            return EventoSportivo.from_dict(data, atleti_disponibili)
        elif classe_target == "SessioneSportiva":
            return SessioneSportiva.from_dict(data, atleti_disponibili)
        else:
            raise ValueError(f"Tipologia evento '{classe_target}' non riconosciuta dal dominio sportivo.")


class EventoSportivo(Evento):
    """Rappresenta un incontro ufficiale o una gara/partita di campionato contro un team avversario."""

    def __init__(self, idEvento: int, data: Any, luogo: str, oraInizio: str, convocati: Convocazione,
                 avversario: str):
        super().__init__(idEvento, data, luogo, oraInizio, convocati)
        self.avversario: str = avversario.strip()

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["avversario"] = self.avversario
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any],
                  atleti_disponibili: Optional[Dict[int, 'Atleta']] = None) -> 'EventoSportivo':
        convocati_data = data.get("convocati", {})
        convocati = Convocazione.from_dict(convocati_data, atleti_disponibili)
        return cls(
            idEvento=data["idEvento"],
            data=data["data"],
            luogo=data["luogo"],
            oraInizio=data["oraInizio"],
            convocati=convocati,
            avversario=data["avversario"]
        )


class SessioneSportiva(Evento):
    """Rappresenta una sessione di allenamento ordinaria o straordinaria."""

    def __init__(self, idEvento: int, data: Any, luogo: str, oraInizio: str, convocati: Convocazione,
                 oraFine: str):
        super().__init__(idEvento, data, luogo, oraInizio, convocati)
        self.oraFine: str = oraFine.strip()

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["oraFine"] = self.oraFine
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any],
                  atleti_disponibili: Optional[Dict[int, 'Atleta']] = None) -> 'SessioneSportiva':
        convocati_data = data.get("convocati", {})
        convocati = Convocazione.from_dict(convocati_data, atleti_disponibili)
        return cls(
            idEvento=data["idEvento"],
            data=data["data"],
            luogo=data["luogo"],
            oraInizio=data["oraInizio"],
            convocati=convocati,
            oraFine=data["oraFine"]
        )


class NotificaSportiva(Notifiche):
    """Estensione di Notifiche per comunicazioni legate a variazioni e convocazioni."""

    def __init__(self, canaleUtilizzato: CanaleComunicazione = CanaleComunicazione.MAIL,
                 destinatario: Optional[List[int]] = None, tipoMessaggio: str = "",
                 ultimoInvio: Optional[datetime.date] = None):
        super().__init__(canaleUtilizzato, destinatario, tipoMessaggio, ultimoInvio)

    def inviaNotificaConvocazione(self, idEvento: int, idAtleta: int) -> None:
        """Invia una comunicazione formale riguardo a una convocazione sportiva."""
        self.ultimoInvio = datetime.date.today()
        self.tipoMessaggio = f"CONVOCAZIONE UFFICIALE: Sei stato inserito nella lista convocati per l'evento ID [{idEvento}]."

        if int(idAtleta) not in self.destinatario:
            self.destinatario.append(int(idAtleta))

    def inviaNotificaVariazioneEvento(self, variazione: str, idEvento: int, idAtleta: int) -> None:
        """Comunica un cambiamento logistico (orario, luogo) o una cancellazione."""
        self.ultimoInvio = datetime.date.today()
        self.tipoMessaggio = f"VARIAZIONE LOGISTICA EVENTO [{idEvento}]: {str(variazione).strip()}"

        if int(idAtleta) not in self.destinatario:
            self.destinatario.append(int(idAtleta))

    def to_dict(self) -> Dict[str, Any]:
        """Aggiunge il discriminante JSON per mantenere continuità col modulo amministrazione."""
        data = super().to_dict()
        data["__classe__"] = self.__class__.__name__
        data["tipo_notifica"] = "SPORTIVA"
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NotificaSportiva':
        ultimo_invio = datetime.date.fromisoformat(data["ultimoInvio"]) if data.get("ultimoInvio") else None
        return cls(
            canaleUtilizzato=CanaleComunicazione(data["canaleUtilizzato"]),
            destinatario=data.get("destinatario", []),
            tipoMessaggio=data.get("tipoMessaggio", ""),
            ultimoInvio=ultimo_invio
        )