import re

import pytest

from napari_activity_monitor._activity_filter import (
    EventFilter,
    Preset,
    Rule,
)


class TestRule:
    def test_exact_match(self):
        rule = Rule(pattern='viewer.dims.point', exact=True)

        assert rule.matches('viewer.dims.point')
        assert not rule.matches('viewer.dims.order')

    def test_regex_match(self):
        rule = Rule(pattern=r'layer\..*\.data')

        assert rule.matches('layer.image.data')
        assert rule.matches('layer.labels.data')
        assert not rule.matches('viewer.camera.zoom')

    def test_regex_search_matches_substring(self):
        rule = Rule(pattern='camera')

        assert rule.matches('viewer.camera.zoom')
        assert not rule.matches('viewer.dims.point')

    def test_allow_and_deny(self):
        allow_rule = Rule(pattern='.*', allow=True)
        deny_rule = Rule(pattern='.*', allow=False)

        assert allow_rule.allow is True
        assert deny_rule.allow is False

    def test_invalid_regex_raises_error(self):
        rule = Rule(pattern='[')

        with pytest.raises(re.error):
            rule.matches('some.event')


class TestPreset:
    def test_initialization(self):
        rules = [Rule(pattern='camera')]

        preset = Preset(
            name='custom',
            rules=rules,
            description='Custom preset',
        )

        assert preset.name == 'custom'
        assert preset.rules == tuple(rules)
        assert preset.description == 'Custom preset'


class TestEventFilter:
    def test_all_preset(self):
        event_filter = EventFilter()

        assert event_filter.name == 'Quiet'
        assert event_filter.matches('any.event')

    def test_navigation_preset_matches_collector_event_keys(self):
        event_filter = EventFilter('Navigation')

        assert event_filter.matches('camera.zoom')
        assert event_filter.matches('dims.point')
        assert event_filter.matches('dims.current_step')
        assert event_filter.matches('dims.ndisplay')
        assert event_filter.matches('dims.order')
        assert event_filter.matches('cursor.position')
        assert not event_filter.matches('viewer.dims.point')

    def test_custom_preset(self):
        preset = Preset(
            name='custom',
            rules=(Rule(pattern='camera'),),
        )
        event_filter = EventFilter(preset)

        assert event_filter.name == 'custom'
        assert event_filter.matches('viewer.camera.zoom')
        assert not event_filter.matches('viewer.dims.point')

    def test_rules_combines_preset_and_overrides(self):
        preset = Preset(
            name='custom',
            rules=(Rule(pattern='camera'),),
        )
        override = Rule(pattern='dims')

        event_filter = EventFilter(preset, overrides=(override,))

        assert event_filter.rules == (
            Rule(pattern='camera'),
            Rule(pattern='dims'),
        )
        assert event_filter.matches('viewer.camera.zoom')
        assert event_filter.matches('viewer.dims.point')

    def test_last_matching_rule_wins(self):
        preset = Preset(
            name='custom',
            rules=(
                Rule(pattern='.*', allow=True),
                Rule(pattern='camera', allow=False),
            ),
        )
        event_filter = EventFilter(preset)

        assert not event_filter.matches('viewer.camera.zoom')
        assert event_filter.matches('viewer.dims.point')

    def test_override_can_deny_event(self):
        event_filter = EventFilter('All').add_filter(
            pattern='camera',
            allow=False,
        )

        assert not event_filter.matches('viewer.camera.zoom')
        assert event_filter.matches('viewer.dims.point')

    def test_override_can_allow_event(self):
        event_filter = EventFilter('Navigation').add_filter(
            pattern='layer.*.data',
            allow=True,
        )

        assert event_filter.matches('layer.image.data')
        assert not event_filter.matches('layer.image.paint')

    def test_override_reverses_previous_rule(self):
        event_filter = (
            EventFilter('All')
            .add_filter('camera', allow=False)
            .add_filter('camera.zoom', allow=True)
        )

        assert event_filter.matches('viewer.camera.zoom')
        assert not event_filter.matches('viewer.camera.pan')

    def test_add_override(self):
        original = EventFilter('Navigation')
        updated = original.add_override(Rule(pattern='layer.image.data'))

        assert original is not updated
        assert not original.matches('layer.image.data')
        assert updated.matches('layer.image.data')

    def test_add_filter_does_not_mutate_original(self):
        original = EventFilter('Navigation')
        updated = original.add_filter('custom.event')

        assert not original.matches('custom.event')
        assert updated.matches('custom.event')

    def test_select_empty_iterable(self):
        event_filter = EventFilter('All')

        assert event_filter.select([]) == []
