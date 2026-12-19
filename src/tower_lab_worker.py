"""Independent generation process and incremental publication for Tower Lab."""

from furnishing_experiment import Placement
from furnishing_inventory import InventoryDecision

from multiprocessing import get_context
from multiprocessing.connection import Connection
from multiprocessing.synchronize import Event
from time import perf_counter

from tower_lab_model import GenerationFinished, Geometry, ObservedDecision, Playback, Settings, alternative_frame, run_generation


def _generate(settings: Settings, output: Connection, cancelled: Event) -> None:
    start = perf_counter()
    try:
        result = run_generation(settings, output.send, output.send, cancelled.is_set, output.send)
        output.send(GenerationFinished(perf_counter() - start, result is None))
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
                message: Geometry | ObservedDecision | InventoryDecision | GenerationFinished = self.input.recv()
            except EOFError:
                return GenerationFinished(0.0, self.cancelled.is_set(),
                                          None if self.cancelled.is_set() else "Generation worker exited unexpectedly.")
            if isinstance(message, Geometry):
                playback.geometry = message
            elif isinstance(message, InventoryDecision):
                playback.inventory_history.append(message)
            elif isinstance(message, ObservedDecision):
                for array in (message.sites, message.values, message.rejected, message.orientation, message.pose_rejected, message.space_values, message.use_values):
                    if array is not None:
                        array.flags.writeable = False
                playback.history.append(message)
            else:
                playback.complete = not message.cancelled and message.error is None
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



def _alternative(geometry: Geometry, placed: tuple[Placement, ...], original: ObservedDecision,
                 size: tuple[int, int], output: Connection) -> None:
    try:
        output.send(alternative_frame(geometry, placed, original, size))
    except Exception as exc:
        output.send(str(exc))
    finally:
        output.close()


class AlternativeJob:
    """Reconstruct an unselected size in a disposable worker."""

    def __init__(self, playback: Playback, size: tuple[int, int]) -> None:
        assert playback.geometry is not None and playback.actual_current is not None
        self.position = playback.position
        self.size = size
        context = get_context("spawn")
        self.input, output = context.Pipe(duplex=False)
        self.process = context.Process(target=_alternative,
                                       args=(playback.geometry, playback.placements,
                                             playback.actual_current, size, output), daemon=True)
        self.process.start()
        output.close()

    def poll(self) -> ObservedDecision | str | None:
        if not self.input.poll():
            return None
        try:
            result: ObservedDecision | str = self.input.recv()
            if isinstance(result, ObservedDecision):
                for array in (result.sites, result.values, result.rejected, result.orientation,
                              result.pose_rejected, result.space_values, result.use_values):
                    if array is not None:
                        array.flags.writeable = False
            return result
        except EOFError:
            return "Alternative-size worker exited unexpectedly."

    def dispose(self) -> None:
        self.input.close()
        self.process.join(timeout=.02)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join()
        self.process.close()
