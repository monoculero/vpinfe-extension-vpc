from __future__ import annotations

from typing import Any

from .client import DEFAULT_COMPETITIONS_URL, DEFAULT_TOURNAMENTS_URL, VPCClient, extract_game_identifiers

EXT_KEY = "vpc"

KEY_DISCORD_USER_ID = "discord_user_id"
KEY_DISCORD_USERNAME = "discord_username"
KEY_COMPETITIONS_URL = "competitions_url"
KEY_TOURNAMENTS_URL = "tournaments_url"


def register(ctx: Any) -> None:
    """Punto de entrada estándar de extensiones en VPinFE."""
    ctx.ui.settings([
        {"key": KEY_DISCORD_USER_ID, "type": "string", "default": ""},
        {"key": KEY_DISCORD_USERNAME, "type": "string", "default": ""},
        {"key": KEY_COMPETITIONS_URL, "type": "string", "default": DEFAULT_COMPETITIONS_URL},
        {"key": KEY_TOURNAMENTS_URL, "type": "string", "default": DEFAULT_TOURNAMENTS_URL},
    ])

    active_by_vps: dict[str, dict[str, Any]] = {}
    active_by_rom: dict[str, dict[str, Any]] = {}

    def build_client() -> VPCClient:
        return VPCClient(
            discord_user_id=str(ctx.config.get(KEY_DISCORD_USER_ID) or ""),
            discord_username=str(ctx.config.get(KEY_DISCORD_USERNAME) or ""),
            competitions_url=str(ctx.config.get(KEY_COMPETITIONS_URL) or DEFAULT_COMPETITIONS_URL),
            tournaments_url=str(ctx.config.get(KEY_TOURNAMENTS_URL) or DEFAULT_TOURNAMENTS_URL),
        )

    def vpc_info_for(game: Any) -> dict[str, Any] | None:
        """Aporta a cada mesa de VPinFE si está activa esta semana en VPC y tu posición."""
        vps_id, rom = extract_game_identifiers(game)
        if vps_id and vps_id in active_by_vps:
            return active_by_vps[vps_id]
        if rom and rom in active_by_rom:
            return active_by_rom[rom]
        return None

    ctx.entries.contribute(EXT_KEY, vpc_info_for)

    def refresh_events() -> None:
        """Consulta VPC y actualiza los mapas de mesas activas."""
        client = build_client()
        try:
            pages = client.fetch_raw_pages()
            ctx.logger.info("VPC consultado (%d fuentes obtenidas)", len(pages))
            # Aquí conectaremos el parser exacto de mesas activas y rankings en el siguiente paso
            ctx.entries.stale(EXT_KEY)
        except Exception as exc:
            ctx.logger.warning("No se pudieron actualizar las competiciones de VPC: %s", exc)

    # Si VPinFE expone ctx.ui.list de forma compatible, lo registramos sin bloquear el arranque
    if hasattr(ctx.ui, "list"):
        try:
            ctx.ui.list(
                "vpc_events",
                lambda: [],
                title="Virtual Pinball Chat",
                area="community",
            )
        except TypeError as exc:
            ctx.logger.debug("ctx.ui.list no aceptó esta firma inicial: %s", exc)

    refresh_events()