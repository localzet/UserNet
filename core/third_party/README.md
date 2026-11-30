# Patched Go modules

## sing-tun

`github.com/metacubex/sing-tun v0.4.28`, copied from the module cache, with one
change in `tun_darwin.go`: `flushDNSCache` runs `dscacheutil -flushcache` with
`go ... .Run()` instead of `.Start()`, so the finished child is reaped and the
core no longer keeps a `<defunct>` process per TUN start on macOS. Upstream
(`meta` branch, October 2026) still has the `.Start()` call.

To update: copy the new version from `$(go env GOMODCACHE)/github.com/metacubex/sing-tun@<ver>`,
re-apply the one-line change, bump the comment on the `replace` line in `../go.mod`.

## OpenVPN LZO compatibility shim

The pinned `github.com/metacubex/mihomo v1.19.33` imports the
`github.com/rasky/go-lzo` API only from `transport/openvpn/lzo.go`.
The existing source audit classifies that pinned implementation as
GPL-2.0-only, which is incompatible with this repository's GPL-3.0-only
core. The `go.mod` replacement now resolves that import to
`third_party/go-lzo`, a narrow API-compatible decoder shim.

The shim delegates LZO1X decoding to `github.com/anchore/go-lzo v0.1.1`
(MIT), whose implementation is based on the published Linux LZO stream
format and the MIT-licensed `lzokay` reference. It does not copy or
relicense the GPL implementation. OpenVPN's existing uncompressed
`comp-lzo` framing is unchanged; the shim handles inbound legacy
LZO1X-compressed packets only.

Input and output are capped at the OpenVPN 16-bit packet limit
(65,535 bytes). Output grows in bounded steps; malformed streams and
oversized packets fail closed. `core/openvpn_lzo_compat_test.go`
covers a compressed back-reference, buffer growth, declared input
boundaries and input/output limits.

To update the decoder, review its license and source provenance first,
pin a new version, update both checksum entries in `core/go.sum`,
and rerun the core tests and the UserNet source-license audit.
