"""
Camino Wallet Plugin per Cheshire Cat AI.

Fornisce:
- Registrazione utente con creazione automatica del wallet (Ed25519)
- Firma report di pulizie
- Firma erogazione servizi / sconti fornitori
- Firma apertura porta per ospiti
- Verifica firme
- Consultazione wallet utente
"""

from cat.mad_hatter.decorators import tool, hook, plugin
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

from user_store import register_user, find_user, get_user_wallet
from wallet import Wallet


class CaminoWalletSettings(BaseModel):
    default_role: str = "ospite"
    allowed_roles: str = "ospite,fornitore,operatore,admin"


@plugin
def settings_model():
    return CaminoWalletSettings


# ---------------------------------------------------------------------------
# Tool: Registrazione utente
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def registra_utente(tool_input, cat):
    """Registra un nuovo utente e crea il suo wallet crittografico.
    Input: username e ruolo separati da virgola, es. "mario_rossi, operatore".
    Ruoli validi: ospite, fornitore, operatore, admin.
    Usare questo tool quando un utente vuole registrarsi o creare un account."""

    parts = [p.strip() for p in tool_input.split(",")]
    username = parts[0] if parts else tool_input.strip()

    settings = cat.mad_hatter.get_plugin().load_settings()
    allowed = [r.strip() for r in settings.get("allowed_roles", "ospite,fornitore,operatore,admin").split(",")]
    role = parts[1] if len(parts) > 1 and parts[1] in allowed else settings.get("default_role", "ospite")

    try:
        result = register_user(cat, username, role)
        return (
            f"Utente registrato con successo!\n\n"
            f"- **Username**: {result['username']}\n"
            f"- **Ruolo**: {result['role']}\n"
            f"- **Indirizzo wallet**: `{result['wallet_address']}`\n"
            f"- **Chiave pubblica**: `{result['public_key']}`\n\n"
            f"La chiave privata e' stata salvata in modo sicuro. "
            f"Conservala: serve per firmare le operazioni.\n\n"
            f"```\n{result['private_key_pem']}\n```"
        )
    except ValueError as e:
        return f"Errore nella registrazione: {e}"


# ---------------------------------------------------------------------------
# Tool: Firma report pulizie
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def firma_report_pulizie(tool_input, cat):
    """Firma un report di pulizia con il wallet dell'utente.
    Input: username, luogo, note separati da virgola.
    Es: "mario_rossi, camera 101, pulizia completa bagno e camera".
    Usare quando un operatore deve firmare/certificare un report di pulizia."""

    parts = [p.strip() for p in tool_input.split(",", 2)]
    if len(parts) < 2:
        return "Formato: username, luogo[, note]"

    username = parts[0]
    location = parts[1]
    notes = parts[2] if len(parts) > 2 else ""

    wallet = get_user_wallet(cat, username)
    if not wallet:
        return f"Utente '{username}' non trovato. Registrati prima con il tool di registrazione."

    payload = {
        "type": "report_pulizia",
        "username": username,
        "location": location,
        "notes": notes,
        "timestamp": datetime.now().isoformat(),
    }

    signed = wallet.sign(payload)

    return (
        f"Report di pulizia firmato!\n\n"
        f"- **Operatore**: {username}\n"
        f"- **Luogo**: {location}\n"
        f"- **Note**: {notes}\n"
        f"- **Firmato da**: `{signed['signer']}`\n"
        f"- **Firma**: `{signed['signature'][:32]}...`\n"
        f"- **Data firma**: {signed['signed_at']}\n"
        f"- **Verificabile**: si'"
    )


# ---------------------------------------------------------------------------
# Tool: Firma erogazione servizio / sconto fornitore
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def firma_servizio(tool_input, cat):
    """Firma l'erogazione di un servizio o l'applicazione di uno sconto fornitore.
    Input: username, tipo_servizio, descrizione separati da virgola.
    Es: "luigi_verdi, sconto, 15% sconto forniture biancheria"
    oppure "anna_bianchi, servizio, manutenzione impianto climatizzazione".
    Usare quando un fornitore o operatore deve certificare un servizio erogato o uno sconto applicato."""

    parts = [p.strip() for p in tool_input.split(",", 2)]
    if len(parts) < 3:
        return "Formato: username, tipo (servizio|sconto), descrizione"

    username = parts[0]
    service_type = parts[1]
    description = parts[2]

    wallet = get_user_wallet(cat, username)
    if not wallet:
        return f"Utente '{username}' non trovato. Registrati prima."

    payload = {
        "type": "erogazione_servizio",
        "username": username,
        "service_type": service_type,
        "description": description,
        "timestamp": datetime.now().isoformat(),
    }

    signed = wallet.sign(payload)

    return (
        f"Servizio firmato e certificato!\n\n"
        f"- **Utente**: {username}\n"
        f"- **Tipo**: {service_type}\n"
        f"- **Descrizione**: {description}\n"
        f"- **Firmato da**: `{signed['signer']}`\n"
        f"- **Firma**: `{signed['signature'][:32]}...`\n"
        f"- **Data**: {signed['signed_at']}"
    )


# ---------------------------------------------------------------------------
# Tool: Firma apertura porta per ospiti
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def firma_apertura_porta(tool_input, cat):
    """Firma una richiesta di apertura porta per un ospite.
    Input: username, numero_porta separati da virgola.
    Es: "marco_neri, porta 205".
    Usare quando un ospite deve aprire una porta o accedere a una stanza/area."""

    parts = [p.strip() for p in tool_input.split(",", 1)]
    if len(parts) < 2:
        return "Formato: username, numero_porta"

    username = parts[0]
    door = parts[1]

    wallet = get_user_wallet(cat, username)
    if not wallet:
        return f"Utente '{username}' non trovato. Registrati prima."

    user_data = find_user(cat, username)
    role = user_data.get("role", "ospite") if user_data else "ospite"

    if role not in ("ospite", "operatore", "admin"):
        return f"Il ruolo '{role}' non ha i permessi per aprire porte."

    payload = {
        "type": "apertura_porta",
        "username": username,
        "role": role,
        "door": door,
        "timestamp": datetime.now().isoformat(),
    }

    signed = wallet.sign(payload)

    return (
        f"Richiesta apertura porta firmata!\n\n"
        f"- **Ospite**: {username} (ruolo: {role})\n"
        f"- **Porta**: {door}\n"
        f"- **Firmato da**: `{signed['signer']}`\n"
        f"- **Firma**: `{signed['signature'][:32]}...`\n"
        f"- **Data**: {signed['signed_at']}\n\n"
        f"Inviare questo documento al sistema di controllo accessi per l'apertura."
    )


# ---------------------------------------------------------------------------
# Tool: Verifica firma
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def verifica_firma(tool_input, cat):
    """Verifica la validita' di un documento firmato con un wallet Camino.
    Input: il documento firmato in formato JSON.
    Usare quando si vuole verificare l'autenticita' di una firma."""

    import json

    try:
        signed_doc = json.loads(tool_input)
    except json.JSONDecodeError:
        return "Input non valido. Fornisci il documento firmato in formato JSON."

    is_valid = Wallet.verify(signed_doc)

    if is_valid:
        return (
            f"Firma **VALIDA**.\n\n"
            f"- **Firmato da**: `{signed_doc.get('signer', 'N/A')}`\n"
            f"- **Data firma**: {signed_doc.get('signed_at', 'N/A')}\n"
            f"- **Tipo operazione**: {signed_doc.get('payload', {}).get('type', 'N/A')}"
        )
    else:
        return "Firma **NON VALIDA**. Il documento potrebbe essere stato manomesso."


# ---------------------------------------------------------------------------
# Tool: Info wallet utente
# ---------------------------------------------------------------------------

@tool(return_direct=True)
def info_wallet(tool_input, cat):
    """Mostra le informazioni del wallet di un utente.
    Input: username dell'utente. Es: "mario_rossi".
    Usare quando un utente vuole vedere i dettagli del proprio wallet."""

    username = tool_input.strip()
    user_data = find_user(cat, username)

    if not user_data:
        return f"Utente '{username}' non trovato."

    wallet_data = user_data.get("wallet", {})

    return (
        f"Wallet di **{username}**:\n\n"
        f"- **Ruolo**: {user_data.get('role', 'N/A')}\n"
        f"- **Indirizzo**: `{wallet_data.get('address', 'N/A')}`\n"
        f"- **Chiave pubblica**: `{wallet_data.get('public_key', 'N/A')}`"
    )
