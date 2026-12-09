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
