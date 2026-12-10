-- config_dump.luau - print a data-only Luau config module as JSON.
--   lune run config_dump.luau <path/to/GameConfig.luau>
-- Used by liveops.py (keys_from) and pace_sim.py, so pacing reads the numbers
-- the game ships rather than a copy that can drift. The module must be pure
-- data (no require, no Instances); luau.load runs it without a Roblox engine.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local serde = require("@lune/serde")

local path = process.args[1]
assert(path, "usage: lune run config_dump.luau <module.luau>")
-- Value types a config may hold (a colour per item, a size) become plain data, so a
-- config that is data plus Color3/Vector3/UDim2 still loads (measured 2026-12-07:
-- Color3.fromRGB at line 24 stopped the dump). Anything else is still an error.
local function rgb(r: number, g: number, b: number)
	return { r = r, g = g, b = b }
end
local env = {
	Color3 = { fromRGB = rgb, new = function(r, g, b)
		return rgb(r * 255, g * 255, b * 255)
	end, fromHex = function(h)
		return { hex = h }
	end },
	Vector3 = { new = function(x, y, z)
		return { x = x, y = y, z = z }
	end },
	Vector2 = { new = function(x, y)
		return { x = x, y = y }
	end },
	UDim2 = { new = function(a, b, c, d)
		return { a, b, c, d }
	end, fromScale = function(a, b)
		return { a, 0, b, 0 }
	end, fromOffset = function(a, b)
		return { 0, a, 0, b }
	end },
	math = math, string = string, table = table, pairs = pairs, ipairs = ipairs,
	tostring = tostring, tonumber = tonumber, setmetatable = setmetatable, type = type, select = select,
}
local cfg = luau.load(fs.readFile(path), { debugName = path, environment = env })()
print(serde.encode("json", cfg, false))
