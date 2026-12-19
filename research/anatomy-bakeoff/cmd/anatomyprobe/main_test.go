package main

import (
	"encoding/json"
	"os"
	"os/exec"
	"testing"
)

func TestCLIHelper(t *testing.T) {
	if os.Getenv("SCP_ANATOMY_CLI_TEST") != "1" {
		return
	}
	for i, arg := range os.Args {
		if arg == "--" {
			os.Args = append([]string{"anatomyprobe"}, os.Args[i+1:]...)
			main()
			os.Exit(0)
		}
	}
	os.Exit(99)
}

func TestCommandBoundary(t *testing.T) {
	cases := []struct {
		name string
		args []string
		code string
	}{
		{"missing", nil, "INVALID_ARGS"},
		{"describe-extra", []string{"describe", "extra"}, "INVALID_ARGS"},
		{"inspect-extra", []string{"inspect", "--unexpected"}, "INVALID_ARGS"},
		{"toggle-tail", []string{"toggle", "--system", "circulatory", "--visible=false", "extra"}, "INVALID_ARGS"},
		{"toggle-stopped-parser", []string{"toggle", "--system", "circulatory", "extra", "--visible=false"}, "INVALID_ARGS"},
		{"toggle-after-separator", []string{"toggle", "--system", "circulatory", "--", "extra"}, "INVALID_ARGS"},
		{"unknown-option", []string{"toggle", "--system", "circulatory", "--unknown"}, "INVALID_ARGS"},
		{"invalid-bool", []string{"toggle", "--system", "circulatory", "--visible=bad"}, "INVALID_ARGS"},
		{"unknown-system", []string{"toggle", "--system", "unknown"}, "INVALID_ACTION"},
		{"unknown-command", []string{"unrecognized"}, "UNKNOWN_COMMAND"},
		{"describe", []string{"describe"}, ""},
		{"inspect", []string{"inspect"}, ""},
		{"toggle", []string{"toggle", "--system", "circulatory", "--visible=false"}, ""},
		{"toggle-default", []string{"toggle", "--system", "circulatory"}, ""},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			cmd := exec.Command(os.Args[0], append([]string{"-test.run=^TestCLIHelper$", "--"}, c.args...)...)
			cmd.Env = append(os.Environ(), "SCP_ANATOMY_CLI_TEST=1")
			raw, err := cmd.Output()
			var result map[string]any
			if e := json.Unmarshal(raw, &result); e != nil {
				t.Fatalf("invalid JSON stdout: %v", e)
			}
			if c.code != "" {
				ex, ok := err.(*exec.ExitError)
				if !ok || ex.ExitCode() != 2 || result["status"] != "FAIL" || result["code"] != c.code || result["receipt"] != nil || result["view"] != nil {
					t.Fatalf("expected structured refusal %s, got err=%v status=%v code=%v", c.code, err, result["status"], result["code"])
				}
			} else if err != nil {
				t.Fatal(err)
			} else {
				switch c.args[0] {
				case "describe":
					if result["schema"] != "scp.anatomy.synthetic.v1" {
						t.Fatal("wrong schema")
					}
				case "inspect":
					if result["status"] != "PASS_NARROW" {
						t.Fatal("inspect status")
					}
				case "toggle":
					receipt, ok := result["receipt"].(map[string]any)
					if !ok || receipt["code"] != "RENDER_ONLY" {
						t.Fatal("missing render-only receipt")
					}
					view, ok := result["view"].(map[string]any)
					if !ok {
						t.Fatal("missing view")
					}
					visible, ok := view["visible"].(map[string]any)
					if !ok || visible["heart"] != (c.name == "toggle-default") {
						t.Fatal("wrong visibility")
					}
				}
			}
		})
	}
}
