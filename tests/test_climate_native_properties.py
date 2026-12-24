"""Tests for Home Assistant native temperature properties in the climate entity."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.components.climate.const import HVACAction, HVACMode
from homeassistant.const import UnitOfTemperature

from custom_components.kia_uvo.climate import HyundaiKiaCarClimateControlSwitch


def _entity(
    *,
    unit: str = "°C",
    air_temperature: float = 20.0,
    set_temp: float = 22.0,
    air_control_is_on: bool = True,
) -> HyundaiKiaCarClimateControlSwitch:
    entity = HyundaiKiaCarClimateControlSwitch.__new__(
        HyundaiKiaCarClimateControlSwitch
    )
    entity.vehicle = SimpleNamespace(
        _air_temperature_unit=unit,
        air_temperature=air_temperature,
        air_control_is_on=air_control_is_on,
        defrost_is_on=False,
        back_window_heater_is_on=False,
        steering_wheel_heater_is_on=False,
    )
    entity.climate_config = SimpleNamespace(set_temp=set_temp)
    return entity


def test_climate_uses_native_temperature_properties() -> None:
    entity = _entity()

    assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS
    assert entity.native_current_temperature == 20.0
    assert entity.native_target_temperature == 22.0
    assert entity.hvac_mode == HVACMode.HEAT
    assert entity.hvac_action == HVACAction.HEATING
    assert (entity.min_temp, entity.max_temp) == (14, 30)


def test_climate_fahrenheit_bounds_and_off_state() -> None:
    entity = _entity(
        unit="°F",
        air_temperature=70.0,
        set_temp=70.0,
        air_control_is_on=False,
    )

    assert entity.native_temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert (entity.min_temp, entity.max_temp) == (62, 82)
    assert entity.hvac_mode == HVACMode.OFF
    assert entity.hvac_action == HVACAction.OFF
