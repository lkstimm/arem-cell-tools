import unittest
import numpy as np
import trimesh as tm
from datum_keepout import touches,evaluate

class Tests(unittest.TestCase):
 def setUp(self):
  self.box=tm.creation.box(extents=[10.,10.,10.])
  self.q=dict(scope='test',frame=['frame'],datums=[dict(id='fins',parts=['cooler'],limit=.4)],
   keepouts=[{'id':'air','from':['cooler'],'side':'+Z','length':10,'margin':.1}])
  self.ms={'frame':self.box,'cooler':self.box.copy().apply_translation([0,0,10])}
 def test_offset(self):
  self.assertTrue(evaluate(self.ms,self.q)['pass'])
  self.ms['cooler'].apply_translation([0,1,0])
  self.assertEqual(evaluate(self.ms,self.q)['errors'],['fins'])
 def test_obstruction(self):
  self.ms['cover']=self.box.copy().apply_scale(.1).apply_translation([0,0,20])
  self.assertEqual(evaluate(self.ms,self.q)['errors'],['air'])
 def test_other_direction(self):
  self.q['keepouts'][0]['side']='-Z'
  self.assertEqual(evaluate(self.ms,self.q)['volumes']['air']['blocking'],['frame'])
 def test_box_inside(self):
  self.assertTrue(touches(self.box,[[-1,-1,-1],[1,1,1]]))
 def test_open_triangle(self):
  m=tm.Trimesh([[0,0,0],[1,0,0],[0,1,0]],[[0,1,2]])
  self.assertFalse(touches(m,[[.8,.8,-1],[1,1,1]]))
  self.assertTrue(touches(m,[[.1,.1,-1],[.2,.2,1]]))
 def test_datum_missing(self):
  del self.ms['cooler']
  with self.assertRaises(ValueError):evaluate(self.ms,self.q)
