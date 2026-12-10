// Package boundary defines a source-bound, original-synthetic exchange contract
// between an anatomical body surface and a separate garment/material solver.
// It is deliberately NOT a physiology, pressure, skinning, or fabric solver.
package boundary

import ("crypto/sha256";"encoding/binary";"encoding/hex";"errors";"fmt";"math";"regexp";"unicode/utf8")

const CoordinateFrame = "RH_Z_UP"
const Unit = "m"
var shaPattern = regexp.MustCompile("^[0-9a-f]{64}$")
func finite(v float64)bool{return !math.IsNaN(v)&&!math.IsInf(v,0)}

type Vec3 struct {X,Y,Z float64}
func (a Vec3) Add(b Vec3)Vec3{return Vec3{a.X+b.X,a.Y+b.Y,a.Z+b.Z}}
func (a Vec3) Sub(b Vec3)Vec3{return Vec3{a.X-b.X,a.Y-b.Y,a.Z-b.Z}}
func (a Vec3) Scale(t float64)Vec3{return Vec3{a.X*t,a.Y*t,a.Z*t}}
func (a Vec3) Dot(b Vec3)float64{return a.X*b.X+a.Y*b.Y+a.Z*b.Z}
func (a Vec3) Cross(b Vec3)Vec3{return Vec3{a.Y*b.Z-a.Z*b.Y,a.Z*b.X-a.X*b.Z,a.X*b.Y-a.Y*b.X}}
func (a Vec3) Norm()float64{return math.Hypot(math.Hypot(a.X,a.Y),a.Z)}
func (a Vec3) Finite()bool{return finite(a.X)&&finite(a.Y)&&finite(a.Z)}
func close(a,b,t float64)bool{return finite(a)&&finite(b)&&math.Abs(a-b)<=t}

type Source struct{
 CanonicalID string
 TopologySHA256 string
 RigSHA256 string // Optional: a static external skin may not have a rig.
 Coordinate string
 Units string
 Coverage string // external_skin or musculoskeletal_reference
 Rights string // original_synthetic or reference_only
 Frame int
}
func (s Source) Validate()error{
 if s.CanonicalID==""||!shaPattern.MatchString(s.TopologySHA256)||s.Coordinate!=CoordinateFrame||s.Units!=Unit||s.Frame<0{return errors.New("unbound source, invalid topology hash, frame, units or axes")}
 if s.RigSHA256!=""&&!shaPattern.MatchString(s.RigSHA256){return errors.New("invalid rig source hash")}
 if s.Coverage!="external_skin"&&s.Coverage!="musculoskeletal_reference"{return errors.New("undeclared anatomical coverage")}
 if s.Rights!="original_synthetic"&&s.Rights!="reference_only"{return errors.New("unadmitted rights")}
 return nil
}
func (s Source) ColliderReady()error{
 if e:=s.Validate();e!=nil{return e}
 if s.Coverage!="external_skin"||s.Rights!="original_synthetic"{return errors.New("anatomical reference is not an admitted external skin collider")}
 return nil
}
type Triangle [3]int
type Surface struct{
 Source Source
 Vertices []Vec3
 Triangles []Triangle
 TriangleRegions []string
}
// TopologyDigest binds ordered vertex indices, face order and region bytes,
// excluding positions and frame to permit morphology changes with fixed topology.
// v1: domain separator, big-endian uint64 vertex/face counts, then per face
// three uint64 indices, uint64 byte length, and UTF-8 region bytes.
func (s Surface) TopologyDigest()(string,error){
 if len(s.Vertices)<3||len(s.Triangles)==0||len(s.TriangleRegions)!=len(s.Triangles){return "",errors.New("missing topology or region correspondence")}
 h:=sha256.New()
 h.Write([]byte("scp.surface.topology.v1\x00"))
 var buf [8]byte
 put:=func(v int){binary.BigEndian.PutUint64(buf[:],uint64(v));h.Write(buf[:])}
 put(len(s.Vertices));put(len(s.Triangles))
 for i,tri:=range s.Triangles{
  for _,idx:=range tri{if idx<0||idx>=len(s.Vertices){return "",errors.New("triangle index out of bounds")};put(idx)}
  region:=s.TriangleRegions[i]
  if region==""||!utf8.ValidString(region){return "",errors.New("missing or invalid UTF-8 region semantics")}
  put(len(region));h.Write([]byte(region))
 }
 return hex.EncodeToString(h.Sum(nil)),nil
}
func (s Surface) Validate()error{
 if e:=s.Source.ColliderReady();e!=nil{return e}
 digest,e:=s.TopologyDigest();if e!=nil{return e}
 if digest!=s.Source.TopologySHA256{return errors.New("topology digest does not bind supplied surface")}
 for _,p:=range s.Vertices{if !p.Finite(){return errors.New("nonfinite source vertex")}}
 for _,tri:=range s.Triangles{
  a,b,c:=s.Vertices[tri[0]],s.Vertices[tri[1]],s.Vertices[tri[2]]
  area2:=b.Sub(a).Cross(c.Sub(a)).Norm()
  if !finite(area2)||area2<=1e-12{return errors.New("degenerate or nonrepresentable skin triangle")}
 }
 return nil
}
type Anchor struct {
 ID,Region,CanonicalID,TopologySHA256 string
 Triangle int
 Barycentric [3]float64
}
func (a Anchor) Validate(s Surface)error{
 if e:=s.Validate();e!=nil{return e}
 if a.ID==""||a.Region==""||a.CanonicalID!=s.Source.CanonicalID||
  a.TopologySHA256!=s.Source.TopologySHA256{return errors.New("stale or foreign anatomical binding")}
 if a.Triangle<0||a.Triangle>=len(s.Triangles)||a.Region!=s.TriangleRegions[a.Triangle]{return errors.New("missing or changed anatomical region")}
 sum:=0.0
 for _,w:=range a.Barycentric{
  if !finite(w)||w<0||w>1{return errors.New("invalid barycentric weight")}
  sum+=w
 }
 if !close(sum,1,1e-12){return errors.New("barycentric weights do not sum to one")}
 return nil
}
func (a Anchor) WorldPoint(s Surface)(Vec3,error){
 if e:=a.Validate(s);e!=nil{return Vec3{},e}
 tri:=s.Triangles[a.Triangle]
 p:=Vec3{}
 for i,idx:=range tri{p=p.Add(s.Vertices[idx].Scale(a.Barycentric[i]))}
 if !p.Finite(){return Vec3{},errors.New("nonfinite anchor position")}
 return p,nil
}
type Contact struct {
 Frame int
 Triangle int
 Region string
 SignedPlaneClearanceM float64
 ProjectionInsideTriangle bool
}
// PointOnTriangleNormal projects p onto the actual triangular skin patch,
// rejecting outside-triangle projections instead of assuming vertex clearance
// proves a continuous surface-contact condition. Normal direction depends on
// triangle orientation and must be source-certified before product acceptance.
func PointOnTriangleNormal(s Surface,triIndex int,p Vec3)(Contact,error){
 if e:=s.Validate();e!=nil{return Contact{},e}
 if triIndex<0||triIndex>=len(s.Triangles)||!p.Finite(){return Contact{},errors.New("invalid point-to-surface query")}
 ids:=s.Triangles[triIndex]
 a,b,c:=s.Vertices[ids[0]],s.Vertices[ids[1]],s.Vertices[ids[2]]
 ab,ac:=b.Sub(a),c.Sub(a)
 n:=ab.Cross(ac)
 normal:=n.Scale(1/n.Norm())
 distance:=p.Sub(a).Dot(normal)
 projected:=p.Sub(normal.Scale(distance))
 v2:=projected.Sub(a)
 d00,d01,d11:=ab.Dot(ab),ab.Dot(ac),ac.Dot(ac)
 d20,d21:=v2.Dot(ab),v2.Dot(ac)
 den:=d00*d11-d01*d01
 if den<=1e-18{return Contact{},errors.New("ill conditioned source triangle")}
 v:=(d11*d20-d01*d21)/den
 w:=(d00*d21-d01*d20)/den
 u:=1-v-w
 inside:=u>=-1e-10&&v>=-1e-10&&w>=-1e-10
 result:=Contact{s.Source.Frame,triIndex,s.TriangleRegions[triIndex],distance,inside}
 if !finite(distance)||!inside{return result,errors.New("projection lies outside bound skin patch")}
 return result,nil
}

type MaterialLayer struct{
 ID,MaterialID,Role,Mode string
 VisualOpacity float64
 PhysicalMassKg float64
 MechanicallyActive bool
 AnchorIDs []string
}
func (l MaterialLayer)Validate()error{
 if l.ID==""||l.MaterialID==""||l.Role==""||!finite(l.VisualOpacity)||l.VisualOpacity<0||l.VisualOpacity>1||
    !finite(l.PhysicalMassKg)||l.PhysicalMassKg<0{return errors.New("malformed material layer")}
 switch l.Mode{case "soft_garment","rigid_plate","bonded_coating","pigment":default:return errors.New("unknown material physics mode")}
 if l.Mode=="pigment" {
  if l.MechanicallyActive||l.PhysicalMassKg!=0{return errors.New("zero-thickness pigment cannot silently exert forces")}
 }else if l.PhysicalMassKg<=0{return errors.New("nonzero material component requires mass")}
 return nil
}

type Coupling struct{
 Frame int
 CanonicalID string
 BodySourceSHA,GarmentSourceSHA string
 ForceOnBodyN,ForceOnGarmentN Vec3
 PatchAreaM2 float64
 ContactNormal Vec3
}
func (c Coupling)Validate()error{
 if c.Frame<0||c.CanonicalID==""||!shaPattern.MatchString(c.BodySourceSHA)||!shaPattern.MatchString(c.GarmentSourceSHA)||
    !c.ForceOnBodyN.Finite()||!c.ForceOnGarmentN.Finite()||!c.ContactNormal.Finite()||
    !finite(c.PatchAreaM2)||c.PatchAreaM2<=0{return errors.New("invalid paired contact force provenance/units")}
 if math.Abs(c.ContactNormal.Norm()-1)>1e-9{return errors.New("contact normal not unit")}
 net:=c.ForceOnBodyN.Add(c.ForceOnGarmentN).Norm()
 n1,n2:=c.ForceOnBodyN.Norm(),c.ForceOnGarmentN.Norm()
 if !finite(net)||!finite(n1)||!finite(n2){return errors.New("nonrepresentable force magnitude")}
 if net>math.Max(1e-9,1e-9*n1+1e-9*n2){return fmt.Errorf("unbalanced contact interface force %g N",net)}
 return nil
}
// PressureProxyPa is an interface force/area diagnostic, not measured skin
// pressure, garment comfort, local anatomical compression or clinical safety.
func (c Coupling)PressureProxyPa()(float64,error){
 if e:=c.Validate();e!=nil{return 0,e}
 normalForce:=c.ForceOnBodyN.Dot(c.ContactNormal)
 p:=normalForce/c.PatchAreaM2
 if !finite(p){return 0,errors.New("nonrepresentable pressure proxy")}
 return p,nil
}
type Fit struct{RestLengthM,CurrentLengthM float64}
func (f Fit)EngineeringStrain()(float64,error){
 if !finite(f.RestLengthM)||!finite(f.CurrentLengthM)||f.RestLengthM<=0||f.CurrentLengthM<=0{
  return 0,errors.New("invalid lengths or missing physics fit")}
 strain:=f.CurrentLengthM/f.RestLengthM-1
 if !finite(strain){return 0,errors.New("nonrepresentable strain")}
 return strain,nil
}
