"""Health, damage and recovery for every fighter.

One small component keeps the numbers in one place: player, companions and
enemies all take damage the same way. Feel rules (flash, invulnerability) live
here; knockback and hitstop belong to the combat director.
"""

from __future__ import annotations

INVULN_TIME = 0.25
FLASH_TIME = 0.16
DOWNED_TIME = 8.0


class Health:
    __slots__ = ("maximum", "hp", "invuln", "flash", "downed", "revive_timer")

    def __init__(self, maximum: int) -> None:
        self.maximum = max(1, int(maximum))
        self.hp = self.maximum
        self.invuln = 0.0
        self.flash = 0.0
        self.downed = False
        self.revive_timer = 0.0

    # -- state ----------------------------------------------------------------
    @property
    def alive(self) -> bool:
        return self.hp > 0 and not self.downed

    @property
    def fraction(self) -> float:
        return self.hp / self.maximum

    def reset(self, full: bool = True) -> None:
        self.hp = self.maximum if full else max(1, self.maximum // 2)
        self.invuln = 0.0
        self.flash = 0.0
        self.downed = False
        self.revive_timer = 0.0

    # -- frame ----------------------------------------------------------------
    def tick(self, dt: float) -> None:
        if self.invuln > 0.0:
            self.invuln = max(0.0, self.invuln - dt)
        if self.flash > 0.0:
            self.flash = max(0.0, self.flash - dt)
        if self.downed:
            if self.revive_timer > 0.0:
                self.revive_timer = max(0.0, self.revive_timer - dt)
            if self.revive_timer == 0.0:
                self.reset(full=False)

    # -- damage ---------------------------------------------------------------
    def hurt(self, amount: int) -> bool:
        """Apply damage if vulnerable. Returns True when the hit landed."""
        if amount <= 0 or self.invuln > 0.0 or self.downed:
            return False
        self.hp = max(0, self.hp - int(amount))
        self.invuln = INVULN_TIME
        self.flash = FLASH_TIME
        if self.hp == 0:
            self.downed = True
            self.revive_timer = DOWNED_TIME
        return True

    def revive_now(self) -> bool:
        """Bring a downed fighter back at half health. Returns True if it did."""
        if not self.downed:
            return False
        self.reset(full=False)
        return True


# -- Dream and Tether resources (player only) ---------------------------------

MAX_DREAM = 3
MAX_TETHER = 100


class DreamAction:
    """One queued change from a Dreamreach session."""

    __slots__ = ("anchor_id", "action", "cost", "permanent", "data")

    def __init__(
        self,
        anchor_id: str,
        action: str,
        cost: int = 1,
        permanent: bool = True,
        data: dict | None = None,
    ) -> None:
        self.anchor_id = anchor_id
        self.action = action  # open, reveal, repair, read
        self.cost = cost
        self.permanent = permanent
        self.data = data or {}


class Dream:
    """Dream resource and the pending-change queue.

    Dream refills only by sleeping. Actions are queued during a Dreamreach
    and applied when the player wakes.
    """

    __slots__ = ("maximum", "current", "queue", "in_dream", "dream_map_id", "pending_actions")

    def __init__(self, maximum: int = MAX_DREAM) -> None:
        self.maximum = max(1, int(maximum))
        self.current = self.maximum
        self.queue: list[DreamAction] = []
        self.in_dream = False
        self.dream_map_id: str | None = None
        self.pending_actions: list[DreamAction] = []

    @property
    def fraction(self) -> float:
        return self.current / self.maximum

    def can_act(self) -> bool:
        return self.current > 0 and self.in_dream

    def spend(self, amount: int = 1) -> bool:
        amount = int(amount)
        if amount <= 0 or not self.in_dream or self.current < amount:
            return False
        self.current -= amount
        return True

    def refill(self) -> None:
        self.current = self.maximum

    def begin_dream(self, dream_map_id: str) -> None:
        if not dream_map_id:
            raise ValueError("dream_map_id must not be empty")
        if self.in_dream:
            raise RuntimeError("cannot begin a second Dreamreach before waking")
        self.in_dream = True
        self.dream_map_id = dream_map_id
        self.pending_actions = []

    def queue_action(self, action: DreamAction) -> bool:
        if not self.in_dream or not self.can_act():
            return False
        if any(queued.anchor_id == action.anchor_id for queued in self.pending_actions):
            return False
        if self.spend(action.cost):
            self.pending_actions.append(action)
            return True
        return False

    def wake(self) -> list[DreamAction]:
        """Return the queued actions to be applied, then clear dream state."""
        actions = self.pending_actions
        self.in_dream = False
        self.dream_map_id = None
        self.pending_actions = []
        return actions


class Tether:
    """Tether resource and the graded loss-of-control hooks.

    Tether starts at 100 and falls as the player gives themself to Nature.
    It recovers at camp, by talking to people, by being *known*.
    The party is mechanically what keeps the player themself.

    Loss-of-control thresholds:
    - 60: After a Dreamreach, the player walks two tiles on their own. Input locked for 1 s.
    - 40: A spell casts itself at the nearest enemy. No mana, no choice.
    - 20: Dialogue choices vanish for one line. The player says something they did not choose.
    - 10: Short sequences where Nature moves the player entirely and the player watches.
    - 0:  A scripted story event. Nature uses them. Never random, always written.
    """

    __slots__ = ("maximum", "current", "hooks_active")

    # Threshold -> (hook_name, description)
    THRESHOLDS = (
        (60, "autowalk", "The player walks two tiles on their own after a Dreamreach"),
        (40, "autocast", "A spell casts itself at the nearest enemy"),
        (20, "forced_line", "Dialogue choices vanish; the player speaks unbidden"),
        (10, "possession", "Nature moves the player entirely for a short sequence"),
        (0,  "scripted",  "A scripted story event — Nature uses them"),
    )

    def __init__(self, maximum: int = MAX_TETHER) -> None:
        self.maximum = max(1, int(maximum))
        self.current = self.maximum
        self.hooks_active: set[str] = set()

    @property
    def fraction(self) -> float:
        return self.current / self.maximum

    def spend(self, amount: int) -> None:
        amount = int(amount)
        if amount <= 0:
            return
        self.current = max(0, self.current - amount)
        self._update_hooks()

    def recover(self, amount: int) -> None:
        amount = int(amount)
        if amount <= 0:
            return
        self.current = min(self.maximum, self.current + amount)
        self._update_hooks()

    def set_value(self, value: int) -> None:
        self.current = max(0, min(self.maximum, value))
        self._update_hooks()

    def _update_hooks(self) -> None:
        self.hooks_active.clear()
        for threshold, hook_name, _ in self.THRESHOLDS:
            if self.current <= threshold:
                self.hooks_active.add(hook_name)

    def is_hook_active(self, hook_name: str) -> bool:
        return hook_name in self.hooks_active

    def next_threshold(self) -> tuple[int, str, str] | None:
        """Return the next threshold below current Tether."""
        for threshold, hook_name, desc in self.THRESHOLDS:
            if self.current > threshold:
                return (threshold, hook_name, desc)
        return None

    def threshold_crossed(self, old_value: int, new_value: int) -> list[str]:
        """Return hook names whose thresholds were crossed."""
        crossed = []
        for threshold, hook_name, _ in self.THRESHOLDS:
            if old_value > threshold >= new_value:
                crossed.append(hook_name)
        return crossed
