import asyncio
import logging
from collections.abc import Awaitable, Callable

from app.models.domain import SimulationStatus, VesselObservation
from app.services.simulation_engine import SimulationEngine

logger = logging.getLogger(__name__)
ObservationPublisher = Callable[[list[VesselObservation]], Awaitable[None]]


class SimulationRuntime:
    def __init__(
        self,
        engine: SimulationEngine,
        interval_seconds: float,
        publish: ObservationPublisher,
    ) -> None:
        self._engine = engine
        self.interval_seconds = interval_seconds
        self._publish = publish
        self._running = False
        self._last_error: str | None = None
        self._stopping = False
        self._stop_event = asyncio.Event()
        self._operation_lock = asyncio.Lock()

    def status(self) -> SimulationStatus:
        return SimulationStatus(
            available=True,
            running=self._running,
            interval_seconds=self.interval_seconds,
            last_updated=self._engine.last_updated,
            last_error=self._last_error,
        )

    async def start(self) -> SimulationStatus:
        async with self._operation_lock:
            self._running = True
            self._last_error = None
            return self.status()

    async def pause(self) -> SimulationStatus:
        async with self._operation_lock:
            self._running = False
            return self.status()

    async def reset(self) -> SimulationStatus:
        async with self._operation_lock:
            try:
                observations = await asyncio.to_thread(self._engine.reset)
                await self._publish(observations)
            except Exception:
                self._last_error = "Simulation reset could not be persisted."
                logger.exception("Could not reset and persist the vessel simulation")
                raise
            self._last_error = None
            self._running = False
            return self.status()

    async def run_loop(self) -> None:
        while True:
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.interval_seconds,
                )
            except TimeoutError:
                pass
            if self._stopping:
                return
            if not self._running:
                continue
            async with self._operation_lock:
                if not self._running:
                    continue
                try:
                    observations = await asyncio.to_thread(self._engine.step)
                    await self._publish(observations)
                except Exception:
                    self._last_error = "Simulation update could not be persisted."
                    logger.exception("Could not persist a vessel simulation update")
                    continue
                self._last_error = None

    def stop(self) -> None:
        self._stopping = True
        self._running = False
        self._stop_event.set()
