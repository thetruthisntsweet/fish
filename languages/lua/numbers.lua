-- Fills the numbers of a text in from the files they were saved in (LG19; docs/numbers.md).
--
--     pandoc paper.md --lua-filter languages/lua/numbers.lua -M numbers=paper-numbers.txt -o paper.docx
--
-- A number is a name in double braces, {{ban_e3}}. The list that `numbers` points to says once for
-- each name where it is. One line, four parts:
--
--     ban_e3: misses.json | game=E and limit=3 and anyone=false | cost_banned.2 | fraction 100
--     name:   file        | which row                     | which field   | how to write it
--
-- If anything is missing, every problem is named and nothing is built. At the end it lists the
-- numbers that were typed by hand.

local problems, names, order, files = {}, {}, {}, {}
local null = pandoc.json.null

local function problem(...)
  problems[#problems + 1] = string.format(...)
end

local function trim(text)
  return (text:gsub("^%s+", ""):gsub("%s+$", ""))
end

local function split(text, mark)
  local parts, at = {}, 1
  while true do
    local from, to = text:find(mark, at, true)
    parts[#parts + 1] = trim(text:sub(at, (from or 0) - 1))
    if not from then return parts end
    at = to + 1
  end
end

local function contents(path)
  local file = io.open(path, "r")
  if not file then return nil end
  local text = file:read("a")
  file:close()
  return text
end

---------------------------------------------------------------- finding a number

-- A results file, read once. A file may hold its rows under a key: "choice-gain.json rows".
local function results(folder, what)
  if files[what] == nil then
    local file, key = what:match("^(%S+)%s*(%S*)$")
    local text = file and contents(pandoc.path.join({ folder, file }))
    local good, found = pcall(pandoc.json.decode, text or "", false)
    if not text then
      files[what] = { fault = "there is no file " .. (file or what) }
    elseif not good or found == nil then
      files[what] = { fault = file .. " is not JSON" }
    elseif key ~= "" and (type(found) ~= "table" or found[key] == nil) then
      files[what] = { fault = file .. " has no " .. key }
    else
      files[what] = { rows = key == "" and found or found[key] }
    end
  end
  return files[what]
end

-- "cost_banned.2" is the second entry of cost_banned.
local function field(value, path)
  if path == "" then return value end
  for step in path:gmatch("[^.]+") do
    if type(value) ~= "table" then return nil end
    local at = math.tointeger(tonumber(step))
    value = value[step] == nil and at and value[at] or value[step]
  end
  return value
end

local function matches(row, wanted)
  for _, want in ipairs(wanted) do
    local got = field(row, want.field)
    local same = tostring(got) == want.value
    if type(got) == "number" then same = got == tonumber(want.value) end
    if got == nil or not same then return false end
  end
  return true
end

local function find(entry, folder)
  local file = results(folder, entry.file)
  if file.fault then return nil, file.fault end
  local row = file.rows
  if #entry.row > 0 then
    local fitting = {}
    for _, one in ipairs(type(row) == "table" and row or {}) do
      if matches(one, entry.row) then fitting[#fitting + 1] = one end
    end
    if #fitting ~= 1 then
      return nil, string.format("%d rows of %s fit, and one should", #fitting, entry.file)
    end
    row = fitting[1]
  end
  local value = field(row, entry.field)
  if value == nil or value == null then
    return nil, string.format("%s has no %s there", entry.file, entry.field)
  end
  if type(value) == "table" or type(value) == "boolean" then
    return nil, string.format("%s in %s is not one number", entry.field, entry.file)
  end
  return value
end

---------------------------------------------------------------- writing it

local function commas(digits)
  local sign, whole, rest = digits:match("^(%-?)(%d+)(.*)$")
  whole = whole:reverse():gsub("(%d%d%d)", "%1,"):reverse():gsub("^,", "")
  return sign .. whole .. rest
end

-- How many decimals a number has as it was saved.
local function saved_decimals(value)
  for places = 0, 17 do
    if tonumber(string.format("%." .. places .. "f", value)) == value then return places end
  end
  return 99
end

local function decimals(value, places, exact)
  local has = saved_decimals(value)
  if not exact and has < places then
    return nil, string.format("%d decimals are asked for and the file has %d", places, has)
  end
  local text = string.format("%." .. places .. "f", value)
  if not text:find("[1-9]") then text = text:gsub("^%-", "") end
  return commas(text)
end

-- The one fraction with a bottom number up to `most` that the saved number can be. Two such fractions
-- are at least 1 / most^2 apart, so the file needs enough digits to tell them apart.
local function fraction(value, most)
  if type(value) == "string" then
    return value:match("^%-?%d+/%d+$") or value:match("^%-?%d+$"), "it is not a fraction"
  end
  local near_enough = math.max(0.51 * 10.0 ^ -saved_decimals(value), 1e-9)
  if value ~= math.floor(value) and 2 * near_enough >= 1 / most ^ 2 then
    return nil, string.format("the file has too few digits for a fraction with %d", most)
  end
  for bottom = 1, most do
    local top = math.floor(value * bottom + 0.5)
    if math.abs(value - top / bottom) < near_enough then
      return bottom == 1 and tostring(top) or top .. "/" .. bottom
    end
  end
  return nil, string.format("it is no fraction with a bottom number up to %d", most)
end

local function written(value, how)
  local first, second = how:match("^(%S*)%s*(.-)$")
  if first == "fraction" then return fraction(value, tonumber(second) or 1000) end
  if first == "text" then return tostring(value) end
  if type(value) ~= "number" then return nil, "it is text in the file: say fraction or text" end
  if first == "whole" then
    if value ~= math.floor(value) then return nil, "it is not a whole number" end
    return commas(string.format("%.0f", value))
  end
  local places, kind = tonumber(first), second:match("^%a+")
  local exact = second:find("exact") ~= nil
  if places and (kind == "decimal" or kind == "decimals") then
    return decimals(value, places, exact)
  end
  if places and kind == "percent" then
    -- a percentage has two decimals fewer than the share it is made of
    if not exact and saved_decimals(value) < places + 2 then
      return nil, string.format("the file has too few decimals for a percentage with %d", places)
    end
    return decimals(value * 100, places, true) .. "%"
  end
  return nil, string.format("'%s' is no way to write a number", how)
end

---------------------------------------------------------------- the list

local function read_list(path)
  local text = contents(path)
  if not text then
    problem("there is no list %s", path)
    return
  end
  local folder = pandoc.path.directory(path)
  local count = 0
  for line in (text .. "\n"):gmatch("(.-)\n") do
    count = count + 1
    line = trim(line:gsub("^%s*#.*", ""))
    local name, rest = line:match("^([%w_]+):%s*(.*)$")
    local parts = rest and split(rest, "|") or {}
    if name == "folder" and #parts == 1 then
      folder = pandoc.path.join({ folder, parts[1] })
    elseif name and #parts == 4 then
      local entry = { file = parts[1], row = {}, field = parts[3], how = parts[4] }
      for _, want in ipairs(parts[2] == "" and {} or split(parts[2], " and ")) do
        local left, right = want:match("^([^=]+)=(.*)$")
        if left then
          entry.row[#entry.row + 1] = { field = trim(left), value = trim(right) }
        else
          problem("line %d of the list: '%s' should be field=value", count, want)
        end
      end
      if names[name] then problem("line %d of the list: %s is there twice", count, name) end
      names[name], order[#order + 1] = entry, name
      local value, why = find(entry, folder)
      if value ~= nil then entry.shown, why = written(value, entry.how) end
      if not entry.shown then problem("%s: %s", name, why) end
    elseif line ~= "" then
      problem("line %d of the list cannot be read: %s", count, line)
    end
  end
end

---------------------------------------------------------------- the text

local typed, unknown = {}, {}

-- Fills in one piece of text, and gives back what of it was typed by hand.
local function fill(text, dash)
  local by_hand = {}
  local at = 1
  local out = {}
  while true do
    local from, to, name = text:find("{{%s*([%w_]+)%s*}}", at)
    local before = text:sub(at, (from or 0) - 1)
    out[#out + 1], by_hand[#by_hand + 1] = before, before
    if not from then break end
    local entry = names[name]
    if entry then
      entry.used = true
      out[#out + 1] = (entry.shown or ""):gsub("^%-", dash)
    elseif not unknown[name] then
      unknown[name] = true
      problem("{{%s}} is in the text and not in the list", name)
    end
    at = to + 1
  end
  return table.concat(out), table.concat(by_hand, " ")
end

local function near(inlines, at)
  local words = pandoc.Inlines({})
  for i = math.max(1, at - 6), math.min(#inlines, at + 6) do words:insert(inlines[i]) end
  return trim(pandoc.utils.stringify(words))
end

local text = {
  Inlines = function(inlines)
    local found = {}
    for i, one in ipairs(inlines) do
      if one.t == "Str" or one.t == "Math" then
        -- a real minus sign in the text, and a plain one in a formula, which draws its own
        local new, by_hand = fill(one.text, one.t == "Str" and "\u{2212}" or "-")
        if one.t == "Str" and (new:find("{{", 1, true) or new:find("}}", 1, true)) then
          problem("double braces that are not a name: %s", near(inlines, i))
        end
        one.text = new
        if by_hand:find("%d") then found[#found + 1] = i end
      end
    end
    for _, i in ipairs(found) do typed[#typed + 1] = near(inlines, i) end
    return inlines
  end,
}

function Pandoc(doc)
  local list = doc.meta.numbers and pandoc.utils.stringify(doc.meta.numbers)
  if not list then
    problem("say where the list is, with -M numbers=FILE or numbers: FILE at the top of the text")
  else
    read_list(list)
  end
  doc = doc:walk(text)
  doc.meta.numbers = nil
  if #problems > 0 then
    error("\n" .. table.concat(problems, "\n") .. "\nnothing was built\n", 0)
  end
  local unused = {}
  for _, name in ipairs(order) do
    if not names[name].used then unused[#unused + 1] = name end
  end
  local say = function(...) io.stderr:write(string.format(...), "\n") end
  say("%d of the list's %d numbers are in the text", #order - #unused, #order)
  if #unused > 0 then say("never used: %s", table.concat(unused, ", ")) end
  if #typed > 0 then
    say("typed by hand: %d", #typed)
    for _, where in ipairs(typed) do say("  %s", where) end
  end
  return doc
end
