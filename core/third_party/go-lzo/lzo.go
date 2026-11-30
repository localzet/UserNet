// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Localzet
//
// This package preserves the small Decompress1X API consumed by
// github.com/metacubex/mihomo/transport/openvpn/lzo.go without linking
// the GPL-2.0-only github.com/rasky/go-lzo implementation.

package lzo

import (
	"errors"
	"io"

	anchore "github.com/anchore/go-lzo"
)

const (
	maxInputSize       = (1 << 16) - 1
	maxOutputSize      = (1 << 16) - 1
	initialOutputFloor = 4 << 10
)

var (
	ErrInvalidLength  = errors.New("lzo: invalid input or output length")
	ErrInputTooLarge  = errors.New("lzo: compressed input exceeds OpenVPN packet limit")
	ErrOutputTooLarge = errors.New("lzo: decompressed output exceeds OpenVPN packet limit")
)

// Decompress1X decodes one LZO1X stream.
//
// inLen is the maximum number of compressed bytes to read. A zero value
// reads to EOF, but is still bounded by the OpenVPN packet limit.
// outLen is only an allocation hint, matching the original API; it is not
// treated as an output-size assertion. The actual output is always bounded.
func Decompress1X(r io.Reader, inLen, outLen int) ([]byte, error) {
	if r == nil {
		return nil, ErrInvalidLength
	}
	if inLen < 0 || outLen < 0 {
		return nil, ErrInvalidLength
	}

	var src []byte
	if inLen == 0 {
		data, err := io.ReadAll(io.LimitReader(r, int64(maxInputSize)+1))
		if err != nil {
			return nil, err
		}
		if len(data) > maxInputSize {
			return nil, ErrInputTooLarge
		}
		src = data
	} else {
		if inLen > maxInputSize {
			return nil, ErrInputTooLarge
		}
		src = make([]byte, inLen)
		if _, err := io.ReadFull(r, src); err != nil {
			return nil, err
		}
	}
	if len(src) == 0 {
		return nil, io.EOF
	}

	capacity := len(src) * 2
	if outLen > capacity {
		capacity = outLen
	}
	if capacity < initialOutputFloor {
		capacity = initialOutputFloor
	}
	if capacity > maxOutputSize {
		capacity = maxOutputSize
	}

	for {
		dst := make([]byte, capacity)
		outSize, err := anchore.Decompress(src, dst)
		if err == nil {
			return dst[:outSize], nil
		}
		if !errors.Is(err, anchore.ErrOutputOverrun) {
			return nil, err
		}
		if capacity >= maxOutputSize {
			return nil, ErrOutputTooLarge
		}

		capacity *= 2
		if capacity > maxOutputSize {
			capacity = maxOutputSize
		}
	}
}
