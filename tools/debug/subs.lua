-- A shot of every subtitle, a little after it appears, and a log line when it appears and leaves:
--   try_warp.py 13 --rom build/megaseed_en.cue --lua tools/debug/subs.lua
-- SubVars of asm/subs.asm: +00 running, +04 voice, +08 its start, +0C cue, +14 visible, +1C movie.
local VARS, CLOCK = 0x800D1050, 0x800A0250     -- VARS: SUB_START in tools/insert.py
local mem = PCSX.getMemPtr()
local function peek32(a)
  local p = bit.band(a, 0x1FFFFF)
  return mem[p] + mem[p + 1] * 0x100 + mem[p + 2] * 0x10000 + mem[p + 3] * 0x1000000
end
local function text(p)
  p = bit.band(p, 0x1FFFFF) + 6     -- times, row, x
  local s = ""
  while mem[p] ~= 0 and #s < 200 do
    if mem[p] == 10 then s = s .. " / "; p = p + 3 else s = s .. string.char(mem[p]); p = p + 1 end
  end
  return s
end
local shown, since = 0, 0
L.on_frame(function(n)
  local cue = peek32(VARS + 0x14) == 1 and peek32(VARS + 0x0C) or 0
  if cue ~= shown then
    if cue ~= 0 then
      L.log(string.format("SUB %d voice %X movie %d t %d: %s", n, peek32(VARS + 4), peek32(VARS + 0x1C),
        peek32(CLOCK) - peek32(VARS + 8), text(cue)))
    else
      L.log("SUBOFF " .. n)
    end
    shown, since = cue, n
  elseif cue ~= 0 and n == since + 20 then
    L.shot(string.format("f%06d.png", n))    -- sheet.py only takes such names
  end
end)
