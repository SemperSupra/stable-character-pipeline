package main

import (
	"testing"
)

func TestDuplicateTopLevelRefused(t *testing.T) {
	for _, b := range []string{`{"source_id":"trusted","source_id":"malicious"}`, `{"a":1} {} `, `{"a":1, "a":2}`} {
		if noDuplicateTopLevel([]byte(b)) == nil {
			t.Errorf("duplicate/trailing admitted: %q", b)
		}
	}
	if noDuplicateTopLevel([]byte(`{"source_id":"synthetic","state_indices":[0,240],"sample_rate_hz":48000}`)) != nil {
		t.Fatal("ordinary document rejected")
	}
}
