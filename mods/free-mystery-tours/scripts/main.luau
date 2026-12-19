-- Free Mystery Tours
-- Travel to mystery islands without Nook Miles Tickets.

local acnh = require("@acnh")

local TICKET_ID = 5851

local settings = game.settings({
    {
        "enabled",
        true,
        name = "Free Mystery Tours",
        info = "Travel without Nook Miles Tickets"
    },
    {
        "debug",
        false,
        name = "Debug logging"
    }
})

local function log(message)
    if settings.debug then
        print("[FreeMysteryTours] " .. message)
    end
end

-- Bypass ticket requirement
acnh.queries.HasTargetItem.ask:replace(function(original, event, ...)
    if settings.enabled and event:get("ItemUniqueId") == TICKET_ID then
        log("Ticket check bypassed")
        return 0
    end

    return original(event, ...)
end)

-- Prevent ticket consumption
acnh.actions.DeleteTargetItem.run:replace(function(original, event, ...)
    if settings.enabled and event:get("ItemUniqueId") == TICKET_ID then
        log("Ticket consumption skipped")
        return
    end

    return original(event, ...)
end)

print("[FreeMysteryTours] Loaded")
