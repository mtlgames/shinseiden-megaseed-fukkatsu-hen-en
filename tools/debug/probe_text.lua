-- Confirms the text path in the emulator (recon, docs/re/text.md). Run with --debugger from a state in a dialogue:
--   emu.py ... --debugger --state-in work/states/jp_dialogue1.sstate --script tools/debug/probe_text.lua
-- Logs each string given to the draw function and each script load; with TEST = {"..."} it draws those strings
-- instead of the next dialogue lines, and it dumps main RAM once at the start.
local ffi = require("ffi")
local DRAW_STRING = 0x80058320
local SCRATCH = 0x8000D000 -- kernel area the game does not use; one line of test text at a time
local mem = PCSX.getMemPtr()

local function u32(a)
  a = bit.band(a, 0x1FFFFF)
  return mem[a] + mem[a + 1] * 0x100 + mem[a + 2] * 0x10000 + mem[a + 3] * 0x1000000
end

local function bytes(a, n)
  local t = {}
  a = bit.band(a, 0x1FFFFF)
  for i = 0, n - 1 do
    if mem[a + i] == 0 then break end
    t[#t + 1] = string.format("%02x", mem[a + i])
  end
  return table.concat(t, " ")
end

local nextTest = 1
L.on_exec(DRAW_STRING, function()
  local r = PCSX.getRegisters().GPR.n
  local a0 = tonumber(ffi.cast("uint32_t", r.a0))
  L.log(string.format("DRAW f%d ptr=%08x ra=%08x window=%d : %s", L.frame, a0,
                      tonumber(ffi.cast("uint32_t", r.ra)), u32(0x800A0098), bytes(a0, 80)))
  if TEST and TEST[nextTest] and mem[bit.band(a0, 0x1FFFFF)] == 1 then
    local s = TEST[nextTest]
    for i = 1, #s do mem[bit.band(SCRATCH, 0x1FFFFF) + i - 1] = s:byte(i) end
    mem[bit.band(SCRATCH, 0x1FFFFF) + #s] = 0
    r.a0 = ffi.cast("int32_t", SCRATCH)
    nextTest = nextTest + 1
  end
end)

L.on_frame(function(f)
  if f ~= 2 then return end
  L.dump_ram("ram.bin")
  L.log(string.format("SCRIPT base=%08x pc=%08x", u32(0x800C66B0), u32(0x800C66B4)))
  L.log(string.format("HEAP base=%08x size=%x handles=%08x", u32(0x800C4430), u32(0x800C4434), u32(0x800C4438)))
end)
