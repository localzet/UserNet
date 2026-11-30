# OpenVPN LZO compatibility shim

This module implements the narrow `github.com/rasky/go-lzo` API used by
the pinned mihomo OpenVPN transport. It is selected by the parent
`core/go.mod` replacement and is not intended as a general compressor.

The original module is classified as GPL-2.0-only by the UserNet source
license audit. This shim avoids linking that implementation and delegates
LZO1X decoding to the MIT-licensed
`github.com/anchore/go-lzo v0.1.1`. The upstream sender path remains
unchanged: UserNet emits OpenVPN's uncompressed `0xFA` framing. This
decoder is used only when a peer sends the legacy `0x66` compressed form.

The compatibility API retains the original `inLen` read bound and
`outLen` allocation-hint semantics, with an additional hard 65,535-byte
input/output cap matching OpenVPN's 16-bit packet framing. The output
buffer grows in bounded steps and malformed/oversized streams fail closed.

The parent module carries the dependency checksums and the complete
third-party license inventory. See `../README.md` for update and review
instructions.
