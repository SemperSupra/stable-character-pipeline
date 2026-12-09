package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// The acquisition gate constrains bytes and descriptor identity, not a
// snapshot of the contents observed by the earlier Stat. These deterministic
// treatments do not require concurrent writers or platform-specific devices.
func TestDescriptorContentContract(t *testing.T) {
	for _, tc := range []struct {
		name, after string
		reject      bool
	}{
		{"unchanged", "1234", false},
		{"same_size_overwrite", "5678", false},
		{"shrink", "12", false},
		{"grow_to_cap", "12345678", false},
		{"grow_beyond_cap", "123456789", true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "input")
			if err := os.WriteFile(path, []byte("1234"), 0600); err != nil {
				t.Fatal(err)
			}
			before, err := os.Stat(path)
			if err != nil {
				t.Fatal(err)
			}
			if err := os.WriteFile(path, []byte(tc.after), 0600); err != nil {
				t.Fatal(err)
			}
			after, err := os.Stat(path)
			if err != nil || !os.SameFile(before, after) {
				t.Fatalf("fixture lost inode identity: %v", err)
			}
			got, err := readAfterStat(path, before, 8, "fixture")
			if tc.reject {
				if err == nil || got != nil || !strings.Contains(err.Error(), "oversized") {
					t.Fatalf("size gate: got %q, err %v", got, err)
				}
				return
			}
			if err != nil || string(got) != tc.after {
				t.Fatalf("descriptor bytes: got %q, err %v", got, err)
			}
		})
	}
}
