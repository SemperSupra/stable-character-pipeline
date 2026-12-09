//go:build linux

package main

import (
 "os"
 "path/filepath"
 "strings"
 "syscall"
 "testing"
)

func TestPostStatReplacement(t *testing.T) {
 dir := t.TempDir()
 path := filepath.Join(dir, "source")
 old := filepath.Join(dir, "original")
 if err := os.WriteFile(path, []byte("valid"), 0600); err != nil { t.Fatal(err) }
 before, err := os.Stat(path)
 if err != nil { t.Fatal(err) }
 if b, err := readAfterStat(path,before,8,"fixture"); err != nil || string(b)!="valid" { t.Fatalf("stable: %q %v",b,err) }
 // Keep the old inode live so inode reuse cannot hide the substitution.
 if err := os.Rename(path,old); err != nil { t.Fatal(err) }
 if err := syscall.Mkfifo(path,0600); err != nil { t.Fatal(err) }
 // No writer. A blocking open here would hang until the test/job timeout.
 if b,err:=readAfterStat(path,before,8,"fixture"); err==nil || b!=nil || !strings.Contains(err.Error(),"changed or is not regular") { t.Fatalf("FIFO: %q %v",b,err) }
 if err:=os.Remove(path);err!=nil { t.Fatal(err) }
 if err:=os.WriteFile(path,[]byte("other"),0600);err!=nil { t.Fatal(err) }
 if b,err:=readAfterStat(path,before,8,"fixture");err==nil || b!=nil { t.Fatalf("replacement regular: %q %v",b,err) }
 if err:=os.Remove(path);err!=nil { t.Fatal(err) }
 if err:=os.Symlink(old,path);err!=nil { t.Fatal(err) }
 if b,err:=readBoundedRegular(path,8,"fixture");err!=nil || string(b)!="valid" { t.Fatalf("stable symlink: %q %v",b,err) }
}
