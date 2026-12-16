# Vendored: `pygame_sdl3gpu`

This directory is a byte-identical copy of `pygame_sdl3gpu/` from the author's own
**pygame-ce-sdl3gpu-sandbox** (MIT, see `LICENSE`, copied from that repository's root).

- Source archive: `pygame-ce-sdl3gpu-sandbox-main.zip`
  (sha256 `76d8a383b195ac9b19cbfba4503073dee618ad3165f34e149dabcde5b165b040`),
  archived from commit `f85fc365a9d3f1febb1419550015734ec9ba4068` (the zip's comment)
- Qualified there at revision `e90f5f3`: Windows 11 / AMD64 / Vulkan and macOS arm64 / Metal.

The showcase uses it for the device lifecycle (backend probe, persistent device,
resource ledger, idempotent close). The bridge's own offscreen RGBA8 target and
transfer buffer are still created by it but are unused: the showcase renders into
its own B8G8R8A8 target. Every extension the
showcase needs (read-only compute bindings, vertex-pulled sprites, HDR targets,
samplers, bloom) lives in `showcase/galaxy_sandbox/gpu.py`; **nothing here is edited**.
`tests/test_showcase_assets.py::test_vendored_bridge_is_byte_identical_to_its_record`
checks these files against the hashes below.

## SHA-256 of the vendored files

```
9f5e5230e56ec0cdf458735923688a5141fc917addf7ad19e736533e7e9af63d *./LICENSE
b0852293d257ef284bf03b0e0b13cc7276625acfa0bcabdab652d1e015391c89 *./__init__.py
eabdeaad07d7b94b61aeba1994158923b5611c978310ce054ffd7723839ce9ef *./capabilities.py
c2fd8d991578001a956812d64c8ca09308b663d316848ff03b34c8ccd64a493d *./compute.py
e9bd037a94291170b928b7bebb063fe87495564fc724dde0e0aa1951bc4ad05b *./device.py
2c270d681781893e18afcd6a2232ec535a955c36c912293aba237b9bf11e145e *./errors.py
16e006511c51560cbadfe9ceddd50debc69794aeaac9be0f5774228ecc6579cc *./lifecycle.py
9ec405cdab3848f0ac8d88419083139a6210b92e20e9cc248d62d2844db823d9 *./offscreen.py
52f2844936de44cc5f16cd5af24f5bdd1e6ea31a8519f8ceb8c14a755e5a0f5c *./resources.py
bbe15041e3783d356822e7a86e28a8a49b93a7c7c5338138ee81b343853d81e3 *./shaders.py
dc12e6ec38ba76449bc885167539221afe21e8b3b1f10b5e65abc14d8a4d5246 *./shaders/PROVENANCE.md
56fa1293415bab48682bb34edd2a5d9f1918ce5b1a37af693900606fec982419 *./shaders/accretion_disk.msl
d485279ae7e916a4af591efde5551fcfc3d77d66fb56aaf9669c0236302d6e94 *./shaders/accretion_disk.spv
3d09001d9ecd1b76a077974d19cc843a210d0e509a9de6f1889fbc15c69c6260 *./shaders/fullscreen_triangle.msl
adcc1db1b3dea5d3e0a75f9a851ffd6dc336b38dfb99e1c5728c327cdd24d8dc *./shaders/fullscreen_triangle.spv
6f5a924c418d0dfde687609c3b4b3418e970629c681d2cddcf305ae563730dfb *./shaders/orbit.comp
6807c200ffcb52b0254712176fbb17562bc1f8014aad62fe2f3d72c45d9c690a *./shaders/orbit.msl
153c328dbf309e2dfd51e6d861f5c7ad50f8d9141a5c7c9234ba5b00fe8bbe85 *./shaders/orbit_vulkan.comp
225be48c5708268d720466f2ca994d8a76c9754c71dc2c9a5531f7040b77f81b *./shaders/orbit_vulkan.json
cab3b64a1f6d914732a76f0edc75b3d3b276a6595112b7b1434e7772278ee3fc *./shaders/orbit_vulkan.spv
405642df3f7bbe2d1ff04e1f9554a0470076775ea0132fc50d829b9b426ad335 *./shaders/planet_surface.msl
a8ee43feeeb412878fac9a45482b03deb37ff5456ee4775b0f935eecb1190e39 *./shaders/planet_surface.spv
640e45b4291722d701a9d30c94bb526e89b6da7311105aed6cf04aa5ea638449 *./shaders/wave.comp
7e18b70669cb8e561232f356144b8d7005f22945813f61b8358d00deeac14e4e *./shaders/wave.msl
e1b6a9ef8c015fac9a41252150bb5a16eb49f7ea0b9492873dbcc0c7c9678ac5 *./shaders/wave_vulkan.comp
e8b71802a3bafdbcdfb9be9ca69fa3153bf20f70c8402c7aba179c6ee22fc9cb *./shaders/wave_vulkan.json
bb8730c46c2224b0e49a79283052c4f9b69f616587faebd296275a4d7bd1b889 *./shaders/wave_vulkan.spv
```
