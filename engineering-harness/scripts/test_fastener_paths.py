"""Portable, disposable full-mesh controls and deliberately planted defects.

Run with python -B scripts/test_fastener_paths.py. No project data required.
"""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import trimesh as tr

if __package__:
    from . import fastener_paths as paths
    from .fastener_paths_geometry import radial_gap
else:
    import fastener_paths as paths
    from fastener_paths_geometry import radial_gap


class Paths(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(fixture.cleanup)
        self.meshes = Path(fixture.name)
        self.item = dict(stage='fit', kind='screw', head=[0., 0., 6.], axis=[0., 0., 1.],
                         seat='plate', mate='nut', drive='hex', tool_d=2.4, tool_length=60.,
                         handle_d=14., handle_length=60., hand_d=36., reserve_mm=.2,
                         seat_type='flat', seat_travel_mm=0., seat_gap_mm=0.)
        self.step = dict(id='fit', present=['bolt', 'plate', 'nut'], pose='installed', transforms={})
        self.plan = dict(revision='trial', stages=[self.step], items={'bolt': self.item})
        self.save('bolt', self.turned([[0., -2.5], [1.25, -2.5], [1.25, 3.5],
                                       [2.25, 3.5], [2.25, 6.], [0., 6.]]))
        self.annulus('plate', 1.5, 0., 3.5)
        self.annulus('nut', 1.30, -5., 0.)

    @staticmethod
    def turned(profile):
        return tr.creation.revolve(np.asarray(profile), sections=96)

    def save(self, name, mesh, *, closed=True):
        if closed:
            self.assertTrue(mesh.is_volume)
        mesh.export(self.meshes/(name+'.stl'))

    def annulus(self, name, inner, lo, hi):
        mesh = tr.creation.annulus(r_min=inner, r_max=8., height=hi-lo, sections=96)
        self.save(name, mesh.apply_translation([0, 0, (hi+lo)/2.]))

    def obstruction(self, name, centre, extent=(.2, .2, .2), *, present=True):
        mesh = tr.creation.box(extents=extent).apply_translation(centre)
        self.save(name, mesh)
        if present:
            self.step['present'].append(name)

    def run_case(self):
        result = paths.measure(self.meshes, self.plan)
        json.dumps(result, allow_nan=False)
        return result['bolt']

    def free(self):
        row = self.run_case()
        self.assertEqual(row['issues'], [])
        self.assertFalse(any(row['assembly'].values()), row['assembly'])
        return row

    def test_control_and_replay(self):
        row = self.free()
        self.assertEqual(row, self.run_case())
        self.assertTrue(row['seat']['contact'])
        self.assertEqual(row['seat']['samples'], 396)
        self.assertAlmostEqual(row['seat']['gap_mm'], 0.)
        self.assertAlmostEqual(row['profile']['radius'], 2.25, places=5)
        self.assertAlmostEqual(row['profile']['shaft'], 1.25, places=5)
        self.assertAlmostEqual(row['profile']['shoulder'], -2.5)
        self.assertFalse(any(row['service'].values()))

    def test_service_lid_blocks_after_installation(self):
        self.obstruction('lid', [0., 0., 16.], present=False)
        row = self.free()
        self.assertIn('lid', row['service']['head'])
        self.assertIn('lid', row['service']['tool'])
        self.assertIn('lid', row['service']['shaft'])

    def test_head_hit_when_driver_fits_and_fine_obstruction_between_stations(self):
        self.obstruction('lip', [2.15, 0., 12.222], (.025, .04, .003))
        row = self.run_case()
        self.assertIn('lip', row['assembly']['head'])
        self.assertFalse(row['assembly']['tool'])
        self.assertFalse(row['assembly']['shaft'])

    def test_shaft_and_tip_check_even_declared_partner(self):
        self.annulus('nut', 1., -5., 0.)
        row = self.run_case()
        self.assertIn('nut', row['assembly']['shaft'])
        self.assertGreater(row['details']['assembly']['overlaps_mm3']['nut'], 0.)
        self.assertNotIn('nut', row['assembly']['head'])
        self.annulus('nut', 1.3, -5., 0.)
        self.obstruction('bottom', [0., 0., -2.55], [5., 5., .2])
        row = self.run_case()
        self.assertIn('bottom', row['assembly']['shaft'])
        self.assertIn('bottom', row['details']['assembly']['tip'])

    def test_turned_tool_and_handle_and_hand_are_distinct(self):
        self.item['tool_d'] = 7.
        self.obstruction('blade', [3., 0., 20.])
        self.obstruction('handle', [5., 0., 68.])
        self.obstruction('hand', [15., 0., 100.])
        row = self.run_case()
        self.assertEqual(row['assembly']['head'], [])
        for channel, obstacle in [('tool', 'blade'), ('handle', 'handle'), ('hand', 'hand')]:
            self.assertEqual(row['assembly'][channel], [obstacle])

    def test_near_miss_preserves_measured_margin(self):
        self.obstruction('lip', [2.45, 0., 12.])
        row = self.run_case()
        self.assertFalse(any(row['assembly'].values()))
        self.assertTrue(any('reserve' in reason for reason in row['issues']))
        self.assertAlmostEqual(row['details']['assembly']['nearest']['head']['gap_mm'], .1, places=5)

    def test_rigid_pose_moves_datums_with_parts_and_reverses_for_service(self):
        self.obstruction('roof', [0., 0., 14.])
        turn = tr.transformations.rotation_matrix(np.pi/2, [0., 1., 0.])
        turn[:3, 3] = [4., 7., -9.]
        self.step['transforms'] = {n: turn.tolist() for n in ('nut', 'plate', 'bolt')}
        row = self.free()
        self.assertIn('roof', row['service']['tool'])
        self.assertTrue(row['seat']['contact'])
        self.plan['service'] = dict(self.step)
        row = self.free()
        self.assertFalse(any(row['service'].values()))
        self.step['transforms']['roof'] = turn.tolist()
        self.assertIn('roof', self.run_case()['assembly']['head'])

    def test_seat_gap_and_wrong_neighbour_never_count_as_bearing(self):
        self.annulus('plate', 1.5, 0., 3.2)
        self.annulus('washer', 1.5, 3.2, 3.5)
        self.step['present'].append('washer')
        row = self.run_case()
        self.assertFalse(row['seat']['contact'])
        self.assertAlmostEqual(row['seat']['gap_mm'], .30, places=5)
        self.assertIn('washer', row['assembly']['head'])
        self.assertTrue(any('seat gap' in reason for reason in row['issues']))

    def test_running_gap_preserved(self):
        self.annulus('plate', 1.5, 0., 3.2)
        self.item.update(kind='sleeve', seat_type='running', seat_gap_mm=.3)
        row = self.free()
        self.assertFalse(row['seat']['contact'])
        self.assertAlmostEqual(row['seat']['gap_mm'], .3, places=5)
        self.annulus('plate', 1.5, 0., 3.5)
        self.assertIn("running seat touches its support", self.run_case()['issues'])

    def cone(self):
        self.save('bolt', self.turned([[0., -2.5], [1.25, -2.5], [1.25, 3.5],
                                       [2.25, 4.5], [0., 4.5]]))
        self.save('plate', self.turned([[1.5, 0.], [8., 0.], [8., 4.8],
                                        [2.55, 4.8], [1.5, 3.75], [1.5, 0.]]))
        self.item.update(head=[0., 0., 4.5], seat_type='cone', seat_travel_mm=.301)

    def test_cone_working_face_and_free_approach(self):
        self.cone()
        row = self.free()
        self.assertGreater(row['seat']['rings'], 2)
        self.assertTrue(row['seat']['contact'])
        self.assertLess(row['details']['assembly']['nearest']['head_raw']['gap_mm'], .02)
        self.obstruction('chip', [2.2, 0., 4.6], [.15, .12, .05])
        self.assertIn('chip', self.run_case()['assembly']['head'])

    def test_declared_cone_can_still_block(self):
        self.cone()
        self.annulus('plate', 1.6, 0., 4.75)
        row = self.run_case()
        self.assertIn('plate', row['assembly']['head'])
        self.assertTrue(row['issues'])

    def test_straight_pin_stops_on_its_named_support(self):
        self.save('bolt', tr.creation.cylinder(radius=1.25, height=6., sections=64)
                  .apply_translation([0, 0, 3.]))
        self.item.update(kind='pin', seat='nut', mate='plate')
        self.save('nut', tr.creation.box(extents=[9., 9., 1.]).apply_translation([0, 0, -.5]))
        self.assertTrue(self.free()['seat']['contact'])

    def test_unknown_mesh_is_not_clearance(self):
        surface = tr.creation.box(extents=[.1, .1, .1]).apply_translation([2.45, 0., 7.])
        surface.update_faces(np.arange(len(surface.faces)-1))
        self.save('shell', surface, closed=False)
        self.step['present'].append('shell')
        row = self.run_case()
        self.assertTrue(any('shell' in x for x in row['issues']))

    def test_no_clearance_by_excluding_missing_ids(self):
        self.step['present'].append('absent')
        with self.assertRaises(ValueError):
            self.run_case()
        self.step['present'] = ['bolt', 'plate']
        with self.assertRaises(ValueError):
            self.run_case()

    def test_invalid_transforms_and_axial_datums_fail_closed(self):
        for factor in (-1., .9, float('nan')):
            bad = np.eye(4)
            bad[0, 0] = factor
            self.step['transforms'] = {'nut': bad.tolist()}
            with self.assertRaises(ValueError):
                self.run_case()
        self.step['transforms'] = {}
        for axis in ([0., 0., 0.], [0., 0., -1.], [0., float('nan'), 1.]):
            self.item['axis'] = axis
            with self.assertRaises(ValueError):
                self.run_case()

    def test_clipped_triangle_axis_piercing_and_sloped_gauge(self):
        triangle = np.array([[[-4., -3., 0.], [4., -3., 0.], [0., 3., 0.]]])
        self.assertAlmostEqual(radial_gap(triangle, -.1, .1, 1.)[0], -1.)
        ramp = np.array([[[-1., 1., 0.], [1., 1., 2.], [1., 2., 2.]]])
        gap, z = radial_gap(ramp, .8, 1.8, .4, .9)
        self.assertAlmostEqual(z, 1.+1./np.sqrt(3.))
        self.assertAlmostEqual(gap, np.sqrt(.75)-.5)


if __name__ == '__main__':
    unittest.main()
