import json
import logging
from pathlib import Path
from typing import Any
import requests

logger = logging.getLogger("vpinfe.extension.vpc")


class VPCClient:
    """Cliente de lectura para competiciones, torneos y rankings de VPC."""

    def __init__(self, discord_user_id: str = "", discord_username: str = "", timeout: int = 15):
        self.discord_user_id = str(discord_user_id).strip()
        self.discord_username = str(discord_username).strip().lstrip("@").lower()
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "VPinFE-VPC-Extension/0.1.0"
        })

    def fetch_active_events(self) -> dict[str, Any]:
        """
        Obtiene competiciones semanales y torneos activos de VPC.
        Pendiente de conectar al endpoint/fuente exacta verificada de VPC.
        """
        # Aquí conectaremos el endpoint JSON o fuente de datos verificada de VPC
        return {
            "competitions": [],
            "tournaments": [],
        }

    def match_local_tables(self, events: dict[str, Any], local_tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Cruza las mesas activas de VPC con tu librería local de VPinFE
        usando VPSId o Rom del metadata (.info) de cada mesa.
        """
        by_vps = {
            str(t.get("VPSId")).strip(): t
            for t in local_tables
            if t.get("VPSId")
        }
        by_rom = {
            str(t.get("Rom")).strip().lower(): t
            for t in local_tables
            if t.get("Rom")
        }

        matched = []
        for event in events.get("competitions", []) + events.get("tournaments", []):
            for table in event.get("tables", []):
                vps_id = str(table.get("vpsId") or "").strip()
                rom = str(table.get("rom") or "").strip().lower()
                local_match = by_vps.get(vps_id) or by_rom.get(rom)
                matched.append({
                    "event_name": event.get("name"),
                    "event_type": event.get("type"),
                    "cutoff": event.get("cutoff"),
                    "table_name": table.get("name"),
                    "vps_id": vps_id,
                    "rom": rom,
                    "installed": local_match is not None,
                    "local_path": local_match.get("path") if local_match else None,
                    "leaderboard": table.get("leaderboard", []),
                })
        return matched

    def find_user_rank(self, leaderboard: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Localiza tu posición y puntuación dentro de un ranking."""
        for index, entry in enumerate(leaderboard, start=1):
            entry_id = str(entry.get("userId") or entry.get("discordId") or "").strip()
            entry_user = str(entry.get("username") or entry.get("user") or "").strip().lstrip("@").lower()
            if (self.discord_user_id and entry_id == self.discord_user_id) or (
                self.discord_username and entry_user == self.discord_username
            ):
                return {
                    "rank": entry.get("rank", index),
                    "score": entry.get("score"),
                    "username": entry.get("username") or entry.get("user"),
                }
        return None


def initialize(context: Any = None) -> VPCClient:
    """Punto de entrada inicial para la extensión."""
    logger.info("Inicializando extensión Virtual Pinball Chat para VPinFE")
    return VPCClient()