from __future__ import annotations

from typing import Any
import requests

DEFAULT_COMPETITIONS_URL = "https://virtualpinballchat.com/competitions"
DEFAULT_TOURNAMENTS_URL = "https://virtualpinballchat.com/tournaments"


class VPCClient:
    """Consulta competiciones/torneos activos de VPC y localiza la posición del jugador."""

    def __init__(
        self,
        discord_user_id: str = "",
        discord_username: str = "",
        competitions_url: str = DEFAULT_COMPETITIONS_URL,
        tournaments_url: str = DEFAULT_TOURNAMENTS_URL,
        timeout: int = 15,
    ) -> None:
        self.discord_user_id = str(discord_user_id or "").strip()
        self.discord_username = str(discord_username or "").strip().lstrip("@").lower()
        self.competitions_url = str(competitions_url or DEFAULT_COMPETITIONS_URL).strip()
        self.tournaments_url = str(tournaments_url or DEFAULT_TOURNAMENTS_URL).strip()
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "VPinFE-VPC-Extension/0.1.0"
        })

    def fetch_raw_pages(self) -> dict[str, str]:
        """Descarga el contenido HTML/JSON inicial de competiciones y torneos."""
        result: dict[str, str] = {}
        for key, url in (("competitions", self.competitions_url), ("tournaments", self.tournaments_url)):
            if not url:
                continue
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            result[key] = response.text
        return result

    def find_user_entry(self, leaderboard: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Devuelve la entrada del usuario en un ranking (posición, puntuación y nombre)."""
        for index, row in enumerate(leaderboard, start=1):
            row_id = str(row.get("user_id") or row.get("discord_id") or row.get("userId") or "").strip()
            row_user = str(row.get("username") or row.get("user") or "").strip().lstrip("@").lower()

            matched_by_id = bool(self.discord_user_id and row_id and row_id == self.discord_user_id)
            matched_by_user = bool(self.discord_username and row_user and row_user == self.discord_username)

            if matched_by_id or matched_by_user:
                return {
                    "rank": row.get("rank", index),
                    "score": row.get("score"),
                    "username": row.get("username") or row.get("user") or "",
                }
        return None


def extract_game_identifiers(game: Any) -> tuple[str, str]:
    """Extrae (vps_id, rom) de forma tolerante desde un objeto o diccionario de mesa de VPinFE."""
    if isinstance(game, dict):
        vps_id = game.get("vps_id") or game.get("VPSId") or game.get("vpsId") or ""
        rom = game.get("rom") or game.get("Rom") or ""
        return str(vps_id).strip(), str(rom).strip().lower()

    vps_id = (
        getattr(game, "vps_id", None)
        or getattr(game, "VPSId", None)
        or getattr(game, "vpsId", None)
        or ""
    )
    rom = getattr(game, "rom", None) or getattr(game, "Rom", None) or ""
    return str(vps_id).strip(), str(rom).strip().lower()