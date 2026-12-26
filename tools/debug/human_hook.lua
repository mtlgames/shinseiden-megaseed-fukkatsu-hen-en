-- Text hook for human QA sessions (skill: humanqa.py --hook): logs every string given to draw_string (80058320).
-- Raw lines, turned into build/strings.tsv keys by tools/debug/human_text.py:
--   EXE <address>            a string of the program (SLPS_009.25)
--   MSB <offset> <bytes>     a string of the loaded event script: offset in the script, its first 48 bytes
local ffi = require("ffi")
local DRAW, SCRIPT_BASE, SCRIPT_SIZE = 0x80058320, 0x800C66B0, 0x800C66B8
local mem = PCSX.getMemPtr()
local seen = {}

local function phys(a) return bit.band(a, 0x1FFFFF) end
local function u16(a) a = phys(a); return mem[a] + mem[a + 1] * 0x100 end
local function u32(a) return u16(a) + u16(a + 2) * 0x10000 end

local function put(line)
  if L.event then L.event(line)
  elseif not seen[line] then seen[line] = true; L.log(line) end
end

L.on_exec(DRAW, function()
  local a = tonumber(ffi.cast("uint32_t", PCSX.getRegisters().GPR.n.a0))
  if a >= 0x8000F800 and a < 0x800D1050 then
    put(string.format("EXE %X", a))
    return
  end
  local off = a - u32(SCRIPT_BASE)
  if off < 0x40 or off >= u16(SCRIPT_SIZE) then return end
  local t, p = {}, phys(a)
  for i = 0, 47 do
    if mem[p + i] == 0 then break end
    t[#t + 1] = string.format("%02x", mem[p + i])
  end
  if #t > 0 then put(string.format("MSB %X %s", off, table.concat(t))) end
end)
