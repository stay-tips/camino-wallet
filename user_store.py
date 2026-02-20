"""
Gestione utenti e persistenza wallet tramite il declarative memory del Cat.

Ogni utente viene salvato con il proprio wallet nel vector store del Cat
per poter essere recuperato nelle sessioni successive.
"""

import json
from typing import Optional
from wallet import Wallet


def register_user(cat, username: str, role: str) -> dict:
    """
    Registra un nuovo utente e genera il wallet associato.

    Args:
        cat: istanza del Cheshire Cat
        username: nome utente
        role: ruolo dell'utente (ospite, fornitore, operatore, admin)

    Returns:
        dict con dati utente e wallet (indirizzo, chiave pubblica)
    """
    existing = find_user(cat, username)
    if existing:
        raise ValueError(f"Utente '{username}' gia' registrato.")

    wallet = Wallet.create()

    user_data = {
        "type": "camino_user",
        "username": username,
        "role": role,
        "wallet": wallet.to_dict(),
    }

    # Salva nella declarative memory del Cat
    cat.send_ws_message(content="", msg_type="chat_token")
    doc_content = json.dumps(
        {
            "type": "camino_user",
            "username": username,
            "role": role,
            "wallet_address": wallet.address,
            "public_key": wallet.public_key_b64,
        }
    )
    cat.rabbit_hole.ingest_memory(
        cat,
        {
            "source": f"camino_user_{username}",
            "content": doc_content,
            "metadata": user_data,
        },
    )

    return {
        "username": username,
        "role": role,
        "wallet_address": wallet.address,
        "public_key": wallet.public_key_b64,
        "private_key_pem": wallet.export_private_pem(),
    }


def find_user(cat, username: str) -> Optional[dict]:
    """
    Cerca un utente nella memoria del Cat.

    Returns:
        dict con dati utente se trovato, None altrimenti.
    """
    results = cat.memory.vectors.declarative.recall_memories_from_embedding(
        cat.embedder.embed_query(f"camino_user {username}"),
        k=5,
    )

    for doc, score in results:
        metadata = doc.metadata
        if (
            metadata.get("type") == "camino_user"
            and metadata.get("username") == username
        ):
            return metadata

    return None


def get_user_wallet(cat, username: str) -> Optional[Wallet]:
    """
    Recupera il wallet di un utente dalla memoria.

    Returns:
        Wallet ricostruito dalla chiave privata salvata, o None.
    """
    user_data = find_user(cat, username)
    if not user_data or "wallet" not in user_data:
        return None

    private_pem = user_data["wallet"]["private_key_pem"]
    return Wallet.from_private_bytes(private_pem.encode("utf-8"))
