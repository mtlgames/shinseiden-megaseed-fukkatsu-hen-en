-- Log every SLPS_009.25 string address passed to draw_string (80058320) for textcover.py.
-- Needs emu.py --debugger. Writes "TEXT <HEXADDR>" once per unique address.
local ffi = require("ffi")
local DRAW = 0x80058320
local seen = {}
L.on_exec(DRAW, function()
  local r = PCSX.getRegisters().GPR.n
  local a = tonumber(ffi.cast("uint32_t", r.a0))
  -- Program strings live in 0x8000F800..0x800D1050 (extended pool included)
  if a >= 0x8000F800 and a < 0x800D1050 and not seen[a] then
    seen[a] = true
    L.log(string.format("TEXT %X", a))
  end
end)
