package integration

import (
	"math"
	"testing"
)

func TestR30RejectsPredecessor(t *testing.T) {
	for name, mutate := range map[string]func(*Snapshot){
		"oldMaterial":       func(s *Snapshot) { s.States[1].Layer.MaterialID = "foreign" },
		"oldDamageNaN":      func(s *Snapshot) { s.States[1].Damage = math.NaN() },
		"oldBrokenJoint":    func(s *Snapshot) { s.Joints = nil },
		"oldAnchor":         func(s *Snapshot) { s.States[1].Layer.AnchorIDs[0] = "foreign" },
		"oldHiddenDisabled": func(s *Snapshot) { s.States[1].Layer.MechanicallyActive = false },
	} {
		t.Run(name, func(t *testing.T) {
			p, prev, skin, a := fixture()
			q := clone(prev)
			q.Frame = 1
			skin.Source.Frame = 1
			mutate(&prev)
			if e := validate(p, q, &prev, skin, a); e == nil {
				t.Error("accepted invalid predecessor")
			}
		})
	}
}
