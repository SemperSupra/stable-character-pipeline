package timeline_test

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"testing"

	b "scp.local/garment-anatomy-boundary-r11/boundary"
	tl "scp.local/garment-anatomy-boundary-r11/timeline"
)

type point [3]float64

func (v point) xyz() b.Vec3 { return b.Vec3{X: v[0], Y: v[1], Z: v[2]} }

type sample struct {
	Frame    int
	Center   point   `json:"center_m"`
	Panel    []point `json:"xyz_m"`
	Guide    [][]json.RawMessage
	Collider bool
}

type recording struct {
	Variant   string
	Initial   []point      `json:"support_initial_m"`
	Triangles []b.Triangle `json:"support_faces"`
	Faces     []b.Triangle
	Slots     []int
	Frames    []sample
}

func fingerprint(x any) string {
	data, err := json.Marshal(x)
	if err != nil {
		panic(err)
	}
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

// Consume the same digest-bound captures as the Python replay. A thin guide film
// is an explicit synthetic accounting fixture on the moving support. Its mass
// is specified here, never inferred from Blender's cloth mass parameter.
func TestNativeGuide(t *testing.T) {
	dir := os.Getenv("DRAPE_EVIDENCE")
	if dir == "" {
		t.Skip("set DRAPE_EVIDENCE to a completed drape replay directory")
	}
	report, err := os.ReadFile(filepath.Join(dir, "receipt.json"))
	if err != nil {
		t.Fatal(err)
	}
	var receipt struct {
		SHA256   map[string]string
		Variants map[string]struct {
			Peak float64 `json:"max_abs_edge_strain"`
		}
	}
	if err = json.Unmarshal(report, &receipt); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"visible", "hidden", "sweep", "disabled"} {
		t.Run(name, func(t *testing.T) {
			data, err := os.ReadFile(filepath.Join(dir, "raw", name+".json"))
			if err != nil {
				t.Fatal(err)
			}
			if fmt.Sprintf("%x", sha256.Sum256(data)) != receipt.SHA256[name] {
				t.Fatal("unbound observation")
			}
			var r recording
			if err = json.Unmarshal(data, &r); err != nil {
				t.Fatal(err)
			}
			if r.Variant != name || len(r.Frames) != 72 || len(r.Initial) != 162 || len(r.Triangles) != 320 || len(r.Faces) != 200 {
				t.Fatal("capture census")
			}
			surface := b.Surface{Source: b.Source{CanonicalID: "sphere", Coordinate: b.CoordinateFrame, Units: b.Unit, Coverage: "external_skin", Rights: "original_synthetic"}, Triangles: r.Triangles}
			for _, v := range r.Initial {
				surface.Vertices = append(surface.Vertices, v.xyz())
			}
			for range r.Triangles {
				surface.TriangleRegions = append(surface.TriangleRegions, "guide")
			}
			digest, err := surface.TopologyDigest()
			if err != nil {
				t.Fatal(err)
			}
			surface.Source.TopologySHA256 = digest
			anchor := b.Anchor{ID: "reference", Region: "guide", CanonicalID: "sphere", TopologySHA256: digest, Triangle: 0, Barycentric: [3]float64{.5, .25, .25}}
			p := tl.Plan{BodyRevision: fingerprint(surface), GarmentRevision: fingerprint([]any{r.Faces, r.Slots, "guide-film-v1"}), Units: "SI-v1",
				Specs: []tl.Spec{{ID: "film", Material: "guide", Role: "guide", Mode: "bonded_coating", Anchor: "reference", AreaM2: .1, ThicknessM: .001, DensityKgM3: 1000}}}
			sequence, err := tl.New(p, surface, map[string]b.Anchor{"reference": anchor})
			if err != nil {
				t.Fatal(err)
			}
			start, err := anchor.WorldPoint(surface)
			if err != nil {
				t.Fatal(err)
			}
			peak := 0.
			for i, f := range r.Frames {
				if f.Frame != i+1 || !f.Collider || len(f.Panel) != 121 || len(f.Guide) != 1 || len(f.Guide[0]) != 2 {
					t.Fatal("frame census", i)
				}
				shift := f.Center.xyz().Sub(r.Frames[0].Center.xyz())
				surface.Source.Frame = i
				for j, v := range r.Initial {
					surface.Vertices[j] = v.xyz().Add(shift)
				}
				world, err := sequence.AnchorPoint("reference", surface)
				if err != nil || world.Sub(start.Add(shift)).Norm() > 1e-10 {
					t.Fatal("world anchor drift", i, err)
				}
				var material string
				var alpha float64
				if json.Unmarshal(f.Guide[0][0], &material) != nil || json.Unmarshal(f.Guide[0][1], &alpha) != nil {
					t.Fatal("guide material")
				}
				layer := b.MaterialLayer{ID: "film", MaterialID: material, Role: "guide", Mode: "bonded_coating", VisualOpacity: alpha, PhysicalMassKg: .1, MechanicallyActive: f.Collider, AnchorIDs: []string{"reference"}}
				snap := tl.Snapshot{Frame: i, BodyRevision: p.BodyRevision, GarmentRevision: p.GarmentRevision, Units: p.Units, States: []tl.State{{Layer: layer}}}
				if err := sequence.Append(snap, surface); err != nil {
					t.Fatal(err)
				}
				for _, face := range r.Faces {
					for j, a := range face {
						c := face[(j+1)%3]
						if a < 0 || c < 0 || a >= 121 || c >= 121 {
							t.Fatal("panel index")
						}
						length := f.Panel[a].xyz().Sub(f.Panel[c].xyz()).Norm()
						rest := .032 * math.Hypot(float64(a%11-c%11), float64(a/11-c/11))
						e, err := (b.Fit{RestLengthM: rest, CurrentLengthM: length}).EngineeringStrain()
						if err != nil {
							t.Fatal(err)
						}
						peak = math.Max(peak, math.Abs(e))
					}
				}
			}
			if math.Abs(peak-receipt.Variants[name].Peak) > 1e-12 {
				t.Fatal("strain discrepancy")
			}
			t.Logf("72 bound snapshots and transformed anchors, independently verified peak edge strain %.10g", peak)
		})
	}
}
