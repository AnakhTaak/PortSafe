from dataclasses import dataclass
from datetime import datetime, timezone
from math import atan2, cos, degrees, radians, sin, sqrt
from threading import RLock
from uuid import uuid4, uuid5

from app.models.domain import Vessel, VesselObservation
from app.providers.interfaces import SimulationScenarioProvider
from app.repositories.interfaces import VesselObservationRepository, VesselsRepository

KNOT_TO_METERS_PER_SECOND = 0.514444
EARTH_RADIUS_METERS = 6_371_000
DATA_SOURCE = "portsafe-dynamic-simulation"


@dataclass(frozen=True)
class MotionState:
    vessel: Vessel
    route: tuple[tuple[float, float], ...]
    segment_index: int
    segment_fraction: float
    base_speed: float
    speed_phase: float


def _distance_meters(
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    lon1, lat1 = map(radians, start)
    lon2, lat2 = map(radians, end)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    haversine = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * atan2(sqrt(haversine), sqrt(1 - haversine))


def _bearing_degrees(
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    lon1, lat1 = map(radians, start)
    lon2, lat2 = map(radians, end)
    delta_lon = lon2 - lon1
    east = sin(delta_lon) * cos(lat2)
    north = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(delta_lon)
    return (degrees(atan2(east, north)) + 360) % 360


def _project_onto_route(
    position: tuple[float, float],
    route: tuple[tuple[float, float], ...],
) -> tuple[int, float]:
    lon, lat = position
    scale_x = cos(radians(lat))
    best: tuple[float, int, float] | None = None
    for index, (start, end) in enumerate(zip(route, route[1:])):
        start_x = start[0] * scale_x
        start_y = start[1]
        delta_x = (end[0] - start[0]) * scale_x
        delta_y = end[1] - start[1]
        length_squared = delta_x * delta_x + delta_y * delta_y
        fraction = 0.0 if length_squared == 0 else (
            ((lon * scale_x - start_x) * delta_x + (lat - start_y) * delta_y)
            / length_squared
        )
        fraction = min(1.0, max(0.0, fraction))
        projected = (start_x + fraction * delta_x, start_y + fraction * delta_y)
        distance_squared = (
            (lon * scale_x - projected[0]) ** 2 + (lat - projected[1]) ** 2
        )
        candidate = (distance_squared, index, fraction)
        if best is None or candidate < best:
            best = candidate
    return (best[1], best[2]) if best is not None else (0, 0.0)


class SimulationEngine:
    def __init__(
        self,
        vessels_repository: VesselsRepository,
        observation_repository: VesselObservationRepository,
        scenario_provider: SimulationScenarioProvider,
        interval_seconds: float = 5.0,
    ) -> None:
        self._vessels_repository = vessels_repository
        self._observation_repository = observation_repository
        self._scenario_provider = scenario_provider
        self.interval_seconds = interval_seconds
        self._lock = RLock()
        self._states: dict[str, MotionState] | None = None
        self._run_id = uuid4()
        self._tick_index = 0
        self.last_updated: datetime | None = None

    def _create_states(self, vessels: list[Vessel]) -> dict[str, MotionState]:
        states: dict[str, MotionState] = {}
        for vessel in vessels:
            route = self._scenario_provider.route_for(vessel.id)
            segment_index, segment_fraction = _project_onto_route(
                vessel.position,
                route,
            ) if len(route) > 1 else (0, 0.0)
            states[vessel.id] = MotionState(
                vessel=vessel,
                route=route,
                segment_index=segment_index,
                segment_fraction=segment_fraction,
                base_speed=vessel.speed_knots,
                speed_phase=sum(ord(char) for char in vessel.id) % 31,
            )
        return states

    def _initial_states(self) -> dict[str, MotionState]:
        return self._create_states(self._vessels_repository.list_vessels())

    def _advance_state(self, state: MotionState, tick_index: int) -> MotionState:
        vessel = state.vessel
        if vessel.status in {"At anchor", "Moored"} or len(state.route) < 2:
            return state

        speed = max(
            0.1,
            state.base_speed + 0.35 * sin(tick_index * 0.43 + state.speed_phase),
        )
        distance_left = speed * KNOT_TO_METERS_PER_SECOND * self.interval_seconds
        segment_index = state.segment_index
        segment_fraction = state.segment_fraction
        route = state.route

        while distance_left > 0:
            start = route[segment_index]
            end = route[segment_index + 1]
            segment_length = _distance_meters(start, end)
            if segment_length == 0:
                segment_index = (segment_index + 1) % (len(route) - 1)
                segment_fraction = 0.0
                continue
            available = segment_length * (1 - segment_fraction)
            if distance_left < available:
                segment_fraction += distance_left / segment_length
                distance_left = 0
            else:
                distance_left -= available
                segment_index = (segment_index + 1) % (len(route) - 1)
                segment_fraction = 0.0

        start = route[segment_index]
        end = route[segment_index + 1]
        position = (
            start[0] + (end[0] - start[0]) * segment_fraction,
            start[1] + (end[1] - start[1]) * segment_fraction,
        )
        heading = _bearing_degrees(start, end)
        return MotionState(
            vessel=vessel.model_copy(
                update={
                    "position": position,
                    "heading": heading,
                    "speed_knots": speed,
                }
            ),
            route=route,
            segment_index=segment_index,
            segment_fraction=segment_fraction,
            base_speed=state.base_speed,
            speed_phase=state.speed_phase,
        )

    def _make_observations(
        self,
        states: dict[str, MotionState],
        tick_index: int,
        recorded_at: datetime,
    ) -> list[VesselObservation]:
        return [
            VesselObservation(
                position_id=uuid5(
                    self._run_id,
                    f"{tick_index}:{vessel_id}",
                ),
                vessel=state.vessel,
                recorded_at=recorded_at,
                data_source=DATA_SOURCE,
            )
            for vessel_id, state in sorted(states.items())
        ]

    @staticmethod
    def _utc_now(value: datetime | None) -> datetime:
        recorded_at = value or datetime.now(timezone.utc)
        if recorded_at.tzinfo is None or recorded_at.utcoffset() is None:
            raise ValueError("Simulation timestamps must include a timezone.")
        return recorded_at.astimezone(timezone.utc)

    def step(self, recorded_at: datetime | None = None) -> list[VesselObservation]:
        timestamp = self._utc_now(recorded_at)
        with self._lock:
            current = self._states if self._states is not None else self._initial_states()
            next_index = self._tick_index + 1
            advanced = {
                vessel_id: self._advance_state(state, next_index)
                for vessel_id, state in current.items()
            }
            observations = self._make_observations(
                advanced,
                next_index,
                timestamp,
            )
            self._observation_repository.insert_many(observations)
            self._states = advanced
            self._tick_index = next_index
            self.last_updated = timestamp
            return observations

    def reset(self, recorded_at: datetime | None = None) -> list[VesselObservation]:
        timestamp = self._utc_now(recorded_at)
        with self._lock:
            self._run_id = uuid4()
            self._tick_index = 0
            reset_states = self._create_states(
                self._scenario_provider.initial_vessels()
            )
            observations = self._make_observations(reset_states, 0, timestamp)
            self._observation_repository.insert_many(observations)
            self._states = reset_states
            self._tick_index = 0
            self.last_updated = timestamp
            return observations
