"""Asynchronous client for the Techem tenant portal."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

from aiohttp import ClientError, ClientSession

AUTHORITY = (
    "https://techemtenantportal.b2clogin.com/"
    "techemtenantportal.onmicrosoft.com/b2c_1a_signin/oauth2/v2.0"
)
B2C_ORIGIN = "https://techemtenantportal.b2clogin.com"
API_BASE = "https://mieter.techem.de/api/v1"
CLIENT_ID = "e2c8cff8-17bc-41c7-89b6-5bee13c7f556"
REDIRECT_URI = "https://mieter.techem.de/auth"
API_SCOPE = (
    "https://techemtenantportal.onmicrosoft.com/"
    "eedo-be-consumption-service/access_as_user"
)
SCOPES = f"{API_SCOPE} offline_access openid profile"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/134.0.0.0 Safari/537.36"
)
SETTINGS_PATTERN = re.compile(r"var SETTINGS = (\{.*?\});")
_LOGGER = logging.getLogger(__name__)
PERIOD_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
# Ask for ten years first; fall back to what the portal itself requests.
PERIOD_LIMITS = (120, 24)
# Older months are fetched once per start, the newest ones on every update.
REFRESHED_MONTHS = 3


class TechemError(Exception):
    """Base exception for Techem errors."""


class TechemAuthenticationError(TechemError):
    """Raised when authentication fails."""


class TechemConnectionError(TechemError):
    """Raised when the Techem service cannot be reached."""


class TechemResponseError(TechemError):
    """Raised for an unexpected response from Techem."""


class TechemNoUnitsError(TechemError):
    """Raised when no residential unit is assigned to the account."""


@dataclass(frozen=True, slots=True)
class TechemAccount:
    """Authenticated Techem account information."""

    user_id: str
    email: str
    name: str | None
    unit_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConsumptionRecord:
    """One monthly consumption value."""

    service: str
    unit: str
    amount: float
    status: str | None
    quality: float | None
    created_at: str | None


@dataclass(frozen=True, slots=True)
class ResidentialUnitData:
    """Monthly data for one residential unit."""

    unit_id: str
    period: str
    records: tuple[ConsumptionRecord, ...]

    def get_record(self, service: str, unit: str) -> ConsumptionRecord | None:
        """Return the matching consumption record."""
        return next(
            (
                record
                for record in self.records
                if record.service == service and record.unit == unit
            ),
            None,
        )


@dataclass(frozen=True, slots=True)
class UnitHistory:
    """All available months of one residential unit, oldest first."""

    months: tuple[ResidentialUnitData, ...]

    @property
    def latest(self) -> ResidentialUnitData:
        """Return the newest month."""
        return self.months[-1]


def _json_mapping(value: Any, context: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TechemResponseError(f"Unexpected {context} response")
    return value


def _decode_claims(token: str) -> dict[str, Any]:
    """Decode claims from a JWT received directly over TLS from Azure B2C."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError, TypeError, json.JSONDecodeError) as err:
        raise TechemAuthenticationError("Invalid identity token") from err
    if not isinstance(decoded, dict):
        raise TechemAuthenticationError("Invalid identity token claims")
    return decoded


class TechemApiClient:
    """Client for Techem's tenant portal API."""

    def __init__(self, session: ClientSession, email: str, password: str) -> None:
        self._session = session
        self._email = email.strip()
        self._password = password
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at = 0.0
        self._claims: dict[str, Any] = {}
        self._month_cache: dict[tuple[str, str], ResidentialUnitData | None] = {}
        self._auth_lock = asyncio.Lock()

    async def async_authenticate(self) -> TechemAccount:
        """Authenticate and return account information."""
        await self._async_ensure_token()
        return self.account

    async def async_close(self) -> None:
        """Release the dedicated HTTP session.

        Home Assistant owns the connector, so detach instead of closing.
        """
        self._session.detach()

    @property
    def account(self) -> TechemAccount:
        """Return information from the authenticated identity token."""
        if not self._claims:
            raise TechemAuthenticationError("Not authenticated")

        agreements = self._claims.get("rentalAgreements") or []
        if isinstance(agreements, str):
            agreements = [agreements]
        unit_ids = tuple(
            dict.fromkeys(
                agreement.split(";", maxsplit=1)[0]
                for agreement in agreements
                if isinstance(agreement, str) and agreement
            )
        )
        if not unit_ids:
            raise TechemNoUnitsError("No residential units assigned to this account")

        account_email = str(self._claims.get("email") or self._email)
        user_id = str(self._claims.get("sub") or account_email.casefold())
        name_value = self._claims.get("name")
        return TechemAccount(
            user_id=user_id,
            email=account_email,
            name=str(name_value) if name_value else None,
            unit_ids=unit_ids,
        )

    async def async_get_consumption_history(
        self,
    ) -> dict[str, UnitHistory]:
        """Fetch all available months for every residential unit."""
        account = await self.async_authenticate()
        result: dict[str, UnitHistory] = {}
        for unit_id in account.unit_ids:
            periods = await self._async_get_periods(unit_id)
            *older, latest = periods
            months: list[ResidentialUnitData] = []
            unreadable: list[str] = []
            error: TechemError | None = None
            for index, period in enumerate(older):
                key = (unit_id, period)
                if key in self._month_cache:
                    data = self._month_cache[key]
                else:
                    try:
                        data = await self._async_get_consumption(unit_id, period)
                    except TechemError as err:
                        unreadable.append(period)
                        error = err
                        if not isinstance(err, TechemResponseError):
                            continue
                        data = None
                    if index < len(older) - (REFRESHED_MONTHS - 1):
                        self._month_cache[key] = data
                if data is not None:
                    months.append(data)
            months.append(await self._async_get_consumption(unit_id, latest))
            _LOGGER.info(
                "Techem lists %d months (%s to %s), %d read",
                len(periods),
                periods[0],
                latest,
                len(months),
            )
            if unreadable:
                _LOGGER.warning(
                    "%d Techem months from %s to %s could not be read: %s",
                    len(unreadable),
                    unreadable[0],
                    unreadable[-1],
                    error,
                )
            result[unit_id] = UnitHistory(months=tuple(months))
        return result

    async def _async_ensure_token(self) -> str:
        if self._access_token and time.monotonic() < self._expires_at:
            return self._access_token

        async with self._auth_lock:
            if self._access_token and time.monotonic() < self._expires_at:
                return self._access_token
            if self._refresh_token:
                try:
                    await self._async_refresh_access_token()
                    assert self._access_token is not None
                    return self._access_token
                except TechemAuthenticationError:
                    self._refresh_token = None
            await self._async_password_login()
            assert self._access_token is not None
            return self._access_token

    async def _async_password_login(self) -> None:
        # Avoid a stale Azure B2C SSO cookie skipping the credential form.
        self._session.cookie_jar.clear()
        verifier = secrets.token_urlsafe(64)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        auth_url = f"{AUTHORITY}/authorize?{
            urlencode(
                {
                    'client_id': CLIENT_ID,
                    'response_type': 'code',
                    'redirect_uri': REDIRECT_URI,
                    'scope': SCOPES,
                    'state': state,
                    'code_challenge': challenge,
                    'code_challenge_method': 'S256',
                    'nonce': nonce,
                    'client_info': '1',
                }
            )
        }"

        try:
            async with self._session.get(
                auth_url, headers={"User-Agent": USER_AGENT}
            ) as response:
                page_url = str(response.url)
                page = await response.text()
                if response.status != 200:
                    raise TechemConnectionError(
                        f"Login page returned HTTP {response.status}"
                    )

            match = SETTINGS_PATTERN.search(page)
            if match is None:
                raise TechemResponseError("Login page format changed")
            try:
                raw_settings = json.loads(match.group(1))
            except json.JSONDecodeError as err:
                raise TechemResponseError("Invalid login settings") from err
            settings = _json_mapping(raw_settings, "login settings")
            hosts = _json_mapping(settings.get("hosts"), "login hosts")
            tenant_path = str(hosts.get("tenant", ""))
            policy = str(hosts.get("policy", ""))
            transaction = str(settings.get("transId", ""))
            csrf = str(settings.get("csrf", ""))
            api_name = str(settings.get("api", ""))
            if not all((tenant_path, policy, transaction, csrf, api_name)):
                raise TechemResponseError("Login settings are incomplete")

            login_headers = {
                "User-Agent": USER_AGENT,
                "Referer": page_url,
                "Origin": B2C_ORIGIN,
                "X-CSRF-TOKEN": csrf,
                "X-Requested-With": "XMLHttpRequest",
            }
            common_params = {"tx": transaction, "p": policy}
            async with self._session.post(
                f"{B2C_ORIGIN}{tenant_path}/SelfAsserted",
                params=common_params,
                headers=login_headers,
                data={
                    "request_type": "RESPONSE",
                    "signInName": self._email,
                    "password": self._password,
                },
            ) as response:
                login_body = await response.text()
                if response.status in (400, 401, 403):
                    raise TechemAuthenticationError("Invalid email or password")
                if response.status != 200:
                    raise TechemConnectionError(
                        f"Login returned HTTP {response.status}"
                    )
                if login_body:
                    try:
                        login_result = json.loads(login_body)
                    except json.JSONDecodeError:
                        login_result = None
                    if (
                        isinstance(login_result, Mapping)
                        and str(login_result.get("status", "200")) != "200"
                    ):
                        raise TechemAuthenticationError("Invalid email or password")

            async with self._session.get(
                f"{B2C_ORIGIN}{tenant_path}/api/{api_name}/confirmed",
                params={
                    "rememberMe": "false",
                    "csrf_token": csrf,
                    **common_params,
                },
                headers={"User-Agent": USER_AGENT, "Referer": page_url},
            ) as response:
                await response.read()
                redirect_url = str(response.url)
        except TechemError:
            raise
        except (ClientError, TimeoutError) as err:
            raise TechemConnectionError("Unable to connect to Techem login") from err

        query = dict(parse_qsl(urlsplit(redirect_url).query))
        returned_state = query.get("state")
        code = query.get("code")
        if (
            not returned_state
            or not hmac.compare_digest(returned_state, state)
            or not code
        ):
            raise TechemAuthenticationError("Login redirect validation failed")

        token_data = await self._async_token_request(
            {
                "client_id": CLIENT_ID,
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI,
                "scope": SCOPES,
                "code_verifier": verifier,
                "client_info": "1",
            }
        )
        self._set_tokens(token_data, expected_nonce=nonce)

    async def _async_refresh_access_token(self) -> None:
        assert self._refresh_token is not None
        token_data = await self._async_token_request(
            {
                "client_id": CLIENT_ID,
                "grant_type": "refresh_token",
                "refresh_token": self._refresh_token,
                "scope": SCOPES,
                "client_info": "1",
            }
        )
        self._set_tokens(token_data)

    async def _async_token_request(
        self, form_data: Mapping[str, str]
    ) -> Mapping[str, Any]:
        try:
            async with self._session.post(
                f"{AUTHORITY}/token",
                data=form_data,
                headers={"User-Agent": USER_AGENT},
            ) as response:
                try:
                    data = _json_mapping(await response.json(), "token")
                except (json.JSONDecodeError, ValueError) as err:
                    raise TechemResponseError("Invalid token response") from err
                if response.status in (400, 401, 403):
                    raise TechemAuthenticationError(
                        str(data.get("error_description") or "Authentication failed")
                    )
                if response.status != 200:
                    raise TechemConnectionError(
                        f"Token endpoint returned HTTP {response.status}"
                    )
                return data
        except TechemError:
            raise
        except (ClientError, TimeoutError) as err:
            raise TechemConnectionError("Unable to obtain Techem token") from err

    def _set_tokens(
        self, token_data: Mapping[str, Any], expected_nonce: str | None = None
    ) -> None:
        access_token = token_data.get("access_token")
        identity_token = token_data.get("id_token")
        if not isinstance(access_token, str) or not isinstance(identity_token, str):
            raise TechemAuthenticationError("Token response is incomplete")
        claims = _decode_claims(identity_token)
        if expected_nonce is not None:
            token_nonce = claims.get("nonce")
            if not isinstance(token_nonce, str) or not hmac.compare_digest(
                token_nonce, expected_nonce
            ):
                raise TechemAuthenticationError("Identity token nonce mismatch")

        self._access_token = access_token
        refresh_token = token_data.get("refresh_token")
        if isinstance(refresh_token, str):
            self._refresh_token = refresh_token
        try:
            expires_in = max(60, int(token_data.get("expires_in", 3600)))
        except (TypeError, ValueError):
            expires_in = 3600
        self._expires_at = time.monotonic() + expires_in - 60
        self._claims = claims

    async def _async_api_json(self, path: str) -> Mapping[str, Any]:
        for attempt in range(2):
            token = await self._async_ensure_token()
            try:
                async with self._session.get(
                    f"{API_BASE}/{path.lstrip('/')}",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "User-Agent": USER_AGENT,
                    },
                ) as response:
                    if response.status == 401 and attempt == 0:
                        self._access_token = None
                        self._expires_at = 0
                        continue
                    if response.status in (401, 403):
                        raise TechemAuthenticationError(
                            f"API authorization failed (HTTP {response.status})"
                        )
                    if response.status != 200:
                        raise TechemResponseError(
                            f"Techem API returned HTTP {response.status}"
                        )
                    try:
                        return _json_mapping(await response.json(), "API")
                    except (json.JSONDecodeError, ValueError) as err:
                        raise TechemResponseError("Invalid API response") from err
            except TechemError:
                raise
            except (ClientError, TimeoutError) as err:
                raise TechemConnectionError("Unable to connect to Techem API") from err
        raise TechemAuthenticationError("API authorization failed")

    async def _async_get_periods(self, unit_id: str) -> list[str]:
        encoded_unit = urlencode({"id": unit_id})[3:]
        path = f"consumptions/residential-units/{encoded_unit}/consumptions/periods"
        try:
            payload = await self._async_api_json(f"{path}?limit={PERIOD_LIMITS[0]}")
        except TechemResponseError:
            payload = await self._async_api_json(f"{path}?limit={PERIOD_LIMITS[1]}")
        periods = payload.get("data")
        if not isinstance(periods, list):
            raise TechemResponseError("Period list is missing")
        available = sorted(
            {
                item["period"]
                for item in periods
                if isinstance(item, Mapping)
                and isinstance(item.get("period"), str)
                and PERIOD_PATTERN.fullmatch(item["period"])
            }
        )
        if not available:
            raise TechemResponseError("No consumption periods available")
        return available

    async def _async_get_consumption(
        self, unit_id: str, period: str
    ) -> ResidentialUnitData:
        encoded_unit = urlencode({"id": unit_id})[3:]
        payload = await self._async_api_json(
            f"consumptions/residential-units/{encoded_unit}/consumptions/{period}"
        )
        raw_records = payload.get("data")
        if not isinstance(raw_records, list):
            raise TechemResponseError("Consumption list is missing")

        records: list[ConsumptionRecord] = []
        for item in raw_records:
            if not isinstance(item, Mapping):
                continue
            service = item.get("service")
            unit = item.get("unitOfMeasure")
            amount = item.get("amount")
            if not isinstance(service, str) or not isinstance(unit, str):
                continue
            if not isinstance(amount, (int, float)) or isinstance(amount, bool):
                continue
            quality = item.get("quality")
            records.append(
                ConsumptionRecord(
                    service=service,
                    unit=unit,
                    amount=float(amount),
                    status=str(item["status"]) if item.get("status") else None,
                    quality=(
                        float(quality)
                        if isinstance(quality, (int, float))
                        and not isinstance(quality, bool)
                        else None
                    ),
                    created_at=(
                        str(item["createdAt"]) if item.get("createdAt") else None
                    ),
                )
            )
        return ResidentialUnitData(
            unit_id=unit_id,
            period=period,
            records=tuple(sorted(records, key=lambda item: (item.service, item.unit))),
        )
