// Package timeline validates ordered original-synthetic wearable snapshots against
// the R11 surface contract. It checks consistency, not physical accuracy or rights.
package timeline

import (
	"errors"
	"fmt"
	"math"
	"regexp"
	"slices"

	"scp.local/garment-anatomy-boundary-r11/boundary"
)

// Preserve the R30 wire fields. Revisions identify independently supplied inputs.
type Spec struct {
	ID, Material, Role, Mode, Anchor string
	AreaM2, ThicknessM, DensityKgM3  float64
}
type Joint struct {
	Inner, Outer, Mode          string
	ShearNPerM, ResistanceKPerW float64
}
type Plan struct {
	BodyRevision, GarmentRevision, Units string
	Specs                                []Spec
	Joints                               []Joint
}
type State struct {
	Layer                                          boundary.MaterialLayer
	Damage, StoredJ, SupplyJ, WorkJ, LossJ, SpillJ float64 // cumulative ledgers except stored
}
type Snapshot struct {
	BodyRevision, GarmentRevision, Units string
	Frame                                int
	States                               []State
	Joints                               []Joint
}

var revision = regexp.MustCompile("^[0-9a-f]{64}$")

// Timeline owns a frozen plan and the last accepted ledger. Use one instance per sequence.
type Timeline struct {
	plan     Plan
	anchors  map[string]boundary.Anchor
	source   boundary.Source
	next     int
	previous []State
}

func nonnegative(xs ...float64) bool {
	for _, x := range xs {
		if !(x >= 0 && x < math.Inf(1)) {
			return false
		}
	}
	return true
}

// New freezes the ordered layers, joints and source identity at frame zero.
// Anchors are checked once against the topology. Append rechecks that topology
// and the entire source descriptor, allowing only frame and vertex motion.
func New(plan Plan, skin boundary.Surface, anchors map[string]boundary.Anchor) (*Timeline, error) {
	if err := skin.Validate(); err != nil {
		return nil, err
	}
	if skin.Source.Frame != 0 || plan.Units != "SI-v1" || !revision.MatchString(plan.BodyRevision) || !revision.MatchString(plan.GarmentRevision) {
		return nil, errors.New("invalid initial frame, units or revision")
	}
	seen := make(map[string]bool)
	var physical []string
	bound := make(map[string]boundary.Anchor)
	for _, sp := range plan.Specs {
		if sp.ID == "" || sp.Material == "" || sp.Role == "" || seen[sp.ID] || !nonnegative(sp.AreaM2, sp.ThicknessM, sp.DensityKgM3) || sp.AreaM2 == 0 {
			return nil, fmt.Errorf("invalid layer spec %q", sp.ID)
		}
		seen[sp.ID] = true
		switch sp.Mode {
		case "pigment":
			if sp.ThicknessM != 0 || sp.Anchor != "" {
				return nil, fmt.Errorf("physical pigment %q", sp.ID)
			}
		case "soft_garment", "rigid_plate", "bonded_coating":
			mass := sp.AreaM2 * sp.ThicknessM * sp.DensityKgM3
			if mass <= 0 || !nonnegative(mass) {
				return nil, fmt.Errorf("invalid mass for %q", sp.ID)
			}
			a, ok := anchors[sp.Anchor]
			if !ok || a.ID != sp.Anchor {
				return nil, fmt.Errorf("unbound anchor for %q", sp.ID)
			}
			if err := a.Validate(skin); err != nil {
				return nil, err
			}
			bound[sp.Anchor] = a
			physical = append(physical, sp.ID)
		default:
			return nil, fmt.Errorf("unknown layer mode %q", sp.Mode)
		}
	}
	if len(plan.Joints) != len(physical)-1 {
		return nil, errors.New("missing physical adjacency")
	}
	for i, j := range plan.Joints {
		if j.Inner != physical[i] || j.Outer != physical[i+1] || !nonnegative(j.ShearNPerM, j.ResistanceKPerW) ||
			!(j.Mode == "free" && j.ShearNPerM == 0 || j.Mode == "elastic" && j.ShearNPerM > 0) {
			return nil, fmt.Errorf("invalid joint %d", i)
		}
	}
	plan.Specs = slices.Clone(plan.Specs)
	plan.Joints = slices.Clone(plan.Joints)
	return &Timeline{plan: plan, source: skin.Source, anchors: bound}, nil
}

func (t *Timeline) matchSource(skin boundary.Surface) error {
	if t == nil || len(t.plan.Specs) == 0 {
		return errors.New("uninitialized timeline")
	}
	expected := t.source
	expected.Frame = t.next
	if skin.Source != expected {
		return errors.New("source or frame mismatch")
	}
	return nil
}

// AnchorPoint evaluates a frozen material anchor on the pending frame's skin.
// It does not advance the timeline or infer a garment-to-skin distance.
func (t *Timeline) AnchorPoint(id string, skin boundary.Surface) (boundary.Vec3, error) {
	if err := t.matchSource(skin); err != nil {
		return boundary.Vec3{}, err
	}
	a, ok := t.anchors[id]
	if !ok {
		return boundary.Vec3{}, errors.New("unknown material anchor")
	}
	return a.WorldPoint(skin)
}

// Append accepts exactly the next frame, starting at zero. A rejected frame
// leaves the timeline unchanged and can be retried with corrected evidence.
func (t *Timeline) Append(s Snapshot, skin boundary.Surface) error {
	if err := t.matchSource(skin); err != nil {
		return err
	}
	p := t.plan
	if s.Frame != t.next || s.Units != p.Units || s.BodyRevision != p.BodyRevision || s.GarmentRevision != p.GarmentRevision {
		return errors.New("source, revision, units or frame mismatch")
	}
	if err := skin.Validate(); err != nil {
		return err
	}
	if len(s.States) != len(p.Specs) || !slices.Equal(s.Joints, p.Joints) {
		return errors.New("incomplete or altered assembly")
	}
	for i, sp := range p.Specs {
		st := s.States[i]
		var old *State
		if t.previous != nil {
			old = &t.previous[i]
		}
		if err := checkState(sp, st, old); err != nil {
			return fmt.Errorf("frame %d layer %q: %w", s.Frame, sp.ID, err)
		}
	}
	// Keep scalar history only. Never accept a caller-supplied predecessor.
	t.previous = slices.Clone(s.States)
	for i := range t.previous {
		t.previous[i].Layer = boundary.MaterialLayer{}
	}
	t.next++
	return nil
}

func checkState(sp Spec, st State, old *State) error {
	l := st.Layer
	if err := l.Validate(); err != nil {
		return err
	}
	if l.ID != sp.ID || l.MaterialID != sp.Material || l.Role != sp.Role || l.Mode != sp.Mode {
		return errors.New("layer identity/order")
	}
	if !nonnegative(st.Damage, st.StoredJ, st.SupplyJ, st.WorkJ, st.LossJ, st.SpillJ) || st.Damage > 1 {
		return errors.New("invalid state")
	}
	mass := sp.AreaM2 * sp.ThicknessM * sp.DensityKgM3
	if math.Abs(l.PhysicalMassKg-mass) > 1e-10*mass {
		return errors.New("mass mismatch")
	}
	if sp.Mode == "pigment" {
		if len(l.AnchorIDs) != 0 || st.Damage+st.StoredJ+st.SupplyJ+st.WorkJ+st.LossJ+st.SpillJ != 0 {
			return errors.New("pigment mechanics")
		}
	} else if !l.MechanicallyActive || len(l.AnchorIDs) != 1 || l.AnchorIDs[0] != sp.Anchor {
		return errors.New("mechanics or anchor mismatch")
	}
	if old == nil {
		if st.SupplyJ != 0 || st.WorkJ != 0 || st.LossJ != 0 || st.SpillJ != 0 {
			return errors.New("initial ledger")
		}
		return nil
	}
	if st.Damage < old.Damage || st.SupplyJ < old.SupplyJ || st.WorkJ < old.WorkJ || st.LossJ < old.LossJ || st.SpillJ < old.SpillJ {
		return errors.New("history regression")
	}
	available := old.StoredJ + (st.SupplyJ - old.SupplyJ)
	used := st.StoredJ + (st.WorkJ - old.WorkJ) + (st.LossJ - old.LossJ) + (st.SpillJ - old.SpillJ)
	if !nonnegative(available, used) || math.Abs(available-used) > 1e-10*math.Max(1, math.Max(available, used)) {
		return errors.New("energy imbalance")
	}
	return nil
}
