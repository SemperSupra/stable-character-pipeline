package main

import (
	"bytes"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type countedReader struct {
	n int
}
func (r *countedReader) Read(p []byte) (int, error) {
	r.n += len(p)
	for i := range p { p[i] = 'x' }
	return len(p), nil
}
type errorReader struct{}
func (errorReader) Read([]byte) (int,error) { return 0, errors.New("injected read failure") }

func TestReadAtMost(t *testing.T) {
	for _, n := range []int{0, 7, 8, 9} {
		b, err := readAtMost(bytes.NewReader(make([]byte,n)),8,"fixture")
		if n <= 8 && (err != nil || len(b)!=n) { t.Fatalf("valid %d: %v",n,err) }
		if n > 8 && (err == nil || b != nil) { t.Fatal("oversize admitted") }
	}
	r := &countedReader{}
	if b,err:=readAtMost(r,250000,"manifest"); err==nil || b!=nil || r.n!=250001 {
		t.Fatalf("unbounded infinite reader: read=%d error=%v",r.n,err)
	}
	if _,err:=readAtMost(errorReader{},8,"fixture");err==nil || !strings.Contains(err.Error(),"injected") {
		t.Fatal("read failure lost")
	}
	if b,err:=readAtMost(strings.NewReader("a"),1,"fixture");err!=nil || string(b)!="a" { t.Fatal("exact cap") }
	var _ io.Reader = r
}

func TestReadBoundedRegular(t *testing.T) {
	dir:=t.TempDir()
	path:=filepath.Join(dir,"fixture")
	if _,err:=readBoundedRegular(path,8,"fixture");err==nil { t.Fatal("missing accepted") }
	if _,err:=readBoundedRegular(dir,8,"fixture");err==nil { t.Fatal("directory accepted") }
	if err:=os.WriteFile(path,[]byte("12345678"),0600);err!=nil { t.Fatal(err) }
	if b,err:=readBoundedRegular(path,8,"fixture");err!=nil || string(b)!="12345678" { t.Fatal("exact cap") }
	if err:=os.Truncate(path,32*1024*1024);err!=nil { t.Fatal(err) }
	if b,err:=readBoundedRegular(path,8,"fixture");err==nil || b!=nil { t.Fatal("sparse oversized accepted") }
}
