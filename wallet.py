"""
Modulo wallet: generazione chiavi, firma e verifica per il sistema Camino.

Ogni utente riceve un wallet (coppia di chiavi Ed25519) alla registrazione.
Il wallet viene usato per firmare report di pulizie, erogazione servizi,
sconti fornitori e apertura porte per ospiti.
"""

import json
import hashlib
from datetime import datetime, timezone
from typing import Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

import base64


class Wallet:
    """Wallet crittografico basato su Ed25519 per firmare operazioni."""

    def __init__(self, private_key: Ed25519PrivateKey):
        self._private_key = private_key
        self._public_key = private_key.public_key()

    @classmethod
    def create(cls) -> "Wallet":
        """Genera un nuovo wallet con coppia di chiavi Ed25519."""
        private_key = Ed25519PrivateKey.generate()
        return cls(private_key)

    @classmethod
    def from_private_bytes(cls, private_bytes: bytes) -> "Wallet":
        """Ricostruisce un wallet da chiave privata serializzata (PEM)."""
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        private_key = load_pem_private_key(private_bytes, password=None)
        return cls(private_key)

    @property
    def address(self) -> str:
        """Indirizzo del wallet: hash SHA-256 della chiave pubblica (hex)."""
        pub_bytes = self._public_key.public_bytes(
            Encoding.Raw, PublicFormat.Raw
        )
        return hashlib.sha256(pub_bytes).hexdigest()

    @property
    def public_key_b64(self) -> str:
        """Chiave pubblica codificata in base64."""
        pub_bytes = self._public_key.public_bytes(
            Encoding.Raw, PublicFormat.Raw
        )
        return base64.b64encode(pub_bytes).decode("utf-8")

    def export_private_pem(self) -> str:
        """Esporta la chiave privata in formato PEM."""
        return self._private_key.private_bytes(
            Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()
        ).decode("utf-8")

    def sign(self, data: dict) -> dict:
        """
        Firma un payload (dict) e restituisce il documento firmato.

        Restituisce:
            {
                "payload": { ... },
                "signature": "<base64>",
                "signer": "<wallet address>",
                "public_key": "<base64>",
                "signed_at": "<ISO 8601>"
            }
        """
        payload_bytes = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
        signature = self._private_key.sign(payload_bytes)
        return {
            "payload": data,
            "signature": base64.b64encode(signature).decode("utf-8"),
            "signer": self.address,
            "public_key": self.public_key_b64,
            "signed_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def verify(signed_document: dict) -> bool:
        """
        Verifica la firma di un documento firmato.

        Restituisce True se la firma e' valida, False altrimenti.
        """
        try:
            pub_bytes = base64.b64decode(signed_document["public_key"])
            public_key = Ed25519PublicKey.from_public_bytes(pub_bytes)
            signature = base64.b64decode(signed_document["signature"])
            payload_bytes = json.dumps(
                signed_document["payload"], sort_keys=True, default=str
            ).encode("utf-8")
            public_key.verify(signature, payload_bytes)
            return True
        except Exception:
            return False

    def to_dict(self) -> dict:
        """Serializza il wallet per lo storage (include chiave privata!)."""
        return {
            "address": self.address,
            "public_key": self.public_key_b64,
            "private_key_pem": self.export_private_pem(),
        }
