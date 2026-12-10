package fit

import (
	"math"
	"scp.local/garment-anatomy-boundary-r11/boundary"
	"strings"
	"testing"
)

func numericPairR12() boundary.Coupling {
	return boundary.Coupling{CanonicalID: "original-r12", BodySourceSHA: strings.Repeat("a", 64), GarmentSourceSHA: strings.Repeat("b", 64), ForceOnBodyN: boundary.Vec3{Z: 1}, ForceOnGarmentN: boundary.Vec3{Z: -1}, ContactNormal: boundary.Vec3{Z: 1}, PatchAreaM2: 1}
}
func TestR12FiniteDerivedNumericOutputs(t *testing.T) {
	t.Run("unbalanced_large_finite_forces", func(t *testing.T) {
		c := numericPairR12()
		c.ForceOnBodyN.Z = 1e200
		c.ForceOnGarmentN.Z = -5e199
		if e := c.Validate(); e == nil {
			t.Error("unbalanced forces accepted after squared norm overflow")
		}
	})
	t.Run("balanced_representable_large_forces", func(t *testing.T) {
		c := numericPairR12()
		c.ForceOnBodyN.Z = 1e200
		c.ForceOnGarmentN.Z = -1e200
		if p, e := c.PressureProxyPa(); e != nil || p != 1e200 {
			t.Fatalf("representable result rejected: %g %v", p, e)
		}
	})
	t.Run("pressure_overflow", func(t *testing.T) {
		c := numericPairR12()
		c.PatchAreaM2 = math.SmallestNonzeroFloat64
		if p, e := c.PressureProxyPa(); e == nil {
			t.Errorf("nonrepresentable pressure accepted: %g", p)
		}
	})
	t.Run("strain_overflow", func(t *testing.T) {
		f := boundary.Fit{RestLengthM: math.SmallestNonzeroFloat64, CurrentLengthM: 1}
		if p, e := f.EngineeringStrain(); e == nil {
			t.Errorf("nonrepresentable strain accepted: %g", p)
		}
	})
	t.Run("ordinary_control", func(t *testing.T) {
		c := numericPairR12()
		if p, e := c.PressureProxyPa(); e != nil || p != 1 {
			t.Fatalf("ordinary control: %g %v", p, e)
		}
	})
}
