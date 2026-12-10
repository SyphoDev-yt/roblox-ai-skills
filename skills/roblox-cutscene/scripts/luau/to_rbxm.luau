local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local process = require("@lune/process")
local src, dst = process.args[1], process.args[2]
local insts = roblox.deserializeModel(fs.readFile(src))
fs.writeFile(dst, roblox.serializeModel(insts, false))
print("wrote", dst, #insts)
