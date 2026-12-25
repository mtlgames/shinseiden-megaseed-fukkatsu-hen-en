-- Fast text-coverage sweep: feeds every chunk of strings through draw_string (80058320) inside the game's box
-- and logs "TEXT <HEXID>" for each string drawn, without saving PNGs (fast).
-- Needs emu.py --debugger. Generated CHUNKS/IDS lua file sets CHUNKS = {...} and IDS = {...}.
local ffi = require("ffi")
local DRAW_STRING, AFTER_DRAW = 0x80058320, 0x80066DA0
local WAIT_BUTTON = 0x800571E8
local WINDOW = 0x800A0098
local SCRATCH = 0x8000D100
local mem = PCSX.getMemPtr()
local function phys(a) return bit.band(a, 0x1FFFFF) end
local function addr(x) return tonumber(ffi.cast("uint32_t", x)) end

local chunk, idx, waitingAt, window, done = 0, 0, nil, nil, false

L.on_exec(DRAW_STRING, function()
  local r = PCSX.getRegisters().GPR.n
  if addr(r.ra) ~= AFTER_DRAW or chunk >= #CHUNKS then return end
  chunk = chunk + 1
  window = window or mem[phys(WINDOW)]
  mem[phys(WINDOW)] = window
  local p, n = phys(SCRATCH), 0
  for b in CHUNKS[chunk]:gmatch("%x%x") do mem[p + n] = tonumber(b, 16); n = n + 1 end
  mem[p + n] = 0
  r.a0 = ffi.cast("int32_t", SCRATCH)
  L.log("CHUNK " .. chunk .. " bytes " .. n .. " frame " .. L.frame)
end)

L.on_exec(WAIT_BUTTON, function()
  if chunk > 0 and idx < #IDS then
    idx = idx + 1
    waitingAt = L.frame
    L.log("TEXT " .. IDS[idx])
  end
end)

L.on_frame(function(n)
  if done or not waitingAt then return end
  local age = n - waitingAt
  if age % 20 == 4 then
    L.press("-", 1); L.press("circle", 4); L.press("-", 6)
  end
  if idx >= #IDS and age >= 12 then
    done = true
    L.log("COVERED " .. idx)
    L.stop()
  end
end)
