"""Independent generation process and incremental publication for Tower Lab."""

from furnishing.inventory import InventoryDecision

from multiprocessing import get_context
from multiprocessing.connection import Connection
from multiprocessing.synchronize import Event
from time import perf_counter

from tower_lab_model import GenerationFinished, Geometry, Playback, Settings, run_generation


def _generate(settings: Settings, output: Connection, cancelled: Event) -> None:
    start = perf_counter()
    try:
        result = run_generation(settings, output.send, output.send, cancelled.is_set)
        output.send(GenerationFinished(perf_counter() - start, result is None,
                                       placements=result.placements if result else None))
    except (BrokenPipeError, EOFError):
        # The viewer discarded this generation.
        pass
    except Exception as exc:
        if not cancelled.is_set():
            output.send(GenerationFinished(perf_counter() - start, False, str(exc)))
    finally:
        output.close()


class GenerationJob:
    def __init__(self, settings: Settings) -> None:
        # Spawn avoids inheriting the graphical application's SDL state.
        context = get_context("spawn")
        self.settings = settings
        self.cancelled = context.Event()
        self.input, output = context.Pipe(duplex=False)
        self.process = context.Process(target=_generate, args=(settings, output, self.cancelled), daemon=True)
        self.process.start()
        output.close()

    def poll(self, playback: Playback) -> GenerationFinished | None:
        """Consume a bounded number of messages, including any preserved prefix."""
        deadline = perf_counter() + .008
        while self.input.poll():
            try:
                message: Geometry | InventoryDecision | GenerationFinished = self.input.recv()
            except EOFError:
                return GenerationFinished(0.0, self.cancelled.is_set(),
                                          None if self.cancelled.is_set() else "Generation worker exited unexpectedly.")
            if isinstance(message, Geometry):
                playback.geometry = message
            elif isinstance(message, InventoryDecision):
                playback.inventory_history.append(message)
                if message.selected is not None:
                    playback.history.append(message)
            else:
                playback.complete = not message.cancelled and message.error is None
                if message.placements is not None:
                    playback.finish(message.placements)
                return message
            if perf_counter() >= deadline:
                break
        return None

    def dispose(self) -> None:
        """Release a discarded job. Ordinary cancellation is cooperative."""
        self.cancelled.set()
        self.input.close()
        self.process.join(timeout=.05)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join()
        self.process.close()

