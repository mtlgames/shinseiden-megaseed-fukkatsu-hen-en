-- Debug warp: cold boot, New Game at the title, then jump to any step of the game's flow table.
--   emu.py build/megaseed_en.cue --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='s001'" --frames 4000
-- The game runs a list of steps at 80012034 (docs/re/exe.md): the current index is the word at 800A0258. Writing
-- index-1 while the title menu is up makes New Game continue at `index`, with the New Game party.
-- SCENE: "s<index>" (names in tools/debug/scenes.tsv). Options: --var TARGET=N overrides the index; GOD=1, FAST=1
-- are accepted for scene_states.py but not implemented yet.
-- With SCENE_FLAG/SCENE_VAL (from scene_states.py) it logs SCENE_OK / SCENE_FAIL when the check flips.
local STATE = 0x800A0258
local mem = PCSX.getMemPtr()
local function phys(a) return bit.band(a, 0x1FFFFF) end
local function peek(a) return mem[phys(a)] end
local function peek32(a)
  local p = phys(a)
  return mem[p] + mem[p + 1] * 0x100 + mem[p + 2] * 0x10000 + mem[p + 3] * 0x1000000
end
local function poke32(a, v)
  local p = phys(a)
  for i = 0, 3 do mem[p + i] = bit.band(bit.rshift(v, 8 * i), 0xFF) end
end

-- "b<battle>_<from>": a battle. Its map and units come from the event scripts before it, so warp to the first of
-- those (`from`), press circle through their dialogue, and end a little after step `battle` begins.
-- "m_<menu>_b<battle>_<from>": the same battle, then the buttons that open one of its menus.
local MENUS = {
  conditions = { "triangle" }, status = { "square" }, endturn = { "start" }, options = { "select" },
  command = { "circle" }, attack = { "circle", "down", "circle" }, textspeed = { "select", "circle" },
  voice = { "select", "down", "circle" }, cursor = { "select", "down", "down", "circle" },
  transform = { "circle", "down", "down", "circle" },
  terrain = { "circle", "down", "circle", "circle" }, -- aiming an attack shows the terrain box
  toofar = { "circle", "circle", "right", "right", "right", "right", "right", "right", "right", "circle" }, -- a popup
  enemyturn = { "start", "circle" },
  save = { "select", "down", "down", "down", "circle" },
}
local battle, from, menu
if SCENE and SCENE ~= "" then
  battle, from = SCENE:match("^b(%d+)_(%d+)$")
  if not battle then
    menu, battle, from = SCENE:match("^m_(%a+)_b(%d+)_(%d+)$")
    if menu and not MENUS[menu] then error("warp.lua: no menu " .. menu) end
  end
end
battle, from = tonumber(battle), tonumber(from)
local target = TARGET or from or (SCENE and SCENE ~= "" and tonumber((SCENE:match("^s(%d+)"))))
local proof = battle or target
local arrived
if SCENE and SCENE ~= "" and not target then error("warp.lua: no scene " .. tostring(SCENE)) end

if target then
  -- Cold boot to the title, open its menu, New Game.
  L.press("-", 2000); L.press("start", 6); L.press("-", 200)
  L.press("down", 6); L.press("-", 45); L.press("down", 6)
  -- idle past POKE_AT, so --mash can't press New Game before the jump is written
  L.press("-", 90)
end

local POKE_AT = 2350
local MARK = 0x8000D000
-- no SCENE (scene_states.py --sav-cases): only the flag check
local warped, last, current, reached = target == nil, nil, nil, false
L.on_frame(function(n)
  if target and not warped and n >= POKE_AT then
    -- the title step is index 0; anything else means the route is off
    if peek32(STATE) ~= 0 then L.fail("warp.lua: not at the title at frame " .. n) return end
    poke32(STATE, target - 1)
    -- New Game plays its movies before the next step (and they can't be skipped): NOP the two calls. They have not
    -- run yet, so the recompiler sees the change.
    for _, call in ipairs({ 0x800438EC, 0x8004390C }) do
      if peek32(call) ~= 0x0C01745F then L.fail(string.format("warp.lua: no movie call at %08x", call)) return end
      poke32(call, 0)
    end
    L.press("circle", 6)
    warped = true
    L.log("WARP " .. SCENE .. " frame " .. n)
  end
  if warped then
    local step = peek32(STATE)
    if step ~= current then L.log("STEP " .. step .. " frame " .. n); current = step end
    -- the proof for scene_states.py: a short step is over by the last frame, so keep a mark in unused kernel RAM
    if step == proof then reached = true end
    if reached then mem[phys(MARK)] = proof % 256 end
    if battle then
      if step == battle then
        arrived = arrived or n
        local age = n - arrived
        if not menu then
          if age == 900 then L.stop() end
        elseif age == 900 then
          L.press("circle", 6) -- close the victory conditions
        else
          local key = MENUS[menu][(age - 900) / 240]
          if key then L.press(key, 6) end
          if age == 900 + 240 * #MENUS[menu] + 150 then L.stop() end
        end
      elseif not arrived and n % 24 == 0 and L.route_done() then
        L.press("circle", 4)
      end
    end
  end
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
