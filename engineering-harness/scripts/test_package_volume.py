from package_volume import box,compare
import unittest
class TestEnvelope(unittest.TestCase):
 def test_extents(self):
  q=box(dict(screen=[[-10,0,9],[5,11,45]],plate=[[0,-40,-55],[90,60,-50]]))
  self.assertEqual(q['liters'],1)
  self.assertEqual(q['xyz_extrema'][0][0],'screen')
 def test_worst(self):
  z=lambda a,b:dict(poses={'0':dict(liters=a),'90':dict(liters=b)})
  self.assertFalse(compare(z(12,10),z(6,5.1),.5)['pass'])
  self.assertTrue(compare(z(12,10),z(6,5),.5)['pass'])
 def test_pairing(self):
  with self.assertRaises(ValueError):compare(dict(poses={'0':1}),dict(poses={}),.5)
