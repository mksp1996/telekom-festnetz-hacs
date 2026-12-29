"""UI config flow."""
import hashlib
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv

from .api import Address, CaptchaRequired, TelekomError, async_check
from .const import DOMAIN, DEFAULT_INTERVAL


class TelekomConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        values = user_input or {}
        if user_input is not None:
            clean = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            try:
                address = Address(**{k: clean[k] for k in (
                    "postcode", "city", "street", "house_number")},
                    house_number_suffix=clean.get("house_number_suffix", ""),
                    district=clean.get("district", ""))
            except ValueError:
                errors["base"] = "invalid_address"
            else:
                key = "|".join(str(x).casefold() for x in (
                    address.postcode, address.city, address.street,
                    address.house_number, address.house_number_suffix, address.district))
                await self.async_set_unique_id(hashlib.sha256(key.encode()).hexdigest())
                self._abort_if_unique_id_configured()
                try:
                    await async_check(address)
                except CaptchaRequired:
                    errors["base"] = "captcha_required"
                except TelekomError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=clean["name"] or "Telekom Festnetz", data=clean)
        schema = vol.Schema({
            vol.Required("name", default=values.get("name", "Telekom Festnetz")): cv.string,
            vol.Required("postcode", default=values.get("postcode", "")): cv.string,
            vol.Required("city", default=values.get("city", "")): cv.string,
            vol.Required("street", default=values.get("street", "")): cv.string,
            vol.Required("house_number", default=values.get("house_number", "")): cv.string,
            vol.Optional("house_number_suffix", default=values.get("house_number_suffix", "")): cv.string,
            vol.Optional("district", default=values.get("district", "")): cv.string,
            vol.Required("interval", default=values.get("interval", DEFAULT_INTERVAL)): vol.All(
                vol.Coerce(int), vol.Range(min=6, max=168)),
            vol.Required("bandwidth_unit", default=values.get("bandwidth_unit", "raw")): vol.In(["raw", "kbit/s", "Mbit/s"]),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
