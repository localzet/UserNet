package core

import (
	"bytes"
	"errors"
	"io"
	"testing"

	lzo "github.com/rasky/go-lzo"
)

func openVPNLZOCompatibilityFixture(repetitions int) []byte {
	stream := []byte{0x16, 'h', 'e', 'l', 'l', 'o'}
	for i := 0; i < repetitions; i++ {
		// M2: copy five bytes from a five-byte look-behind.
		stream = append(stream, 0x90, 0x00)
	}
	return append(stream, 0x11, 0x00, 0x00)
}

func TestOpenVPNLZOCompatibilityDecodesBackReference(t *testing.T) {
	stream := openVPNLZOCompatibilityFixture(1)
	got, err := lzo.Decompress1X(bytes.NewReader(stream), len(stream), 0)
	if err != nil {
		t.Fatal(err)
	}
	if want := []byte("hellohello"); !bytes.Equal(got, want) {
		t.Fatalf("decoded %q, want %q", got, want)
	}
}

func TestOpenVPNLZOCompatibilityGrowsWithinPacketLimit(t *testing.T) {
	const repetitions = 2000
	stream := openVPNLZOCompatibilityFixture(repetitions)
	got, err := lzo.Decompress1X(bytes.NewReader(stream), len(stream), 1)
	if err != nil {
		t.Fatal(err)
	}
	want := bytes.Repeat([]byte("hello"), repetitions+1)
	if !bytes.Equal(got, want) {
		t.Fatalf("decoded %d bytes, want %d", len(got), len(want))
	}
}

func TestOpenVPNLZOCompatibilityRejectsOutputOverrun(t *testing.T) {
	stream := openVPNLZOCompatibilityFixture(13107) // 65,540 output bytes.
	_, err := lzo.Decompress1X(bytes.NewReader(stream), len(stream), 0)
	if !errors.Is(err, lzo.ErrOutputTooLarge) {
		t.Fatalf("got %v, want ErrOutputTooLarge", err)
	}
}

func TestOpenVPNLZOCompatibilityRejectsUnboundedInputOverrun(t *testing.T) {
	input := bytes.NewReader(make([]byte, 65536))
	_, err := lzo.Decompress1X(input, 0, 0)
	if !errors.Is(err, lzo.ErrInputTooLarge) {
		t.Fatalf("got %v, want ErrInputTooLarge", err)
	}
}

func TestOpenVPNLZOCompatibilityReadsOnlyDeclaredInput(t *testing.T) {
	stream := openVPNLZOCompatibilityFixture(1)
	reader := bytes.NewReader(append(append([]byte(nil), stream...), 0xAA))
	if _, err := lzo.Decompress1X(reader, len(stream), 0); err != nil {
		t.Fatal(err)
	}
	if reader.Len() != 1 {
		t.Fatalf("left %d bytes unread, want 1", reader.Len())
	}
}

func TestOpenVPNLZOCompatibilityRejectsShortInput(t *testing.T) {
	_, err := lzo.Decompress1X(bytes.NewReader([]byte{0x16, 'h'}), 3, 0)
	if !errors.Is(err, io.ErrUnexpectedEOF) {
		t.Fatalf("got %v, want io.ErrUnexpectedEOF", err)
	}
}
