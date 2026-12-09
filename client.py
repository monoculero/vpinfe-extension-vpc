from __future__ import annotations

import json
import re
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
        """Descarga el contenido HTML inicial de competiciones y torneos."""
        result: dict[str, str] = {}
        for key, url in (("competitions", self.competitions_url), ("tournaments", self.tournaments_url)):
            if not url:
                continue
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            result[key] = response.text
        return result

    def _extract_next_data(self, html: str) -> dict[str, Any] | None:
        """Intenta extraer __NEXT_DATA__ si la página lo incluye."""
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        if not match:
            return None
        try:
            data = json.loads(match.group(1))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def _count_next_flight_chunks(self, html: str) -> int:
        """Cuenta cuántos chunks de Next.js App Router (__next_f.push) aparecen en el HTML."""
        return len(re.findall(r"__next_f\.push\(", html))

    def _strip_html_text(self, html: str) -> str:
        """Limpia etiquetas <script>/<style> y HTML para inspeccionar texto visible."""
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"<[^>]+>", "\n", cleaned)
        lines = [re.sub(r"\s+", " ", line).strip() for line in cleaned.splitlines()]
        return "\n".join(line for line in lines if line)

    def extract_vps_ids(self, text: str) -> list[str]:
        """Busca identificadores VPS ID presentes en el contenido."""
        found = re.findall(r"VPS\s*ID[^A-Za-z0-9_-]{0,15}([A-Za-z0-9_-]{5,})", text, flags=re.IGNORECASE)
        seen: list[str] = []
        for item in found:
            clean = item.strip()
            if clean and clean not in seen:
                seen.append(clean)
        return seen

    def extract_roms(self, text: str) -> list[str]:
        """Busca identificadores ROM presentes en el contenido."""
        found = re.findall(r"\bROM[^A-Za-z0-9_.-]{0,15}([A-Za-z0-9_.-]{2,})", text, flags=re.IGNORECASE)
        seen: list[str] = []
        for item in found:
            clean = item.strip().lower()
            if clean and clean not in seen:
                seen.append(clean)
        return seen

    def diagnose_pages(self, pages: dict[str, str]) -> dict[str, Any]:
        """Genera un resumen diagnóstico de la estructura de ambas páginas."""
        summary: dict[str, Any] = {}
        combined_text: list[str] = []

        for name, html in pages.items():
            visible_text = self._strip_html_text(html)
            combined_text.append(visible_text)
            next_data = self._extract_next_data(html)
            interesting_lines = [
                line for line in visible_text.splitlines()
                if any(k in line.lower() for k in ("vps", "rom", "competition", "tournament", "rank", "score", "pt", "sunday"))
            ]
            summary[name] = {
                "bytes": len(html),
                "has_next_data": next_data is not None,
                "next_data_keys": list(next_data.keys()) if isinstance(next_data, dict) else [],
                "next_flight_chunks": self._count_next_flight_chunks(html),
                "vps_ids": self.extract_vps_ids(visible_text),
                "roms": self.extract_roms(visible_text),
                "sample_lines": interesting_lines[:20],
            }

        full_visible = "\n".join(combined_text)
        summary["all_vps_ids"] = self.extract_vps_ids(full_visible)
        summary["all_roms"] = self.extract_roms(full_visible)
        return summary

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