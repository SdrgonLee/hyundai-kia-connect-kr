"""Regression tests for transient status failures and remote start result."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.const import (
    CONF_PASSWORD,
    CONF_PIN,
    CONF_REGION,
    CONF_USERNAME,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed
from hyundai_kia_connect_api import ClimateRequestOptions, Token, Vehicle

from custom_components.kia_uvo import coordinator as coordinator_module
from custom_components.kia_uvo.const import (
    CONF_BRAND,
    CONF_TOKEN,
    DOMAIN,
    RemoteStartStatus,
)
from custom_components.kia_uvo.coordinator import (
    HyundaiKiaConnectDataUpdateCoordinator,
)
from custom_components.kia_uvo.sensor import (
    RemoteStartResultSensor,
    async_setup_entry,
)

VEHICLE_ID = "vehicle-1"


class FakeConfigEntries:
    """Minimal config-entry registry for coordinator tests."""

    def async_update_entry(self, entry, *, data=None):
        if data is not None:
            entry.data = data


class FakeConfigEntry:
    """Minimal config entry used by the coordinator."""

    def __init__(self) -> None:
        self.data = {
            CONF_REGION: 10,
            CONF_BRAND: 2,
            CONF_USERNAME: "",
            CONF_PASSWORD: "",
            CONF_PIN: "",
            CONF_TOKEN: None,
        }
        self.options = {}
        self.unique_id = "entry-unique-id"
        self.entry_id = "entry-id"
        self.pref_disable_polling = False
        self.unload_callbacks = []

    def async_on_unload(self, callback) -> None:
        self.unload_callbacks.append(callback)


class FakeHass:
    """Minimal Home Assistant object with inline executor jobs."""

    def __init__(self) -> None:
        self.config = SimpleNamespace(language="en")
        self.data = {}
        self.is_stopping = False
        self.config_entries = FakeConfigEntries()
        self.loop = None

    async def async_add_executor_job(self, func, *args):
        return func(*args)


class FakeVehicleManager:
    """Controllable vehicle manager for polling and action tests."""

    def __init__(self, **_kwargs) -> None:
        self.region = 10
        self.brand = 2
        self.geocode_api_enable = False
        self.geocode_api_use_email = False
        self.token = Token(
            access_token="secret-access-token",
            refresh_token="secret-refresh-token",
            user_id="account-user-id",
        )
        vehicle = Vehicle()
        vehicle.id = VEHICLE_ID
        vehicle.name = "Abandde N Line"
        vehicle.odometer = (100, "km")
        vehicle.daily_stats = []
        self.vehicles = {VEHICLE_ID: vehicle}

        self.token_error: Exception | None = None
        self.cached_error: Exception | None = None
        self.force_error: Exception | None = None
        self.force_selected_error: Exception | None = None
        self.start_error: Exception | None = None
        self.confirmation_error: Exception | None = None
        self.odometer_on_success: int | None = None
        self.force_calls = 0
        self.cached_calls = 0
        self.start_calls = 0
        self.state_during_send: dict | None = None

    def check_and_refresh_token(self) -> None:
        if self.token_error is not None:
            raise self.token_error

    def check_and_force_update_vehicles(self, _interval: int) -> None:
        self.force_calls += 1
        if self.force_error is not None:
            raise self.force_error
        self._apply_update()

    def update_all_vehicles_with_cached_state(self) -> None:
        self.cached_calls += 1
        if self.cached_error is not None:
            raise self.cached_error
        self._apply_update()

    def _apply_update(self) -> None:
        if self.odometer_on_success is not None:
            self.vehicles[VEHICLE_ID].odometer = (
                self.odometer_on_success,
                "km",
            )

    def start_climate(self, _vehicle_id: str, _options: ClimateRequestOptions) -> str:
        self.start_calls += 1
        if self.state_during_send is not None:
            assert self.state_during_send["state"] == RemoteStartStatus.REQUESTING
            assert self.state_during_send["success"] is None
        if self.start_error is not None:
            raise self.start_error
        return "action-1"


def _make_coordinator(
    *,
    options: dict | None = None,
    vm: FakeVehicleManager | None = None,
) -> tuple[HyundaiKiaConnectDataUpdateCoordinator, FakeHass, FakeVehicleManager]:
    hass = FakeHass()
    entry = FakeConfigEntry()
    if options:
        entry.options = options
    manager = vm or FakeVehicleManager()
    with (
        patch.object(coordinator_module, "VehicleManager", return_value=manager),
        patch("homeassistant.helpers.frame.report_usage"),
    ):
        coordinator = HyundaiKiaConnectDataUpdateCoordinator(hass, entry)
    coordinator.config_entry = entry
    return coordinator, hass, manager


@pytest.mark.asyncio
async def test_repeated_status_failures_keep_last_good_state_available() -> None:
    coordinator, hass, manager = _make_coordinator(
        options={
            "no_force_refresh_hour_start": 0,
            "no_force_refresh_hour_finish": 24,
        }
    )
    hass.loop = asyncio.get_running_loop()

    manager.odometer_on_success = 123
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert manager.vehicles[VEHICLE_ID].odometer == 123

    manager.cached_error = RuntimeError(
        "Hyundai Korea API temporarily unavailable (recentcarstatus_ccs2.do): HTTP 500"
    )
    for _ in range(3):
        await coordinator.async_refresh()
        assert coordinator.last_update_success is True
        assert manager.vehicles[VEHICLE_ID].odometer == 123
        assert (
            coordinator.last_api_error["message"]
            == "Hyundai Korea API temporarily unavailable "
            "(recentcarstatus_ccs2.do): HTTP 500"
        )

    # No extra retry/backoff interval was introduced; regular polling remains.
    assert coordinator.update_interval == dt.timedelta(minutes=30)
    assert coordinator._retry_after is None

    manager.cached_error = None
    manager.odometer_on_success = 150
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert manager.vehicles[VEHICLE_ID].odometer == 150


@pytest.mark.asyncio
async def test_force_update_failure_falls_back_and_keeps_previous_state(
    monkeypatch,
) -> None:
    coordinator, hass, manager = _make_coordinator(
        options={
            "no_force_refresh_hour_start": 13,
            "no_force_refresh_hour_finish": 18,
        }
    )
    hass.loop = asyncio.get_running_loop()
    fixed_now = dt.datetime(2026, 12, 26, 12, 0, tzinfo=dt.UTC)
    monkeypatch.setattr(coordinator_module.dt_util, "now", lambda: fixed_now)

    manager.odometer_on_success = 200
    await coordinator.async_refresh()
    assert manager.vehicles[VEHICLE_ID].odometer == 200
    assert manager.force_calls == 1

    manager.force_error = RuntimeError("recentcarstatus_ccs2.do HTTP 500")
    manager.odometer_on_success = 999
    manager.cached_error = None
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert coordinator.last_api_error["context"] == "force_update"
    assert manager.vehicles[VEHICLE_ID].odometer == 999

    manager.force_error = RuntimeError("force HTTP 500")
    manager.cached_error = RuntimeError("cached HTTP 500")
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert coordinator.last_api_error["context"] == "cached_update"
    assert manager.vehicles[VEHICLE_ID].odometer == 999


@pytest.mark.asyncio
async def test_initial_failure_still_fails_and_token_failure_keeps_state() -> None:
    coordinator, _hass, manager = _make_coordinator(
        options={
            "no_force_refresh_hour_start": 0,
            "no_force_refresh_hour_finish": 24,
        }
    )
    manager.cached_error = RuntimeError("status HTTP 500")

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    manager.cached_error = None
    manager.odometer_on_success = 300
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True

    manager.token_error = RuntimeError("token refresh HTTP 500")
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert manager.vehicles[VEHICLE_ID].odometer == 300
    assert coordinator.last_api_error["context"] == "token_refresh"


@pytest.mark.asyncio
async def test_remote_start_success_updates_sensor_in_place(
    monkeypatch,
) -> None:
    coordinator, hass, manager = _make_coordinator()
    hass.loop = asyncio.get_running_loop()
    vehicle = manager.vehicles[VEHICLE_ID]
    sensor = RemoteStartResultSensor(coordinator, vehicle)

    assert sensor.native_value == RemoteStartStatus.IDLE
    assert sensor.extra_state_attributes == {
        "action": None,
        "success": None,
        "error": None,
        "detail": None,
        "occurred_at": None,
    }

    manager.state_during_send = {
        "state": RemoteStartStatus.REQUESTING,
        "success": None,
    }

    async def _confirmed(_vehicle_id: str, _action_id: str) -> None:
        assert coordinator.remote_start_result(VEHICLE_ID)["state"] == "요청 중"

    monkeypatch.setattr(coordinator, "async_await_action_and_refresh", _confirmed)

    await coordinator.async_start_climate(VEHICLE_ID, ClimateRequestOptions())

    attrs = sensor.extra_state_attributes
    assert sensor.native_value == RemoteStartStatus.SUCCESS
    assert attrs["action"] == "start_climate"
    assert attrs["success"] is True
    assert attrs["error"] is None
    assert attrs["detail"]
    assert attrs["occurred_at"]
    assert manager.start_calls == 1


@pytest.mark.asyncio
async def test_remote_start_failure_exposes_http_error_and_redacts_token() -> None:
    coordinator, hass, manager = _make_coordinator()
    hass.loop = asyncio.get_running_loop()
    sensor = RemoteStartResultSensor(coordinator, manager.vehicles[VEHICLE_ID])
    manager.start_error = RuntimeError(
        "Hyundai Korea API temporarily unavailable (engine_ccs2.do): "
        "HTTP 500 Bearer secret-access-token"
    )

    with pytest.raises(HomeAssistantError):
        await coordinator.async_start_climate(VEHICLE_ID, ClimateRequestOptions())

    attrs = sensor.extra_state_attributes
    assert sensor.native_value == RemoteStartStatus.FAILED
    assert attrs["action"] == "start_climate"
    assert attrs["success"] is False
    assert "HTTP 500" in attrs["error"]
    assert "engine_ccs2.do" in attrs["error"]
    assert "<redacted>" in attrs["error"]
    assert "secret-access-token" not in attrs["error"]
    assert attrs["detail"]
    assert attrs["occurred_at"]


@pytest.mark.asyncio
async def test_remote_start_confirmation_failure_is_recorded(
    monkeypatch,
) -> None:
    coordinator, hass, manager = _make_coordinator()
    hass.loop = asyncio.get_running_loop()
    sensor = RemoteStartResultSensor(coordinator, manager.vehicles[VEHICLE_ID])

    async def _confirmation_failure(_vehicle_id: str, _action_id: str) -> None:
        raise RuntimeError("confirmation poll HTTP 500")

    monkeypatch.setattr(
        coordinator,
        "async_await_action_and_refresh",
        _confirmation_failure,
    )

    await coordinator.async_start_climate(VEHICLE_ID, ClimateRequestOptions())

    attrs = sensor.extra_state_attributes
    assert sensor.native_value == RemoteStartStatus.FAILED
    assert attrs["success"] is False
    assert "confirmation poll HTTP 500" in attrs["error"]
    assert "차량 결과 확인" in attrs["detail"]


@pytest.mark.asyncio
async def test_sensor_platform_adds_one_remote_start_result_entity() -> None:
    coordinator, hass, _manager = _make_coordinator()
    entry = FakeConfigEntry()
    hass.data = {DOMAIN: {entry.unique_id: coordinator}}
    added = []

    def _add_entities(entities) -> None:
        added.extend(entities)

    await async_setup_entry(hass, entry, _add_entities)

    result_entities = [
        entity for entity in added if isinstance(entity, RemoteStartResultSensor)
    ]
    assert len(result_entities) == 1
    entity = result_entities[0]
    assert entity.unique_id == f"{DOMAIN}_{VEHICLE_ID}_remote_start_result"
    assert entity.translation_key == "remote_start_result"

    strings_path = Path(__file__).parents[1] / "custom_components/kia_uvo/strings.json"
    strings = json.loads(strings_path.read_text(encoding="utf-8"))
    assert (
        strings["entity"]["sensor"]["remote_start_result"]["name"]
        == "Remote start result"
    )
