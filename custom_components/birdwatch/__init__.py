"""Birdwatch: draw labelled bounding boxes on camera snapshots.

Provides the `birdwatch.annotate` service used by the bird-classification
automation: it takes a source image, a list of detections (species,
confidence, normalized [x1, y1, x2, y2] box) and writes an annotated copy.
Directories and placeholder images are created at setup so Local file
cameras can be pointed at the outputs immediately.
"""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv

_LOGGER = logging.getLogger(__name__)

DOMAIN = "birdwatch"

RAW_DIR = Path("/media/birdwatch")
OUT_DIR = Path("/config/www/birdwatch")
SLUGS = ("backyard", "cest_chic")

SPECIES_COLORS = {
    "chicken": "#f39c12",
    "cockatoo": "#3498db",
    "other_bird": "#9b59b6",
}
DEFAULT_COLOR = "#e74c3c"

ANNOTATE_SCHEMA = vol.Schema(
    {
        vol.Required("source"): cv.string,
        vol.Required("output"): cv.string,
        vol.Required("detections"): vol.All(cv.ensure_list, [dict]),
    }
)


def _placeholder(path: Path, text: str) -> None:
    if path.exists():
        return
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (640, 360), "#2c3e50")
    draw = ImageDraw.Draw(img)
    draw.text((20, 170), text, fill="#ecf0f1")
    img.save(path, "JPEG")


def _setup_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for slug in SLUGS:
        _placeholder(RAW_DIR / f"{slug}_raw.jpg", f"waiting for {slug} motion")
        _placeholder(OUT_DIR / f"{slug}_annotated.jpg", f"no {slug} detections yet")


def _annotate(source: str, output: str, detections: list[dict]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    src = Path(source)
    if not src.is_file():
        raise HomeAssistantError(f"Source image not found: {source}")
    out = Path(output)
    allowed = (RAW_DIR, OUT_DIR)
    if not any(out.is_relative_to(base) for base in allowed):
        raise HomeAssistantError(f"Output must be under {RAW_DIR} or {OUT_DIR}")

    img = Image.open(src).convert("RGB")
    draw = ImageDraw.Draw(img)
    width, height = img.size
    try:
        font = ImageFont.load_default(size=max(14, height // 30))
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()

    for det in detections:
        box = det.get("box") or []
        if len(box) != 4:
            _LOGGER.warning("Skipping detection without a 4-value box: %s", det)
            continue
        x1, y1, x2, y2 = (float(v) for v in box)
        if x2 <= 1.5 and y2 <= 1.5:  # normalized coordinates
            x1, x2 = x1 * width, x2 * width
            y1, y2 = y1 * height, y2 * height
        x1, x2 = sorted((max(0, x1), min(width, x2)))
        y1, y2 = sorted((max(0, y1), min(height, y2)))
        species = str(det.get("species", "bird"))
        color = SPECIES_COLORS.get(species, DEFAULT_COLOR)
        label = species.replace("_", " ")
        if (conf := det.get("confidence")) is not None:
            label += f" {float(conf):.0%}"
        line = max(2, height // 200)
        draw.rectangle([x1, y1, x2, y2], outline=color, width=line)
        text_box = draw.textbbox((0, 0), label, font=font)
        text_h = text_box[3] - text_box[1] + 6
        text_y = y1 - text_h if y1 >= text_h else y1
        draw.rectangle(
            [x1, text_y, x1 + text_box[2] + 8, text_y + text_h], fill=color
        )
        draw.text((x1 + 4, text_y + 2), label, fill="white", font=font)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=90)
    _LOGGER.info("Annotated %s detections onto %s", len(detections), output)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.async_add_executor_job(_setup_dirs)

    async def handle_annotate(call: ServiceCall) -> None:
        await hass.async_add_executor_job(
            _annotate,
            call.data["source"],
            call.data["output"],
            call.data["detections"],
        )

    hass.services.async_register(
        DOMAIN, "annotate", handle_annotate, schema=ANNOTATE_SCHEMA
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.services.async_remove(DOMAIN, "annotate")
    return True
