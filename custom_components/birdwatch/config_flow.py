"""Config flow for Birdwatch (single instance, no options)."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

DOMAIN = "birdwatch"


class BirdwatchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single Birdwatch entry with no questions asked."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_create_entry(title="Birdwatch", data={})
