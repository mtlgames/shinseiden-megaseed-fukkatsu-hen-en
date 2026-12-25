-- With warp.lua on a save-screen step (s8 is the first): confirm slot 1, so the game itself writes a save to the
-- run's memcard1.mcd. tools/debug/save.py edits that card.
--   emu.py DISC --out work/qa/save --script tools/debug/warp.lua --script tools/debug/make_save.lua \
--          --var "SCENE='s8'" --frames 5400 --sheet --shot-every 200
local n0 = 3600
local presses = { [n0] = "circle", [n0 + 200] = "up", [n0 + 260] = "circle" } -- slot 1, the box defaults to No
L.on_frame(function(n)
  if presses[n] then
    L.press(presses[n], 6)
    L.log("PRESS " .. presses[n] .. " frame " .. n)
  end
end)
