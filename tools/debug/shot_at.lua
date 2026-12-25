-- Shoot chapter card / eyecatch / status / save screen once settled after warp.lua jumps.
-- Use with --var "SHOT_AT=2500" (relative to boot frame) or multiple comma-separated frames in SHOT_FRAMES.
local frames = {}
if SHOT_FRAMES and SHOT_FRAMES ~= "" then
  for s in SHOT_FRAMES:gmatch("%d+") do frames[tonumber(s)] = true end
elseif SHOT_AT then
  frames[tonumber(SHOT_AT)] = true
else
  frames[2520] = true
end
L.on_frame(function(n)
  if frames[n] then
    L.shot(string.format("f%06d.png", n))
    L.log("SHOT " .. n)
  end
end)
