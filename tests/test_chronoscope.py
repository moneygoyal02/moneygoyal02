"""Offline contract tests for the instruments linked by the public profile."""
import datetime as dt
import re
import sys
import unittest
from unittest.mock import patch
from urllib.error import URLError
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import chronoscope as scope


class ChronoscopeTests(unittest.TestCase):
    def setUp(self):
        self.time = dt.datetime(2026, 12, 28, 0, 7, tzinfo=scope.IST)
        self.diary = {'2026-12-27': {'weather': [[0, 'FOG'], [22, 'RAIN'], [23, 'RAIN'], [23, 'DRIZZLE']],
                                     'temps': [0, 12, 10, 9]},
                      '2026-12-28': {'weather': [[0, 'CLEAR SKY']], 'temps': [42]}}

    def test_midnight_and_missing_samples(self):
        slots = scope.weather_tape(self.diary, self.time)
        self.assertEqual(len(slots), 24)
        self.assertEqual(slots[0]['at'].date(), (self.time - scope.HOUR).date())
        self.assertEqual(slots[0]['temp'], 0)
        self.assertEqual(slots[-1]['weather'], 'DRIZZLE')
        self.assertEqual((slots[-1]['temp'], slots[-1]['low'], slots[-1]['high']), (9, 9, 10))
        self.assertIsNone(slots[10]['temp'])
        self.assertNotIn(42, [s['temp'] for s in slots])
        *_, tracks = scope.traces(slots, 0, 0, 100, 100)
        self.assertEqual([len(run) for run in tracks], [1, 2])

    def test_mismatched_temperature_array_is_not_guessed(self):
        self.diary['2026-12-27']['temps'].pop()
        slots = scope.weather_tape(self.diary, self.time)
        self.assertFalse(any(s['n'] for s in slots))
        self.assertIn('No sample', scope.replay_card(slots, 0))
        self.assertIn('No reading was saved', scope.replay_page(slots, 0, 'test'))

    def test_future_stops_in_winter_and_summer(self):
        for now in (self.time, self.time.replace(month=6, hour=13)):
            stops = scope.dark_stops(now)
            self.assertEqual(len(stops), 6)
            times = [s['at'] for s in stops]
            self.assertTrue(all(a < b for a, b in zip([now, *times], times)))
            self.assertTrue(all(t.utcoffset() == dt.timedelta(hours=5, minutes=30) for t in times))
            for frame in stops:
                self.assertLessEqual(frame['sun_alt'], -12)
                self.assertIsNotNone(frame['target'])
                self.assertGreaterEqual(frame['stars'][frame['target']]['alt'], 10)
                self.assertTrue(all(0 < s['alt'] <= 90 for s in frame['stars'].values()))
                self.assertTrue(all(alt >= 0 for alt, az in frame['trail']))

    def test_overhead_map_orientation(self):
        self.assertEqual(scope.project(90, 217, 0, 0, 100), (0, 0))
        self.assertAlmostEqual(scope.project(0, 90, 0, 0, 100)[0], -100)
        self.assertAlmostEqual(scope.project(0, 0, 0, 0, 100)[1], -100)

    def test_known_sky(self):
        # USNO Celestial Navigation, Bathinda, 2026-12-28 20:30 UTC. Compare in the sky plane:
        # a tiny displacement near the zenith can correspond to several degrees of azimuth.
        import math
        sky = scope.sky
        jd = sky.julian_date(dt.datetime(2026, 12, 28, 20, 30, tzinfo=scope.UTC))
        pollux = next(star for star in sky.STARS if star[0] == 'POLLUX')
        for coords, hc, zn in ((sky.star_radec(pollux, jd), 86.53, 230.25),
                               (sky.moon_radec(jd), 41.57, 112.61)):
            alt, az = sky.alt_az(*coords, jd, scope.live.LAT, scope.live.LON)
            daz = (az - zn + 180) % 360 - 180
            self.assertLess(math.hypot(alt-hc, daz*math.cos(math.radians(hc))), .15)
        drift = sky.precess(80, 35, 2451545)
        self.assertAlmostEqual(drift[0], 80)
        self.assertAlmostEqual(drift[1], 35)
        for frame in scope.dark_stops(self.time):
            for alt, az in frame['planets'].values():
                self.assertTrue(0 < alt <= 90 and 0 <= az < 360)

    def test_archive_read_failures_do_not_restart_the_diary(self):
        with patch.object(scope.live, 'get', side_effect=URLError('offline')):
            with self.assertRaises(scope.live.LiveFileUnavailable):
                scope.live.load_live_file(None, 'diary.json', attempts=1)
        with patch.object(scope.live, 'load_live_file', return_value=None):
            with self.assertRaises(scope.live.LiveFileUnavailable):
                scope.live.update_diary('unit-test', {}, self.time, 0, [])
        with patch.object(scope.live, 'load_live_file', return_value='not json'):
            with self.assertRaises(ValueError):
                scope.live.update_diary('unit-test', {}, self.time, 0, [])

    def test_output_contract(self):
        views = scope.compile_views(self.diary, self.time)
        self.assertEqual(len(views), 94)
        self.assertEqual(views, scope.compile_views(self.diary, self.time.astimezone(dt.timezone.utc)))
        self.assertIn('not a weather forecast', views['sky.md'])
        self.assertIn('replay-24.md', views['replay.md'])
        for name, content in views.items():
            if name.endswith('.svg'):
                root = ET.fromstring(content)
                self.assertEqual(root.attrib['role'], 'img')
                self.assertIn('prefers-reduced-motion', content)
                self.assertNotIn('<script', content)
            else:
                self.assertIn('(max-width: 620px)', content)
                targets = re.findall(r'\]\(\./([^ )]+)\)', content)
                targets.extend(re.findall(r'(?:src|srcset)="\./([^"]+)"', content))
                for target in targets:
                    self.assertIn(urlsplit(target).path, views, msg=f'{name}: {target}')
        with self.assertRaises(ValueError):
            scope.compile_views(self.diary, self.time.replace(tzinfo=None))


if __name__ == '__main__':
    unittest.main()
