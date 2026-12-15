package timeline

import (
	"math"
	"strings"
	"testing"

	"scp.local/garment-anatomy-boundary-r11/boundary"
)

// R30 contract examples replayed against the stateful API.
func fixture() (Plan, Snapshot, boundary.Surface, map[string]boundary.Anchor) {
	skin := boundary.Surface{Source: boundary.Source{CanonicalID: "synthetic-body", Coordinate: boundary.CoordinateFrame, Units: boundary.Unit, Coverage: "external_skin", Rights: "original_synthetic"}, Vertices: []boundary.Vec3{{X: 0, Y: 0, Z: 0}, {X: 1, Y: 0, Z: 0}, {X: 0, Y: 1, Z: 0}}, Triangles: []boundary.Triangle{{0, 1, 2}}, TriangleRegions: []string{"synthetic-patch"}}
	h, e := skin.TopologyDigest()
	if e != nil {
		panic(e)
	}
	skin.Source.TopologySHA256 = h
	a := boundary.Anchor{ID: "a", Region: "synthetic-patch", CanonicalID: skin.Source.CanonicalID, TopologySHA256: h, Triangle: 0, Barycentric: [3]float64{.5, .25, .25}}
	p := Plan{BodyRevision: strings.Repeat("a", 64), GarmentRevision: strings.Repeat("b", 64), Units: "SI-v1",
		Specs:  []Spec{{"pigment", "rgb", "paint", "pigment", "", 1, 0, 0}, {"hidden", "elastic", "restraint", "soft_garment", "a", 2, .001, 150}, {"plate", "rigid", "shell", "rigid_plate", "a", 1, .002, 500}},
		Joints: []Joint{{"hidden", "plate", "elastic", 25, 0.2}}}
	s := Snapshot{BodyRevision: p.BodyRevision, GarmentRevision: p.GarmentRevision, Units: p.Units, Joints: append([]Joint(nil), p.Joints...)}
	for _, sp := range p.Specs {
		l := boundary.MaterialLayer{ID: sp.ID, MaterialID: sp.Material, Role: sp.Role, Mode: sp.Mode, VisualOpacity: 1, PhysicalMassKg: sp.AreaM2 * sp.ThicknessM * sp.DensityKgM3, MechanicallyActive: sp.Mode != "pigment"}
		if l.MechanicallyActive {
			l.AnchorIDs = []string{sp.Anchor}
		}
		s.States = append(s.States, State{Layer: l})
	}
	s.States[1].Layer.VisualOpacity = 0
	s.States[1].StoredJ = 4
	return p, s, skin, map[string]boundary.Anchor{"a": a}
}
func clone(s Snapshot) Snapshot {
	q := s
	q.States = append([]State(nil), s.States...)
	q.Joints = append([]Joint(nil), s.Joints...)
	for i := range q.States {
		q.States[i].Layer.AnchorIDs = append([]string(nil), q.States[i].Layer.AnchorIDs...)
	}
	return q
}
func TestBoundOrderedMaterialTimeline(t *testing.T) {
	p, s, skin, a := fixture()
	trace, err := New(p, skin, a)
	if err != nil {
		t.Fatal(err)
	}
	if e := trace.Append(s, skin); e != nil {
		t.Fatal(e)
	}
	old := s
	for i := 1; i <= 72; i++ {
		q := clone(old)
		q.Frame = i
		skin.Source.Frame = i
		skin.Vertices[2].Y = 1 + float64(i)/1000
		z := &q.States[1]
		z.Layer.VisualOpacity = float64(i%9) / 8
		z.Damage = float64(i) / 100
		z.SupplyJ += .5
		z.WorkJ += .2
		z.LossJ += .1
		z.SpillJ += .1
		z.StoredJ += .1
		if e := trace.Append(q, skin); e != nil {
			t.Fatal(i, e)
		}
		old = q
	}
	t.Log("R30_ABI 73 snapshots with fixed independently declared layer/anchor order, changing geometry and visual state")
}
func TestFailClosedBoundaries(t *testing.T) {
	p, prev, skin, a := fixture()
	prev.States[1].Damage = .3
	trace, err := New(p, skin, a)
	if err != nil {
		t.Fatal(err)
	}
	if err := trace.Append(prev, skin); err != nil {
		t.Fatal(err)
	}
	q := clone(prev)
	q.Frame = 1
	skin.Source.Frame = 1
	negatives := map[string]func(*Snapshot){
		"stale-source":    func(s *Snapshot) { s.BodyRevision = strings.Repeat("c", 64) },
		"wrong-unit":      func(s *Snapshot) { s.Units = "mm" },
		"wrong-clock":     func(s *Snapshot) { s.Frame = 2 },
		"layer-reorder":   func(s *Snapshot) { s.States[1], s.States[2] = s.States[2], s.States[1] },
		"duplicate-layer": func(s *Snapshot) { s.States[2] = s.States[1] },
		"missing-joint":   func(s *Snapshot) { s.Joints = nil },
		"joint-reversal":  func(s *Snapshot) { s.Joints[0].Inner, s.Joints[0].Outer = s.Joints[0].Outer, s.Joints[0].Inner },
		"joint-NaN":       func(s *Snapshot) { s.Joints[0].ResistanceKPerW = math.NaN() },
		"hidden-disabled": func(s *Snapshot) { s.States[1].Layer.MechanicallyActive = false },
		"mass-drift":      func(s *Snapshot) { s.States[1].Layer.PhysicalMassKg *= 2 },
		"foreign-anchor":  func(s *Snapshot) { s.States[1].Layer.AnchorIDs[0] = "foreign" },
		"damage-reset":    func(s *Snapshot) { s.States[1].Damage = 0 },
		"energy-created":  func(s *Snapshot) { s.States[1].StoredJ++ },
		"energy-NaN":      func(s *Snapshot) { s.States[1].SupplyJ = math.NaN() },
		"paint-force":     func(s *Snapshot) { s.States[0].Layer.MechanicallyActive = true },
	}
	for name, mutate := range negatives {
		t.Run(name, func(t *testing.T) {
			bad := clone(q)
			mutate(&bad)
			if e := trace.Append(bad, skin); e == nil {
				t.Fatal("false accept")
			}
		})
	}
	skin.TriangleRegions[0] = "other"
	if e := trace.Append(q, skin); e == nil {
		t.Fatal("stale surface accepted")
	}
	skin.TriangleRegions[0] = "synthetic-patch"
	if err := trace.Append(q, skin); err != nil {
		t.Fatal("failed frame consumed the clock", err)
	}
	t.Log("R30_ABI 16 negative controls rejected")
}

func TestFrozenPlanAndPredecessor(t *testing.T) {
	p, s, skin, a := fixture()
	trace, err := New(p, skin, a)
	if err != nil {
		t.Fatal(err)
	}
	s.States[1].Damage = .4
	q := clone(s)
	if err := trace.Append(s, skin); err != nil {
		t.Fatal(err)
	}
	if trace.Append(s, skin) == nil {
		t.Fatal("duplicate initial frame")
	}
	// Inputs continue to belong to the producer, including their backing arrays.
	s.States[1].Damage = math.NaN()
	s.States[1].Layer.AnchorIDs[0] = "foreign"
	s.States[1].Layer.MaterialID = "foreign"
	s.States[1].Layer.MechanicallyActive = false
	s.Joints = nil
	p.Specs[1].Material = "substitute"
	p.Joints[0].ShearNPerM = .5
	delete(a, "a")
	skin.Vertices[2].Y = 2
	skin.Source.Frame = 1
	q.Frame = 1
	point, err := trace.AnchorPoint("a", skin)
	if err != nil || point != (boundary.Vec3{X: .25, Y: .5}) {
		t.Fatalf("anchor moved with caller storage %v %v", point, err)
	}
	if _, err := trace.AnchorPoint("missing", skin); err == nil {
		t.Fatal("foreign anchor")
	}
	q.States[1].Damage = .1
	if trace.Append(q, skin) == nil {
		t.Fatal("rewrote damage history")
	}
	q.States[1].Damage = .4
	if err := trace.Append(q, skin); err != nil {
		t.Fatal(err)
	}
	if _, err := trace.AnchorPoint("a", skin); err == nil {
		t.Fatal("stale frame")
	}
}

func TestRejectInvalidInitialInputs(t *testing.T) {
	for name, change := range map[string]func(*Plan, *boundary.Surface, map[string]boundary.Anchor){
		"body revision": func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) { p.BodyRevision = "a" },
		"garment revision": func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) {
			p.GarmentRevision = strings.Repeat("x", 64)
		},
		"physical pigment": func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) { p.Specs[0].Anchor = "a" },
		"missing joint":    func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) { p.Joints = nil },
		"zero thickness":   func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) { p.Specs[1].ThicknessM = 0 },
		"overflow mass": func(p *Plan, _ *boundary.Surface, _ map[string]boundary.Anchor) {
			p.Specs[1].ThicknessM = math.MaxFloat64
		},
		"missing anchor": func(_ *Plan, _ *boundary.Surface, a map[string]boundary.Anchor) { delete(a, "a") },
		"wrong frame":    func(_ *Plan, s *boundary.Surface, _ map[string]boundary.Anchor) { s.Source.Frame = 1 },
	} {
		t.Run(name, func(t *testing.T) {
			p, _, skin, a := fixture()
			change(&p, &skin, a)
			if _, err := New(p, skin, a); err == nil {
				t.Fatal("invalid binding accepted")
			}
		})
	}
}

func TestSourceAndStateAtEntry(t *testing.T) {
	p, s, skin, a := fixture()
	trace, err := New(p, skin, a)
	if err != nil {
		t.Fatal(err)
	}
	for _, change := range []func(*Snapshot){
		func(q *Snapshot) { q.States[1].Layer.MaterialID = "foreign" },
		func(q *Snapshot) { q.States[1].Damage = math.NaN() },
		func(q *Snapshot) { q.Joints = nil },
		func(q *Snapshot) { q.States[1].Layer.AnchorIDs[0] = "foreign" },
		func(q *Snapshot) { q.States[1].Layer.MechanicallyActive = false },
		func(q *Snapshot) { q.States[1].SupplyJ = .2 },
	} {
		bad := clone(s)
		change(&bad)
		if trace.Append(bad, skin) == nil {
			t.Fatal("invalid initial frame admitted")
		}
	}
	bad := skin
	bad.Source.RigSHA256 = strings.Repeat("a", 64)
	if trace.Append(s, bad) == nil {
		t.Fatal("rig changed")
	}
	bad = skin
	bad.TriangleRegions = []string{"changed"}
	bad.Source.TopologySHA256, err = bad.TopologyDigest()
	if err != nil {
		t.Fatal(err)
	}
	if trace.Append(s, bad) == nil {
		t.Fatal("changed, rehashed topology")
	}
	if err = trace.Append(s, skin); err != nil {
		t.Fatal(err)
	}
}
