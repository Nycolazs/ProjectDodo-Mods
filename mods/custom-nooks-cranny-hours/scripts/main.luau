-- Configure Nook's Cranny's opening and closing times, including overnight hours.
local name = "Custom Nook's Cranny Hours"
assert(game.version == "3.0.3" and game.api == 2, name .. " requires ACNH 3.0.3 and Modkit API 2")

local acnh = require("@acnh")
local types = acnh.types
local base = game.base

-- Both Rcm callbacks pass GameClock::now to the shared shop-hours predicate.
-- Only change that predicate while one of these callers is on the stack.
local closingDialogue = 0x2064E38
local shopkeeperUpdate = 0x2065190
local shopHours = 0x27B425C

local function verify(offset, first, second)
    assert(mem.read("u32", base + offset) == first and mem.read("u32", base + offset + 4) == second,
        ("%s found unexpected code at main+0x%X"):format(name, offset))
end

verify(closingDialogue, 0xD10143FF, 0xA9027BFD)
verify(shopkeeperUpdate, 0xD10303FF, 0xA9087BFD)
verify(shopHours, 0xD10143FF, 0xA9017BFD)
verify(0xFAFCA8, 0xD10143FF, 0xA9027BFD)
verify(0x3C4CD40, 0xD10603FF, 0xA9137BFD)
assert(mem.read("u32", base + 0x407FB5A) == 0x01160800
    and mem.string(base + 0x3FE5493, 32) == "SNPC_rcm_00_Close", name .. " found an unknown game build")

local times = {}
local minutes = {}
for minute = 0, 1439 do
    local text = ("%02d:%02d"):format(math.floor(minute / 60), minute % 60)
    times[minute + 1] = text
    minutes[text] = minute
end

local settings = game.settings({
    { "enabled", true, name = "Enabled", info = "Use custom hours for Nook's Cranny." },
    { "opening_time", "08:00", name = "Opening time", options = times },
    { "closing_time", "22:00", name = "Closing time", options = times },
    { "always_open", false, name = "Open 24/7", info = "Keep the shop open all day." },
})

local function openAt(hour, minute)
    if settings.always_open then
        return true
    end
    local opens = minutes[settings.opening_time]
    local closes = minutes[settings.closing_time]
    local now = hour * 60 + minute
    if opens <= closes then
        return now >= opens and now < closes
    end
    return now >= opens or now < closes
end

local function openNow()
    local clock = types.GameClock.instance()
    if clock then
        local now = clock.now
        return openAt(now.hour, now.minute)
    end
    return nil
end

-- The native event encodes "during business hours" as case 0.
acnh.queries.IsDuringBusinessHours.ask:replace(function(original, event, place)
    if settings.enabled and event:get("Type") == "Market" then
        local open = openNow()
        if open ~= nil then
            return if open then 0 else 1
        end
    end
    return original(event, place)
end)

local closingCheck = game.scope()
for _, offset in { closingDialogue, shopkeeperUpdate } do
    game.hook(base + offset, "v(p)", function(original, manager)
        if settings.enabled then
            local stage = acnh.stage()
            if stage == "IdrMarket01" or stage == "IdrMarket02" then
                return closingCheck:with(true, original, manager)
            end
        end
        return original(manager)
    end)
end

game.hook(base + shopHours, "b(ppp)", function(original, context, current, day)
    if settings.enabled and closingCheck:get() then
        local hour = mem.read("u8", current + 4)
        local minute = mem.read("u8", current + 5)
        return openAt(hour, minute)
    end
    return original(context, current, day)
end)

local hoursLabels = { ["111"] = true, ["111_00_01"] = true, ["111_00_02"] = true }

-- Retain the localized shop name and color tags, then replace the hours line.
-- MSBT's control runs can contain embedded NUL or line-feed code units.
local function replaceHours(buffer)
    local text, capacity = buffer.text, buffer.capacity
    if not text or capacity <= 0 then
        return
    end
    local address = text._address
    local index = 0
    while index < capacity do
        local unit = mem.read("u16", address + index * 2)
        if unit == 0 then
            return
        elseif unit == 10 then
            local hours = if settings.always_open then "24/7" else settings.opening_time .. " - " .. settings.closing_time
            local remaining = capacity - index - 1
            if #hours < remaining then
                mem.setutf16(address + (index + 1) * 2, remaining, hours)
            end
            return
        elseif unit == 14 then
            if index + 3 >= capacity then
                return
            end
            local length = mem.read("u16", address + (index + 3) * 2)
            index += 4 + math.floor(length / 2)
        else
            index += 1
        end
    end
end

types.UIMgr.findMessage:after(function(buffer, bank, label, found)
    if found and settings.enabled and bank:text() == "SYS_Door" and hoursLabels[label:text()] then
        replaceHours(buffer)
    end
    return found
end)

print("[" .. name .. "] Loaded for ACNH 3.0.3.")
