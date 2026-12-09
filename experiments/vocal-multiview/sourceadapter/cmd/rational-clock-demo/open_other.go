//go:build !linux

package main

import "os"

// Preserve the stable-path contract on platforms not yet qualified.
func openInput(path string) (*os.File, error) { return os.Open(path) }
