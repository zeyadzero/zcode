-- Z Code Lua debugger core (zdb) — pure Lua, stock debug library, no dependencies.
-- Usage: ZDB_CMD_FD=<r> ZDB_EVT_FD=<w> lua zdb.lua <program> [args...]
-- Line protocol: commands on ZDB_CMD_FD, events/replies on ZDB_EVT_FD.
-- The debugged program keeps its own stdin/stdout/stderr untouched.

local cmd_fd = assert(tonumber(os.getenv("ZDB_CMD_FD")))
local evt_fd = assert(tonumber(os.getenv("ZDB_EVT_FD")))
local cin = assert(io.open("/proc/self/fd/" .. cmd_fd, "r"))
local cout = assert(io.open("/proc/self/fd/" .. evt_fd, "w"))
cout:setvbuf("line")

local prog = arg[1]
local pargs = {}
for i = 2, #arg do pargs[i - 1] = arg[i] end
pargs[0] = prog
arg = pargs

local function esc(s) s = tostring(s); return (s:gsub("\\", "\\\\"):gsub("\n", "\\n"):gsub("\t", "\\t")) end
local function send(s) cout:write(s .. "\n") end

local SELF = (arg and arg[-1]) or "zdb.lua"

local breakpoints = {}        -- [source] -> { [line] = true | cond-string }
local step_mode, step_depth = nil, 0

local function src_of(info)
    local s = info.source or ""
    if s:sub(1, 1) == "@" then s = s:sub(2) end
    return s
end

local function val_str(v)
    local t = type(v)
    if t == "string" then return v end
    if t == "number" or t == "boolean" or t == "nil" then return tostring(v) end
    local ok, s = pcall(tostring, v)
    if not ok then s = t end
    return s
end

-- lvl: stack level of the debuggee frame RELATIVE to inside collect_locals.
local function collect_locals(lvl)
    local t, seen = {}, {}
    local i = 1
    while true do
        local n, v = debug.getlocal(lvl, i)
        if not n then break end
        if n:sub(1, 1) ~= "(" then seen[n] = true; t[#t + 1] = { n, v } end
        i = i + 1
    end
    i = -1
    while true do
        local n, v = debug.getlocal(lvl, i)
        if not n then break end
        t[#t + 1] = { n, v }
        i = i - 1
    end
    local info = debug.getinfo(lvl, "u")
    if info and info.func then
        for j = 1, info.nups or 0 do
            local n, v = debug.getupvalue(info.func, j)
            if n and not seen[n] then t[#t + 1] = { n, v } end
        end
    end
    return t
end

-- lvl: debuggee level relative to inside eval_expr (used for collect_locals lvl+1).
local function eval_expr(lvl, expr)
    local env = {}
    for _, p in ipairs(collect_locals(lvl + 1)) do env[p[1]] = p[2] end
    setmetatable(env, { __index = _G })
    local chunk = load("return " .. expr, "eval", "t", env)
    if not chunk then chunk = load(expr, "eval", "t", env) end
    if not chunk then return nil, "cannot compile: " .. expr end
    local ok, res = pcall(chunk)
    if not ok then return nil, tostring(res) end
    return res, nil
end

local function dump_locals(lvl)
    for _, p in ipairs(collect_locals(lvl + 1)) do
        send("local\t" .. esc(p[1]) .. "\t" .. esc(val_str(p[2])))
    end
    send("end")
end

local function dump_stack(lvl)
    local l = lvl
    while true do
        local info = debug.getinfo(l, "nSl")
        if not info then break end
        local src = src_of(info)
        if not src:find("zdb%.lua") and info.what ~= "C" then
            send("frame\t" .. esc(src) .. "\t" .. tostring(info.currentline or 0)
                .. "\t" .. esc(info.name or info.what or "?"))
        end
        l = l + 1
    end
    send("end")
end

local function set_bp(rest)
    local file, line, cond = rest:match("^(.-)	(%d+)	?(.*)$")
    if not file then send("error\tbad breakpoint") return end
    line = tonumber(line)
    breakpoints[file] = breakpoints[file] or {}
    breakpoints[file][line] = (cond and cond ~= "") and cond or true
    send("ok")
end

-- command loop while stopped; returns "run" to resume execution
local function pause(file, line, reason, d)
    send("stopped\t" .. esc(file) .. "\t" .. line .. "\t" .. reason)
    while true do
        local cmd = cin:read("*l")
        if not cmd then os.exit(0) end
        local op, rest = cmd:match("^(%a+)%s*(.-)%s*$")
        if op == "c" then return
        elseif op == "n" then step_mode, step_depth = "over", d return
        elseif op == "s" then step_mode = "into" return
        elseif op == "r" then step_mode, step_depth = "out", d return
        elseif op == "q" then send("terminated\t0") os.exit(0)
        elseif op == "p" then
            local res, err = eval_expr(4, rest)
            send("result\t" .. esc(err ~= nil and ("error: " .. err) or val_str(res)))
        elseif op == "locals" then dump_locals(4)
        elseif op == "stack" then dump_stack(4)
        elseif op == "b" then set_bp(rest)
        elseif op == "rb" then breakpoints[rest] = nil send("ok")
        end
    end
end

local function hook(ev, line)
    if ev ~= "line" then return end
    local info = debug.getinfo(2, "Sl")
    if not info then return end
    local src = src_of(info)
    if src:find("zdb%.lua") then return end
    local d, l = 0, 2
    while debug.getinfo(l) do d = d + 1 l = l + 1 end
    local stop, reason = false, nil
    local fb = breakpoints[src]
    local cond = fb and fb[info.currentline]
    if cond ~= nil then
        if cond == true then stop, reason = true, "breakpoint"
        else
            local res = eval_expr(4, cond)
            if res then stop, reason = true, "breakpoint" end
        end
    end
    if not stop and step_mode then
        if step_mode == "into" then stop = true
        elseif step_mode == "over" and d <= step_depth then stop = true
        elseif step_mode == "out" and d < step_depth then stop = true
        end
        if stop then step_mode, reason = nil, "step" end
    end
    if stop then pause(src, info.currentline, reason or "breakpoint", d) end
end

-- handshake: wait for breakpoints, then "go"
send("ready")
while true do
    local cmd = cin:read("*l")
    if not cmd then os.exit(0) end
    local op, rest = cmd:match("^(%a+)%s*(.-)%s*$")
    if op == "go" then break
    elseif op == "b" then set_bp(rest)
    elseif op == "rb" then breakpoints[rest] = nil send("ok")
    elseif op == "s" then step_mode = "into"   -- stopOnEntry: stop on first line
    elseif op == "q" then send("terminated\t0") os.exit(0)
    end
end

debug.sethook(hook, "l")
local chunk, cerr = loadfile(prog)
if not chunk then
    send("error\t" .. esc(cerr))
    send("terminated\t1")
    os.exit(1)
end
local ok, res = xpcall(chunk, function(e)
    return tostring(e) .. "\n" .. (debug.traceback("", 2) or "")
end)
debug.sethook()
if not ok then
    send("error " .. esc(res))
    send("terminated\t1")
else
    send("terminated\t0")
end
