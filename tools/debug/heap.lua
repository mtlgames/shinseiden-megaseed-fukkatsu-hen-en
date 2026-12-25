-- Free memory in the game's heap (docs/re/engine.md): logs "HEAP free <bytes> largest <bytes> blocks <n> step <flow step>
-- frame <n>" each time the largest free block reaches a new low, and once at the end.
--   emu.py DISC.cue --out D --script tools/debug/heap.lua [--script tools/debug/warp.lua --var "SCENE='s5'"] --frames N
-- With DUMP_AT=<frame> it also logs the raw table then.
local TABLE, ENTRIES = 0x800C44B8, 512 -- {start, bytes, state}; state 2 = free
local mem = PCSX.getMemPtr()
local function peek32(a)
  local p = bit.band(a, 0x1FFFFF)
  return mem[p] + mem[p + 1] * 0x100 + mem[p + 2] * 0x10000 + mem[p + 3] * 0x1000000
end

-- The stack: the bytes from the heap's end to TOP, which the game keeps clear of its heap. Painted once, then each new
-- deepest write is logged as "STACK <bytes used from TOP> frame <n>"; "ROOM" is the size of the whole area.
local TOP, PAINT = 0x801FFF00, 0xA5
local HEAP_START, HEAP_BYTES = 0x800A02A4, 0x800A02B8
local deepest, floor
L.on_frame(function(n)
  if n == 900 then
    local sp = tonumber(require("ffi").cast("uint32_t", PCSX.getRegisters().GPR.n.sp))
    floor = peek32(HEAP_START) + peek32(HEAP_BYTES)
    if sp < TOP - 0x4000 or sp > TOP or floor < 0x801E0000 or floor > sp then
      L.log(string.format("STACK_ERROR sp %08x, heap end %08x", sp, floor))
      return
    end
    L.log("ROOM " .. TOP - floor)
    deepest = sp - 0x800
    for a = floor, deepest - 1 do mem[bit.band(a, 0x1FFFFF)] = PAINT end
    L.log(string.format("STACK %d frame %d", TOP - deepest, n)) -- anything less deep is not told apart
  elseif deepest and n % 60 == 0 then
    for a = floor, deepest - 1 do
      if mem[bit.band(a, 0x1FFFFF)] ~= PAINT then
        deepest = a
        L.log(string.format("STACK %d frame %d", TOP - a, n))
        break
      end
    end
  end
end)

local low
L.on_frame(function(n)
  if n < 900 or n % 4 ~= 0 then return end
  local free, largest, blocks = 0, 0, 0
  for i = 0, ENTRIES - 1 do
    local at = TABLE + 12 * i
    local start, size, state = peek32(at), peek32(at + 4), peek32(at + 8)
    if DUMP_AT and n == DUMP_AT and (start ~= 0 or size ~= 0) then
      L.log(string.format("BLOCK %d %08x %08x %x", i, start, size, state))
    end
    if start >= 0x80000000 then
      blocks = blocks + 1
      if state == 2 then
        free = free + size
        if size > largest then largest = size end
      end
    end
  end
  if blocks > 0 and (not low or largest < low) then
    low = largest
    L.log(string.format("HEAP free %d largest %d blocks %d step %d frame %d", free, largest, blocks, peek32(0x800A0258), n))
  end
end)
