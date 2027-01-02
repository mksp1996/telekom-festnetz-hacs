"""Guided setup with postal code, city and street suggestions."""
import asyncio
import hashlib
import re

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .address_lookup import Suggestions, async_lookup
from .api import Address, CaptchaRequired, TelekomError, async_check
from .const import DOMAIN, DEFAULT_INTERVAL


def _choice(options):
    """Offer search results, but allow a manually entered value."""
    if not options:
        return cv.string
    return SelectSelector(SelectSelectorConfig(
        options=list(options), mode=SelectSelectorMode.DROPDOWN, custom_value=True,
    ))


def _required(key, value):
    return vol.Required(key, default=value) if value is not None else vol.Required(key)


def _address(values):
    return Address(**{key: values[key] for key in (
        "postcode", "city", "street", "house_number")},
        house_number_suffix=values.get("house_number_suffix", ""),
        district=values.get("district", ""))


def _address_unique_id(address):
    # Config-entry ID (and therefore device/entity IDs) stays independent
    # of this address fingerprint, which is only used to prevent duplicates.
    key = "|".join(str(x).casefold() for x in (
        address.postcode, address.city, address.street,
        address.house_number, address.house_number_suffix, address.district))
    return hashlib.sha256(key.encode()).hexdigest()


def _address_schema(values, street, street_options=(), reconfigure=False):
    schema = {
        vol.Required("name", default=values.get("name", "Telekom Festnetz")): cv.string,
        vol.Required("postcode", default=values["postcode"]): cv.string,
        vol.Required("city", default=values["city"]): cv.string,
        _required("street", street): _choice(street_options),
        vol.Required("house_number", default=values.get("house_number", "")): cv.string,
        vol.Optional("house_number_suffix", default=values.get("house_number_suffix", "")): cv.string,
        vol.Optional("district", default=values.get("district", "")): cv.string,
        vol.Optional("notify_improvements", default=values.get("notify_improvements", False)): bool,
        vol.Required("interval", default=values.get("interval", DEFAULT_INTERVAL)): vol.All(
            vol.Coerce(int), vol.Range(min=6, max=168)),
    }
    if reconfigure:
        schema[vol.Optional("search_suggestions", default=False)] = bool
    return vol.Schema(schema)


class TelekomConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 3

    def __init__(self):
        self._values = {}
        self._cities = ()
        self._streets = ()
        self._street_prefix = ""

    async def _lookup(self, postcode, city="", prefix=""):
        try:
            return await async_lookup(async_get_clientsession(self.hass), postcode, city, prefix)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            # Suggestions are optional; the ordinary address check still works.
            return Suggestions()

    async def async_step_user(self, user_input=None):
        errors = {}
        values = user_input or {}
        if user_input is not None:
            postcode = values["postcode"].strip()
            if not re.fullmatch(r"[0-9]{5}", postcode):
                errors["postcode"] = "invalid_postcode"
            else:
                self._values = {"name": values["name"].strip(), "postcode": postcode}
                result = await self._lookup(postcode)
                self._cities = result.cities
                self._streets = ()
                self._street_prefix = ""
                # The provider may return only a subset for a shared PLZ.
                # A single suggested city is prefilled but can always be corrected.
                if len(result.cities) == 1:
                    self._values["city"] = result.cities[0]
                return await self.async_step_location()

        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=vol.Schema({
                vol.Required("name", default=values.get("name", "Telekom Festnetz")): cv.string,
                vol.Required("postcode", default=values.get("postcode", "")): cv.string,
            }),
        )

    async def async_step_location(self, user_input=None):
        errors = {}
        if user_input is not None:
            city = user_input["city"].strip()
            prefix = user_input.get("street_prefix", "").strip()
            if not city:
                errors["city"] = "invalid_address"
            else:
                self._values["city"] = city
                self._street_prefix = prefix
                result = await self._lookup(self._values["postcode"], city, prefix)
                self._streets = result.streets
                return await self.async_step_address()

        city_value = (user_input or {}).get("city", self._values.get("city"))
        if city_value is None and not self._cities:
            city_value = ""
        return self.async_show_form(
            step_id="location", errors=errors,
            description_placeholders={"postcode": self._values["postcode"]},
            data_schema=vol.Schema({
                _required("city", city_value): _choice(self._cities),
                vol.Optional("street_prefix", default=(user_input or {}).get("street_prefix", "")): cv.string,
            }),
        )

    async def async_step_address(self, user_input=None):
        errors = {}
        values = self._values.copy()
        if user_input is not None:
            clean = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            values.update(clean)
            try:
                address = _address(values)
            except ValueError:
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(_address_unique_id(address))
                self._abort_if_unique_id_configured()
                try:
                    await async_check(address)
                except CaptchaRequired:
                    errors["base"] = "captcha_required"
                except TelekomError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=values["name"] or "Telekom Festnetz", data=values)

        street = values.get("street")
        if street is None:
            exact = next((s for s in self._streets if s.casefold() == self._street_prefix.casefold()), None)
            if exact:
                street = exact
            elif len(self._streets) == 1 and self._street_prefix:
                street = self._streets[0]
            elif not self._streets:
                street = self._street_prefix
        # The final form remains fully editable even if the lookup was incomplete.
        # If a changed postal code/city fails verification, don't display stale suggestions.
        street_options = self._streets if (
            values["postcode"] == self._values["postcode"] and values["city"] == self._values["city"]
        ) else ()
        if not street_options and street is None:
            street = ""
        return self.async_show_form(
            step_id="address", data_schema=_address_schema(values, street, street_options), errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Edit the existing address and reload without replacing its entry."""
        entry = self._get_reconfigure_entry()
        values = dict(entry.data)
        values["name"] = entry.title
        errors = {}
        if user_input is not None:
            clean = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items() if k != "search_suggestions"}
            values.update(clean)
            if user_input.get("search_suggestions"):
                postcode = values.get("postcode", "")
                if not re.fullmatch(r"[0-9]{5}", postcode):
                    errors["postcode"] = "invalid_postcode"
                else:
                    self._reconfigure_values = values
                    self._cities = (await self._lookup(postcode)).cities
                    if postcode != entry.data["postcode"] and len(self._cities) == 1:
                        values["city"] = self._cities[0]
                    return await self.async_step_reconfigure_location()
                return self.async_show_form(step_id="reconfigure",
                    data_schema=_address_schema(values, values.get("street", ""), reconfigure=True), errors=errors)
            try:
                address = _address(values)
            except (KeyError, ValueError):
                errors["base"] = "invalid_address"
            else:
                unique_id = _address_unique_id(address)
                existing = await self.async_set_unique_id(unique_id)
                # The same address is valid when editing its own entry, but
                # never overwrite a different existing address configuration.
                if existing is not None and existing.entry_id != entry.entry_id:
                    errors["base"] = "duplicate_address"
                else:
                    try:
                        await async_check(address)
                    except CaptchaRequired:
                        errors["base"] = "captcha_required"
                    except TelekomError:
                        errors["base"] = "cannot_connect"
                    else:
                        return self.async_update_reload_and_abort(
                            entry, unique_id=unique_id, title=values["name"] or "Telekom Festnetz",
                            data_updates=values, reason="reconfigure_successful",
                        )

        return self.async_show_form(
            step_id="reconfigure", data_schema=_address_schema(values, values.get("street", ""), reconfigure=True),
            errors=errors,
        )

    async def async_step_reconfigure_location(self, user_input=None):
        values = self._reconfigure_values
        if user_input is not None and user_input["city"].strip():
            values["city"] = user_input["city"].strip()
            prefix = user_input.get("street_prefix", "").strip()
            self._streets = (await self._lookup(values["postcode"], values["city"], prefix)).streets
            if len(self._streets) == 1 and prefix:
                values["street"] = self._streets[0]
            elif prefix:
                values["street"] = prefix
            return await self.async_step_reconfigure_address()
        return self.async_show_form(step_id="reconfigure_location", data_schema=vol.Schema({
            vol.Required("city", default=values.get("city", "")): _choice(self._cities),
            vol.Optional("street_prefix", default=values.get("street", "")): cv.string,
        }), errors={"city": "invalid_address"} if user_input is not None else {})

    async def async_step_reconfigure_address(self, user_input=None):
        values = self._reconfigure_values
        if user_input is not None:
            # Final submission uses the same validated save path as direct editing.
            return await self.async_step_reconfigure({**values, **user_input})
        return self.async_show_form(step_id="reconfigure_address",
                                    data_schema=_address_schema(values, values.get("street", ""), self._streets))
