//go:build linux

package main

import (
 "os"
 "syscall"
)

// O_NONBLOCK prevents waiting for a writer if the path becomes a FIFO
// after the preliminary stat. The caller still checks descriptor identity
// and type before reading. This is not a general filesystem sandbox.
func openInput(path string) (*os.File, error) {
 return os.OpenFile(path, os.O_RDONLY|syscall.O_NONBLOCK, 0)
}
