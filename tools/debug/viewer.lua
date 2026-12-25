-- String viewer: draw any list of strings in the game's own dialogue box, one shot per page. Run it through
-- tools/debug/view.py, which writes CHUNKS and SHOTS_NAMES and warps to an event script first.
-- Needs emu.py --debugger. Each draw call the script makes (opcode 02) is given the next chunk instead of its own
-- line: a chunk is many strings in one, each cleared first and ending in a wait, so every wait is one page.
local ffi = require("ffi")
local DRAW_STRING, AFTER_DRAW = 0x80058320, 0x80066DA0 -- the interpreter's opcode 02 (docs/re/text.md)
local WAIT_BUTTON = 0x800571E8 -- control codes 03/04: the box is complete
local WINDOW = 0x800A0098
local SCRATCH = 0x8000D100 -- kernel RAM the game does not use (CHUNKS stay under view.py's CHUNK_BYTES)
local mem = PCSX.getMemPtr()

local function phys(a) return bit.band(a, 0x1FFFFF) end
local function addr(x) return tonumber(ffi.cast("uint32_t", x)) end

local chunk, page, waitingAt, window = 0, 0, nil, nil

-- IN_WINDOW: the event script's "open window" (opcode 27) opens this window of the game's table instead
if IN_WINDOW then
  L.on_exec(0x80057CFC, function()
    local r = PCSX.getRegisters().GPR.n
    if addr(r.ra) == 0x80067098 then r.a0 = IN_WINDOW end
  end)
end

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
  L.log("CHUNK " .. chunk .. " frame " .. L.frame)
end)

L.on_exec(WAIT_BUTTON, function()
  if chunk > 0 and page < #NAMES then
    page = page + 1
    waitingAt = L.frame
    L.log("PAGE " .. page .. " " .. NAMES[page] .. " frame " .. L.frame)
  end
end)

L.on_frame(function(n)
  if not waitingAt then return end
  local age = n - waitingAt
  if age == 8 then L.shot(string.format("v%05d.png", page)) end
  -- press again every 30 frames: the game now and then drops a press
  if age % 30 == 8 then L.press("-", 1); L.press("circle", 4); L.press("-", 8) end
  if age == 24 and page >= #NAMES then L.log("VIEWED " .. page); L.stop() end
end)
