"""Known-answer fixtures using independent displacements and force branches."""
import copy
import math
import unittest

if __package__:
    from . import preload as p
else:
    import preload as p

GRID=[40.,45.,50.]
HISTORY=[[[x,x+1,x+2],[x-1,x,x+1]] for x in range(5)]


class PreloadTests(unittest.TestCase):
    def test_slack_threshold_and_energy(self):
        for d,forces,work in [(-5.,[0.,0.,.1],.25),(0.,[0.,.1,.2],1.),
                              (5.,[.1,.2,.3],2.)]:
            line=p.line(GRID,d)
            for x,y in zip(line,forces,strict=True):
                self.assertAlmostEqual(x,y)
            result=p.contrast(GRID,HISTORY[-1],p.forecast(HISTORY[:-1]),d)
            self.assertAlmostEqual(result["line_forward_work_mj"],work)
            # Independent integration is exact since the kink lies on a node.
            self.assertAlmostEqual(sum((x+y)*2.5 for x,y in zip(line,line[1:])),work)
            self.assertAlmostEqual(result["target_loop_mj"],10.)

    def test_offset_blind_spot(self):
        slack,zero,taut=p.evaluate(GRID,HISTORY)["fifth_cycle"]
        self.assertAlmostEqual(taut["initial_force_n"],.1)
        self.assertAlmostEqual(taut["stored_at_start_mj"],.25)
        self.assertAlmostEqual(taut["ignore_offset_exact_history_mae_n"],.1)
        self.assertAlmostEqual(zero["ignore_offset_exact_history_mae_n"],0.)
        self.assertAlmostEqual(slack["ignore_offset_exact_history_mae_n"],.2/3)
        for t in (slack,zero,taut):
            self.assertAlmostEqual(t["target_loop_mj"],10.)
            self.assertAlmostEqual(t["model_mae_n"]["latest"],1.)

    def test_holdout_and_pooling(self):
        control=p.evaluate(GRID,HISTORY)["forecasts"]
        changed=copy.deepcopy(HISTORY)
        changed[-1][0][1]+=100
        adverse=p.evaluate(GRID,changed)["forecasts"]
        self.assertEqual(control[:-1],adverse[:-1])
        self.assertEqual(control[-1]["predicted_mj"],adverse[-1]["predicted_mj"])
        self.assertNotEqual(control[-1]["observed_mj"],adverse[-1]["observed_mj"])
        self.assertEqual(control[-1]["predicted_mj"]["pooled"],0.)
        self.assertEqual(control[-1]["mae_n"]["cumulative"],2.5)
        self.assertEqual(control[-1]["mae_n"]["latest"],1.)

    def test_latest_can_be_worse(self):
        changed=copy.deepcopy(HISTORY)
        changed[2]=copy.deepcopy(HISTORY[0])
        score=p.evaluate(GRID,changed)["forecasts"][1]["mae_n"]
        self.assertGreater(score["latest"],score["cumulative"])

    def test_reject_unsupported_inputs(self):
        with self.assertRaises(ValueError):
            p.forecast(HISTORY)
        for x,d in [([1.,2.],5.),([8.,9.],2.),([8.,8.],0.),([8.,math.inf],0.),
                    ([10.,9.],0.),([8.,9.],False)]:
            with self.assertRaises(ValueError):
                p.line(x,d)
        for bad in (([1.,2.],[3.,4.]),([math.nan,0.,0.],[0.]*3)):
            with self.assertRaises(ValueError):
                p.evaluate(GRID,HISTORY[:4]+[bad])
