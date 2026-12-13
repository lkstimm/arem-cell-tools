import unittest
import trimesh as tm
import numpy as np
from datum_keepout import evaluate
from fastener_check import stations
class Tests(unittest.TestCase):
 def test_both_faces(self):
  for sign,t in [('+Z',1),('-Z',-1)]:
   ms={'frame':tm.creation.box([6,6,6]),'fin':tm.creation.box([2,2,2])}
   spec=dict(frame=['frame'],scope='test',datums=[dict(id='fin',parts=['fin'],limit=.2,recess_min_mm=2,normal=sign)],keepouts=[])
   self.assertTrue(evaluate(ms,spec)['pass'])
   ms['fin'].apply_translation([0,0,t*.1])
   self.assertEqual(evaluate(ms,spec)['errors'],['fin protrusion'])
 def test_port(self):
  ms={'socket':tm.creation.box([2,2,2]),'object':tm.creation.box([1,1,1]).apply_translation([0,3,2])}
  spec=dict(frame=['socket'],scope='test',datums=[],keepouts=[{'id':'plug','from':['socket'],'side':'+Z','length':3,'center':[0,3,0]}])
  self.assertEqual(evaluate(ms,spec)['errors'],['plug'])
 def test_vote(self):
  ms={'shank':tm.creation.cylinder(1,10),'nut':tm.creation.box([6,6,4])}
  p=stations(np.zeros(3),np.array([0.,0.,1.]),np.array([-5.,5.]),1,ms)
  for z,k in p:self.assertEqual(k,['nut'] if 3<z<7 else [])
