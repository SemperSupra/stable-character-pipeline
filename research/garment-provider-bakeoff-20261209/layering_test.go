package garmentbakeoff

import (
	"math"
	"testing"
)

// A narrow analytic cylindrical cross-section, NOT a mesh/cloth collision solver.
// A positive clearance means the two offset surfaces do not overlap here.
type shell struct {
	body, inner, outer, innerThickness, outerThickness float64
}

func gaps(s shell) (bodyToInner, innerToOuter float64, ok bool) {
	vals := [...]float64{s.body, s.inner, s.outer, s.innerThickness, s.outerThickness}
	for i, v := range vals {
		if math.IsNaN(v) || math.IsInf(v, 0) || v < 0 || (i < 3 && v <= 0) {
			return 0, 0, false
		}
	}
	return s.inner - s.innerThickness/2 - s.body,
		s.outer - s.outerThickness/2 - (s.inner + s.innerThickness/2), true
}

func TestOriginalSynthetic72FrameLayerClearance(t *testing.T) {
	minBody, minLayer := math.Inf(1), math.Inf(1)
	for frame := 0; frame < 72; frame++ {
		// Body circumference changes; garment offsets are explicitly tracked.
		body := .150 + .003*math.Sin(2*math.Pi*float64(frame)/72)
		b, l, ok := gaps(shell{body, body + .007, body + .015, .002, .002})
		if !ok || b <= 0 || l <= 0 {
			t.Fatalf("frame %d: body=%v layer=%v valid=%v", frame, b, l, ok)
		}
		minBody = math.Min(minBody, b)
		minLayer = math.Min(minLayer, l)
	}
	if math.Abs(minBody-.006) > 1e-12 || math.Abs(minLayer-.006) > 1e-12 {
		t.Fatalf("reference clearance drift body=%.12f outer=%.12f", minBody, minLayer)
	}
	t.Logf("PASS_NARROW 72 synthetic frame centers: min body and layer clearance %.6fm", minBody)
}

func TestAdversePenetrationAndReversedLayer(t *testing.T) {
	fixtures := []struct {
		name        string
		s           shell
		bodyOrLayer string
	}{
		{"body_expansion", shell{.166, .157, .165, .002, .002}, "body"},
		{"reversed_order", shell{.150, .160, .157, .002, .002}, "layer"},
		{"zero_contact", shell{.150, .151, .153, .002, .002}, "none"},
	}
	for _, v := range fixtures {
		t.Run(v.name, func(t *testing.T) {
			b, l, ok := gaps(v.s)
			if !ok {
				t.Fatal("finite control rejected")
			}
			switch v.bodyOrLayer {
			case "body":
				if b >= 0 {
					t.Fatalf("missed body penetration %g", b)
				}
			case "layer":
				if l >= 0 {
					t.Fatalf("missed layer inversion %g", l)
				}
			case "none":
				if math.Abs(b) > 1e-12 || math.Abs(l) > 1e-12 {
					t.Fatalf("zero-distance contact: %g %g", b, l)
				}
			}
		})
	}
}

func TestDimensionAndNonfiniteFailures(t *testing.T) {
	base := shell{.150, .158, .167, .002, .002}
	bad := []shell{
		{math.NaN(), base.inner, base.outer, .002, .002},
		{base.body, math.Inf(1), base.outer, .002, .002},
		{0, base.inner, base.outer, .002, .002},
		{base.body, base.inner, base.outer, -.001, .002},
		{base.body, base.inner, base.outer, .002, math.NaN()},
	}
	for i, s := range bad {
		if _, _, ok := gaps(s); ok {
			t.Fatalf("hostile sample %d was accepted", i)
		}
	}
}

func TestBlockedMorphologyAndThicknessDOE(t *testing.T) {
	checked, penetrations := 0, 0
	for _, body := range []float64{.140, .150, .160} {
		for _, thick := range []float64{.001, .003} {
			for _, extra := range []float64{-.006, 0, .006, .012} {
				// The inner layer follows the body; outer layer is swept through it.
				inner := body + .008
				outer := inner + thick + extra
				b, l, ok := gaps(shell{body, inner, outer, thick, thick})
				if !ok || b <= 0 {
					t.Fatalf("invalid DOE body=%v thick=%v extra=%v", body, thick, extra)
				}
				checked++
				if l < 0 {
					penetrations++
				}
				if (extra < 0) != (l < 0) {
					t.Fatalf("adverse classification drift %v", extra)
				}
			}
		}
	}
	if checked != 24 || penetrations != 6 {
		t.Fatalf("DOE coverage checked %d penetrations %d", checked, penetrations)
	}
	t.Logf("PASS_NARROW 24 synthetic cylinder combinations, 6 expected layer penetrations")
}
