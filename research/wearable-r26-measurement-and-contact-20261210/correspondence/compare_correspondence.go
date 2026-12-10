// Exercise the exact public #955 anchor consumer on evaluated source IDs.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"

	"scp.local/garment-anatomy-boundary-r11/boundary"
)

type snapshot struct {
	Vertices  []boundary.Vec3
	Triangles []boundary.Triangle
	Regions   []string
	IDs       []int
}

type result struct {
	Digest, Topology, SourceOrder string
	Anchor                        *boundary.Vec3
}

func (s snapshot) surface(digest string) boundary.Surface {
	return boundary.Surface{
		Source: boundary.Source{
			CanonicalID: "original-synthetic-toe-patch", TopologySHA256: digest,
			Coordinate: boundary.CoordinateFrame, Units: boundary.Unit,
			Coverage: "external_skin", Rights: "original_synthetic", Frame: 1,
		},
		Vertices: s.Vertices, Triangles: s.Triangles, TriangleRegions: s.Regions,
	}
}

func (s snapshot) sourceOrder(bound []int) string {
	if len(s.IDs) != len(s.Vertices) || len(s.IDs) != len(bound) {
		return "missing or incomplete source vertex IDs"
	}
	seen := make(map[int]bool, len(s.IDs))
	for _, id := range s.IDs {
		if id <= 0 || seen[id] {
			return "invalid or duplicate source vertex ID"
		}
		seen[id] = true
	}
	for i, id := range s.IDs {
		if id != bound[i] {
			return fmt.Sprintf("source vertex order differs at evaluated slot %d", i)
		}
	}
	return "ACCEPTED"
}

func need(ok bool, detail string) {
	if !ok {
		fmt.Fprintln(os.Stderr, detail)
		os.Exit(1)
	}
}

func main() {
	input := flag.String("in", "", "Blender snapshot JSON")
	topologyOnly := flag.Bool("qualify-topology-only", false, "reproduce the topology-only failure")
	flag.Parse()
	raw, err := os.ReadFile(*input)
	need(err == nil, fmt.Sprint(err))
	snapshots := map[string]snapshot{}
	err = json.Unmarshal(raw, &snapshots)
	need(err == nil, fmt.Sprint(err))
	boundIDs := []int{110, 231, 387, 492}
	digest, err := snapshots["reference"].surface("").TopologyDigest()
	need(err == nil, fmt.Sprint(err))
	anchor := boundary.Anchor{
		ID: "toe-anchor", Region: "toe_outer", CanonicalID: "original-synthetic-toe-patch",
		TopologySHA256: digest, Triangle: 0, Barycentric: [3]float64{0.25, 0.5, 0.25},
	}
	expected := map[string]bool{
		"reference": true, "deformation": true, "remapped_source_order": false,
		"missing_ids": false, "duplicate_ids": false, "face_order": false,
	}
	need(len(snapshots) == len(expected), "unexpected control census")
	output := map[string]result{}
	falseAccepts := 0
	for name, accepted := range expected {
		s, ok := snapshots[name]
		need(ok, "missing control "+name)
		surface := s.surface(digest)
		actualDigest, err := surface.TopologyDigest()
		need(err == nil, fmt.Sprint(err))
		r := result{Digest: actualDigest, Topology: "ACCEPTED", SourceOrder: "ACCEPTED"}
		p, err := anchor.WorldPoint(surface)
		if err != nil {
			r.Topology, r.SourceOrder = err.Error(), err.Error()
		} else {
			r.Anchor = &p
			r.SourceOrder = s.sourceOrder(boundIDs)
			if !accepted {
				falseAccepts++
			}
		}
		need((r.SourceOrder == "ACCEPTED") == accepted, "unexpected guarded result "+name)
		output[name] = r
	}
	remapped := output["remapped_source_order"]
	need(remapped.Anchor != nil && remapped.Digest == digest &&
		*remapped.Anchor == (boundary.Vec3{X: 0.25, Y: 0.75}), "topology digest alias control failed")
	need(*output["reference"].Anchor == (boundary.Vec3{X: 0.75, Y: 0.25}) &&
		*output["deformation"].Anchor == (boundary.Vec3{X: 0.75, Y: 0.25, Z: 0.0625}),
		"unexpected anchor reference position or allowed deformation")
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	err = enc.Encode(output)
	need(err == nil, fmt.Sprint(err))
	if *topologyOnly {
		need(falseAccepts == 0, fmt.Sprintf("topology-only correspondence false accepts: %d", falseAccepts))
	}
}
