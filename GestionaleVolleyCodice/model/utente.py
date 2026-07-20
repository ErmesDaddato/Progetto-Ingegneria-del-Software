"""
Modulo Model: Utente
Gestisce la gerarchia delle utenze del sistema (Atleta, Allenatore, Amministratore).
Architettura: MVC Puro - Logica di business, validazione e serializzazione nativa JSON.
"""
from abc import ABC
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional

# Import diretti necessari alla logica di business e deserializzazione
from model.amministrazione import CertificatoMedico, Rata

class StatoAccount(Enum):
    """Enumerazione per gestire il ciclo di vita e i permessi degli account."""
    ATTIVO = "ATTIVO"
    BLOCCATO = "BLOCCATO"
    SOSPESO = "SOSPESO"

class Utente(ABC):
    """Classe astratta base per tutti gli utenti del sistema."""
    def __init__(self, id: int, nome: str, cognome: str, email: str, password: str, cf: str,
                 documentoIdentita: str, liberatoriaPrivacy: str):
        self.id: int = id
        self.nome: str = nome.strip()
        self.cognome: str = cognome.strip()
        self.email: str = email.strip().lower()
        self.password: str = password
        self.cf: str = cf.strip().upper()
        self.documentoIdentita: str = documentoIdentita
        self.liberatoriaPrivacy: str = liberatoriaPrivacy

    def login(self, email: str, password: str) -> bool:
        """Verifica la corrispondenza delle credenziali."""
        return self.email == email and self.password == password

    def logout(self) -> bool:
        """Gestisce lo stato di disconnessione locale dell'entità."""
        # In una logica pura di model, ritorna True per confermare l'intento di logout
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Metodo base per la serializzazione polimorfica."""
        return {
            "__classe__": self.__class__.__name__,
            "id": self.id,
            "nome": self.nome,
            "cognome": self.cognome,
            "email": self.email,
            "password": self.password,
            "cf": self.cf,
            "documentoIdentita": self.documentoIdentita,
            "liberatoriaPrivacy": self.liberatoriaPrivacy
        }

class Atleta(Utente):
    """Rappresenta un giocatore, includendo logiche di validazione per minorenni e dati contabili/sanitari."""
    def __init__(self, id: int, nome: str, cognome: str, email: str, password: str, cf: str,
                 documentoIdentita: str, liberatoriaPrivacy: str, dataNascita: date, campionato: str,
                 certificatoMedico: Optional[CertificatoMedico] = None, listaRate: Optional[List[Rata]] = None,
                 statoAccount: StatoAccount = StatoAccount.ATTIVO, datiTutore: Optional[Dict[str, str]] = None):
        super().__init__(id, nome, cognome, email, password, cf, documentoIdentita, liberatoriaPrivacy)

        self.dataNascita: date = dataNascita
        self.campionato: str = campionato
        self.certificatoMedico: Optional[CertificatoMedico] = certificatoMedico
        # Prevenzione di bug sui riferimenti mutabili
        self.listaRate: List[Rata] = listaRate if listaRate is not None else []
        self.statoAccount: StatoAccount = statoAccount

        # VALIDAZIONE MANDATORIA (Bulletproof): Controllo maggiore età
        oggi = date.today()
        # Calcolo preciso dell'età che tiene conto dei mesi e dei giorni
        eta = oggi.year - self.dataNascita.year - ((oggi.month, oggi.day) < (self.dataNascita.month, self.dataNascita.day))

        if eta < 18:
            if not datiTutore or not isinstance(datiTutore, dict) or not all(k in datiTutore for k in ("nome", "cognome", "codiceFiscale")):
                raise ValueError("Errore di validazione: Atleta minorenne. I dati completi del tutore legale sono obbligatori.")
        self.datiTutore: Optional[Dict[str, str]] = datiTutore

    def to_dict(self) -> Dict[str, Any]:
        """Esegue la serializzazione profonda, inclusi i dati sanitari e contabili collegati."""
        data = super().to_dict()
        data.update({
            "dataNascita": self.dataNascita.isoformat(),
            "campionato": self.campionato,
            "certificatoMedico": self.certificatoMedico.to_dict() if self.certificatoMedico else None,
            "listaRate": [rata.to_dict() for rata in self.listaRate],
            "statoAccount": self.statoAccount.value,
            "datiTutore": self.datiTutore
        })
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Atleta':
        """Ricostruisce un Atleta partendo dal JSON, ripristinando correttamente le relazioni complesse."""
        cert_data = data.get("certificatoMedico")
        certificato = CertificatoMedico.from_dict(cert_data) if cert_data else None

        rate_data = data.get("listaRate", [])
        lista_rate = [Rata.from_dict(r) for r in rate_data]

        return cls(
            id=data["id"],
            nome=data["nome"],
            cognome=data["cognome"],
            email=data["email"],
            password=data["password"],
            cf=data.get("cf", "N/D"), # Default per retrocompatibilità
            documentoIdentita=data.get("documentoIdentita", "N/D"),
            liberatoriaPrivacy=data.get("liberatoriaPrivacy", "N/D"),
            dataNascita=date.fromisoformat(data["dataNascita"]),
            campionato=data.get("campionato", "N/D"),
            certificatoMedico=certificato,
            listaRate=lista_rate,
            statoAccount=StatoAccount(data.get("statoAccount", "ATTIVO")),
            datiTutore=data.get("datiTutore")
        )

class Allenatore(Utente):
    """Rappresenta un membro dello staff tecnico."""
    def __init__(self, id: int, nome: str, cognome: str, email: str, password: str, cf: str,
                 documentoIdentita: str, liberatoriaPrivacy: str, qualifica: str):
        super().__init__(id, nome, cognome, email, password, cf, documentoIdentita, liberatoriaPrivacy)
        self.qualifica: str = qualifica

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data["qualifica"] = self.qualifica
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Allenatore':
        return cls(
            id=data["id"],
            nome=data["nome"],
            cognome=data["cognome"],
            email=data["email"],
            password=data["password"],
            cf=data.get("cf", "N/D"),
            documentoIdentita=data.get("documentoIdentita", "N/D"),
            liberatoriaPrivacy=data.get("liberatoriaPrivacy", "N/D"),
            qualifica=data.get("qualifica", "N/D")
        )

class Amministratore(Utente):
    """Rappresenta l'amministratore del sistema, detentore dei privilegi operativi."""
    def __init__(self, id: int, nome: str, cognome: str, email: str, password: str, cf: str,
                 documentoIdentita: str, liberatoriaPrivacy: str):
        super().__init__(id, nome, cognome, email, password, cf, documentoIdentita, liberatoriaPrivacy)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Amministratore':
        return cls(
            id=data["id"],
            nome=data["nome"],
            cognome=data["cognome"],
            email=data["email"],
            password=data["password"],
            cf=data.get("cf", "N/D"),
            documentoIdentita=data.get("documentoIdentita", "N/D"),
            liberatoriaPrivacy=data.get("liberatoriaPrivacy", "N/D")
        )