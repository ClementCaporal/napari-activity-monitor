from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """A rule for filtering events based on their name and source."""

    pattern: str
    exact: bool = False  # if true, the pattern must match exactly; if false, the pattern is a regex
    allow: bool = True

    def matches(self, event_name: str) -> bool:
        """Return True if the rule matches the event name."""
        if self.exact:
            return self.pattern == event_name
        else:
            return re.search(self.pattern, event_name) is not None

    @classmethod
    def from_dict(cls, data: dict) -> Rule:
        """Create a Rule from a dictionary."""
        return cls(
            pattern=data['pattern'],
            exact=data.get('exact', False),
            allow=data.get('allow', True),
        )


class Preset:
    """A preset for filtering events based on their name and source."""

    name: str
    rules: tuple[Rule, ...] = ()
    description: str = ''

    def __init__(
        self, name: str, rules: Iterable[Rule] = (), description: str = ''
    ):
        self.name = name
        self.rules = tuple(rules)
        self.description = description

    @classmethod
    def from_dict(cls, data: dict) -> Preset:
        """Create a Preset from a dictionary."""
        return cls(
            name=data['name'],
            rules=tuple(
                Rule.from_dict(rule) for rule in data.get('rules', [])
            ),
            description=data.get('description', ''),
        )


BUILTIN_PRESETS: dict[str, Preset] = {
    'All': Preset(
        name='All',
        rules=(Rule(pattern='.*', exact=False, allow=True),),
        description='A preset that allows all events.',
    ),
    'Quiet': Preset(
        name='Quiet',
        rules=(
            Rule(pattern='.*', exact=False, allow=True),
            Rule(pattern='cursor.*', exact=False, allow=False),
            Rule(pattern='viewer.status', exact=False, allow=False),
            Rule(pattern='viewer.mouse_over_canvas', exact=False, allow=False),
            Rule(pattern='canvas.size', exact=False, allow=False),
            Rule(pattern='scale_factor', exact=False, allow=False),
            Rule(pattern='thumbnail', exact=False, allow=False),
            Rule(pattern='highlight', exact=False, allow=False),
            Rule(pattern='labels_update', exact=False, allow=False),
            Rule(pattern='_extent_augmented', exact=False, allow=False),
            Rule(pattern='set_data', exact=False, allow=False),
            Rule(pattern='features', exact=False, allow=False),
        ),
        description='A preset that block noisy events',
    ),
    'Navigation': Preset(
        name='Navigation',
        rules=(
            Rule(pattern='camera', exact=False, allow=True),
            Rule(pattern='dims.point', exact=True, allow=True),
            Rule(pattern='dims.current_step', exact=True, allow=True),
            Rule(pattern='dims.ndisplay', exact=True, allow=True),
            Rule(pattern='dims.order', exact=True, allow=True),
            Rule(pattern='cursor.position', exact=True, allow=True),
        ),
        description='A preset for filtering navigation events.',
    ),
    'Editing': Preset(
        name='Editing',
        rules=(
            Rule(pattern='layer.*.data', exact=False, allow=True),
            Rule(pattern='layer.*.set_data', exact=False, allow=True),
            Rule(pattern='layer.*.features', exact=False, allow=True),
            Rule(pattern='layer.*.paint', exact=False, allow=True),
            Rule(pattern='layer.*.labels_update', exact=False, allow=True),
        ),
        description='A preset for filtering editing events.',
    ),
    'None': Preset(
        name='None',
        rules=(),
        description='A preset that allows no events.',
    ),
}


@dataclass(frozen=True)
class EventFilter:
    """A preset plus manual overrides. Immutable: edits return a new filter."""

    preset: Preset
    overrides: tuple[Rule, ...] = ()

    def __init__(
        self, preset: Preset | str = 'Quiet', overrides: Iterable[Rule] = ()
    ):
        if isinstance(preset, str):
            preset = BUILTIN_PRESETS[preset]
        object.__setattr__(self, 'preset', preset)
        object.__setattr__(self, 'overrides', tuple(overrides))

    @property
    def name(self) -> str:
        """Return the name of the preset."""
        return self.preset.name

    @property
    def rules(self) -> tuple[Rule, ...]:
        """Return the rules of the preset plus the overrides."""
        return self.preset.rules + self.overrides

    def matches(self, key: str) -> bool:
        """Last matching rule wins; no match means excluded."""
        for rule in reversed(self.rules):
            if rule.matches(key):
                return rule.allow
        return False

    def select(self, keys: Iterable[str]) -> list[str]:
        """Return the keys accepted by this filter, in input order."""
        return [key for key in keys if self.matches(key)]

    def add_filter(
        self, pattern: str, exact: bool = False, allow: bool = True
    ) -> EventFilter:
        """Return a new filter with the given rule added."""
        return self.add_override(Rule(pattern, exact, allow))

    def add_override(self, rule: Rule) -> EventFilter:
        kept = tuple(
            r
            for r in self.overrides
            if not (rule.exact and r.exact and r.pattern == rule.pattern)
        )
        return EventFilter(self.preset, kept + (rule,))

    def add_overrides(self, rules: Iterable[Rule]) -> EventFilter:
        flt = self
        for rule in rules:
            flt = flt.add_override(rule)
        return flt
