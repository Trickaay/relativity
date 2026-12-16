"""SDL subsystem ownership and the resource ledger.

Two rules this module exists to enforce:

* **Own only what you took.** A bridge embedded in a host application must not
  release a subsystem the host initialised, and must never call the
  process-global ``SDL_Quit`` — doing so tears SDL down behind the host, so
  closing a renderer or switching a scene breaks everything else in the process.
* **Balance what you create.** Every acquired resource is released exactly once;
  ``close()`` reports a live count of zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import sdl3


@dataclass
class SubsystemOwnership:
    """Tracks which SDL subsystems this bridge initialised itself."""
    took_video: bool = False

    def ensure_video(self) -> bool:
        """Take the video subsystem if it is not already up.

        ``SDL_CreateGPUDevice`` fails with "Video subsystem not initialized"
        unless video is already initialised, so this must happen first.
        Returns True when this object is now the owner.
        """
        if sdl3.SDL_WasInit(sdl3.SDL_INIT_VIDEO):
            return False
        if not sdl3.SDL_InitSubSystem(sdl3.SDL_INIT_VIDEO):
            raise RuntimeError("SDL_InitSubSystem(VIDEO): " + sdl3.SDL_GetError())
        self.took_video = True
        return True

    def release(self) -> None:
        """Release only the subsystem this object took, and only if it is up."""
        if self.took_video and sdl3.SDL_WasInit(sdl3.SDL_INIT_VIDEO):
            sdl3.SDL_QuitSubSystem(sdl3.SDL_INIT_VIDEO)
        self.took_video = False

    @property
    def video_owned_by_us(self) -> bool:
        return self.took_video


@dataclass
class ResourceLedger:
    """Create/release balance, keeping the handles so ``close()`` can free them."""
    handles: dict = field(default_factory=dict)
    created: int = 0
    released: int = 0
    log: list = field(default_factory=list)

    def acquire(self, kind: str, handle):
        self.created += 1
        self.handles.setdefault(kind, []).append(handle)
        self.log.append(("create", kind))
        return handle

    def release(self, kind: str, handle) -> None:
        self.released += 1
        bucket = self.handles.get(kind, [])
        if handle in bucket:
            bucket.remove(handle)
        if not bucket:
            self.handles.pop(kind, None)
        self.log.append(("release", kind))

    def live_of(self, kind: str) -> int:
        return len(self.handles.get(kind, []))

    @property
    def live_total(self) -> int:
        return sum(len(v) for v in self.handles.values())

    def summary(self) -> dict:
        return dict(created=self.created, released=self.released,
                    live_total=self.live_total,
                    live_by_kind={k: len(v) for k, v in self.handles.items()})
