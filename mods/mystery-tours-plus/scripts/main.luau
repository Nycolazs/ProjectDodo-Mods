-- Bodo bietet kostenlose Überraschungstouren und eine Inselauswahl für ein Meilenticket an.

local PREFIX = "[BodoMysteryTours] "
local FIND_MESSAGE = 0x3C4CD40
local BUILD_OPTIONS = 0x1A9CD50
local SELECT_ISLAND = 0x1B5B380
local TICKET_ID = 5851
local LANGUAGE_EU_DE = 8 -- EUde in game::System's language-code table.
local SEVEN_OPTION_KIND = 23 -- Native choice builder kind with seven rows.
local BANK = "TalkSNpc/dod/SP_dod_AirPort"
local LOOKUP_FILE = "SP_dod_AirPort"
local MENU_ID = BANK .. ":036"
local FIRST_ID = BANK .. ":031_02"
local SECOND_ID = BANK .. ":031_01"

local TICKET_MENU_CHECKS = { Event39 = true, Event74 = true, Event144 = true, Event251 = true, Event289 = true }

if game.version ~= "3.0.3" or game.api ~= 2 then
    print(PREFIX .. "Benötigt ACNH 3.0.3 und Modkit API 2 (Project Dodo 0.13.0).")
    return
end

-- Function entry instructions from the 3.0.3 main module. Check these before installing any hooks.
for offset, words in {
    [FIND_MESSAGE] = { 0xD10603FF, 0xA9137BFD },
    [BUILD_OPTIONS] = { 0xD10643FF, 0xA9137BFD },
    [SELECT_ISLAND] = { 0xD102C3FF, 0xA9057BFD },
    [0x590DF0] = { 0xA9BE7BFD, 0xF9000BF3 },
    [0x590E30] = { 0xA9BE7BFD, 0xF9000BF3 },
} do
    if mem.read("u32", game.base + offset) ~= words[1] or mem.read("u32", game.base + offset + 4) ~= words[2] then
        print(PREFIX .. `Unerwartetes Spielbinary bei main+{string.format("%X", offset)}.`)
        return
    end
end

local acnh = require("@acnh")
local types = acnh.types
local flow = require("./airport_flow")
local words = require("./tour_text")
local language = acnh.address("game::System::getLanguageImpl")
local settings = game.settings({
    { "enabled", true, name = "Bodos Inseltouren" },
    { "debug", false, name = "Debug-Ausgaben" },
})

local function log(message)
    if settings.debug then
        print(PREFIX .. message)
    end
end

local function isAirport(place)
    return place ~= nil and place.flow:text() == flow.name
end

local ENTRANCE_TEXT = {
    ["005_02"] = { "005_02", "offer" },
    ["006_01"] = { "006_01_b", "tour" },
    ["006_04"] = { "006_04_b", "tour" },
    ["035"] = { "035", "intro" },
    ["035_01"] = { "035_01", "ready" },
    ["1302_04"] = { "1302_04_c", "tour" },
    ["1302_06"] = { "1302_06_c", "tour" },
}
local PAGE_START = { 1, 6, 10, 14, 19 }
local OPTION_LABELS = { "036_a", "036_b", "036_c", "036_d", "036_e", "036_f", "036_g" }
local entranceText
local ride
local rewrittenAction
local selecting = game.scope()

local function locale()
    return if game.call(language, "u()") == LANGUAGE_EU_DE then "de" else "en"
end

local function closeMenu()
    flow.restore()
    ride, entranceText, rewrittenAction = nil, nil, nil
end

local function show(mode, prompt, labels, edges)
    ride.mode = mode
    ride.text = { ["036"] = prompt }
    for i, label in labels do
        ride.text[OPTION_LABELS[i]] = label
    end
    flow.route(edges)
    log(prompt)
end

local function mainMenu()
    local t = ride.words
    ride.target = nil
    show("main", t.main, { t.random, t.choose, t.cancel }, { flow.confirm, flow.second, flow.cancel })
end

local function missingTicket()
    local t = ride.words
    ride.target, ride.ticketOk = nil, false
    show("missingTicket", t.missing, { t.random, t.back, t.cancel }, { flow.confirm, flow.second, flow.cancel })
end

local function hasTicket(player)
    -- HasTargetItem also reads these pocket slots. Its original query runs again at the actual departure decision.
    for slot = 0, types.Pockets.capacity(player) - 1 do
        local item = types.Pockets.item(player, slot)
        if item and item.UniqueID == TICKET_ID then
            return true
        end
    end
    return false
end

local function showPage(page)
    local t, lastPage = ride.words, #PAGE_START - 1
    local labels, edges, picks = {}, {}, {}
    ride.page, ride.picks, ride.target = page, picks, nil
    for i = PAGE_START[page], PAGE_START[page + 1] - 1 do
        local island = words.islands[i]
        table.insert(labels, island[ride.locale])
        table.insert(picks, { island = island })
    end
    if page > 1 then
        table.insert(labels, t.back)
        table.insert(picks, { page = page - 1 })
    end
    if page < lastPage then
        table.insert(labels, t.next)
        table.insert(picks, { page = page + 1 })
    end
    for i = 1, #picks do
        edges[i] = flow.pick(i)
    end
    table.insert(labels, t.cancel)
    table.insert(edges, flow.cancel)
    show("list", string.format(t.page, page, lastPage), labels, edges)
end

local function advance(id, pick)
    local t = ride.words
    if ride.mode == "main" then
        if hasTicket(ride.player) then
            showPage(1)
        else
            missingTicket()
        end
    elseif ride.mode == "list" then
        local action = ride.picks[pick]
        if action and action.island then
            local island = action.island
            ride.target, ride.ticketOk = island.id, false
            local prompt = island[ride.locale] .. "\n" .. island[ride.locale .. "Info"] .. "\n" .. t.price
            show("confirm", prompt, { t.depart, t.back, t.cancel }, { flow.checkTicket, flow.first, flow.cancel })
        elseif action then
            showPage(action.page)
        end
    elseif ride.mode == "missingTicket" then
        mainMenu()
    elseif id == FIRST_ID then
        showPage(ride.page)
    else
        -- Only a failed HasTargetItem can reach Event14 from the paid confirmation.
        missingTicket()
    end
end

local function useMenuMessage(original, event, ...)
    local old = event:get("MessageID")
    event:set("MessageID", MENU_ID)
    local ok, result = pcall(original, event, ...)
    event:set("MessageID", old)
    if not ok then
        error(result, 0)
    end
    return result
end

flow.install(log)

-- Expand the answer list while keeping the original 036 cancellation metadata.
game.hook(game.base + BUILD_OPTIONS, "v(pupp)", function(original, choices, kind, bank, data)
    if ride and ride.mode == "list" and types.SafeString(bank):text() == LOOKUP_FILE
        and mem.read("s32", data + 4) == 36 then
        kind = SEVEN_OPTION_KIND
    end
    return original(choices, kind, bank, data)
end)

-- Talk body and option labels reach this lookup as a WideBuffer and two SafeStrings.
game.hook(game.base + FIND_MESSAGE, "b(ppp)", function(original, buffer, bank, label)
    local text
    if ride or entranceText then
        local file = types.SafeString(bank):text()
        if file == LOOKUP_FILE then
            local id = types.SafeString(label):text()
            text = ride and ride.text[id] or entranceText and entranceText[id]
        end
    end
    if text then
        local output = types.WideBuffer(buffer)
        local units = utf8.len(text)
        if output.text and units and units < output.capacity then
            mem.setutf16(output.text._address, output.capacity, text)
            return true
        end
    end
    return original(buffer, bank, label)
end)

acnh.actions.OpenMessageWindow.start:replace(function(original, event, place)
    if not isAirport(place) then
        entranceText = nil
        return original(event, place)
    end
    local id = event:get("MessageID")
    local talk = event.event
    local node = place.entry:text()
    local label = string.match(id or "", ":([^:]+)$")
    entranceText = if settings.enabled and flow.available() and string.sub(id or "", 1, #BANK + 1) == BANK .. ":"
        then ENTRANCE_TEXT[label] else nil
    if entranceText then
        entranceText = { [entranceText[1]] = words[locale()][entranceText[2]] }
    end
    local pick = tonumber(string.match(node, "^BodoTourPick([1-6])$"))
    if node == "Event56" and id == BANK .. ":039" then
        closeMenu()
    elseif node == "Event123" and id == MENU_ID then
        closeMenu()
        if settings.enabled and flow.available() and talk then
            local lang = locale()
            ride = { player = talk.player, owner = talk._address, locale = lang, words = words[lang] }
            mainMenu()
        end
    elseif ride and talk and ride.owner == talk._address
        and (node == "Event20" and id == FIRST_ID or (node == "Event14" or pick) and id == SECOND_ID) then
        advance(id, pick)
        rewrittenAction = event._address
        return useMenuMessage(original, event, place)
    end
    return original(event, place)
end)

-- The native action can parse MessageID again during update while it waits for the talk window.
acnh.actions.OpenMessageWindow.update:replace(function(original, event)
    if rewrittenAction == event._address then
        local id = event:get("MessageID")
        if id == FIRST_ID or id == SECOND_ID then
            return useMenuMessage(original, event)
        end
    end
    return original(event)
end)

acnh.actions.OpenMessageWindow.stop:before(function(event)
    if rewrittenAction == event._address then
        rewrittenAction = nil
    end
end)

acnh.queries.HasTargetItem.ask:replace(function(original, event, place)
    if not isAirport(place) or event:get("ItemUniqueId") ~= TICKET_ID or event:get("NeedNum") ~= 1 then
        return original(event, place)
    end
    local node = place.entry:text()
    if ride and ride.mode == "confirm" and node == "Event21" then
        local current = ride
        current.ticketOk = original(event, place) == 0
        log(if current.ticketOk then "Ticket vor Abreise im Gepäck" else "Ticket vor Abreise fehlt")
        return if current.ticketOk then 0 else 1
    end
    if settings.enabled and flow.available() and TICKET_MENU_CHECKS[node] then
        log("Menüzugang für kostenlose Touren geöffnet")
        return 0
    end
    return original(event, place)
end)

acnh.actions.DeleteTargetItem.run:replace(function(original, event, place)
    if not ride or not isAirport(place) or place.entry:text() ~= "Event13"
        or event:get("ItemUniqueId") ~= TICKET_ID or event:get("DeleteNum") ~= 1 then
        return original(event, place)
    end
    if ride.mode == "confirm" and ride.ticketOk and not ride.spent then
        ride.spent = true
        original(event, place)
        log("Ein Meilenticket für die bestätigte Abreise eingelöst")
    elseif ride.mode ~= "confirm" then
        log("Kein Ticketverbrauch für die Zufallstour")
    end
end)

game.hook(game.base + SELECT_ISLAND, "u(p)", function(original, selector)
    local result = original(selector)
    local target = selecting:get()
    if target ~= nil then
        log(`Insel {target} statt {result} ausgewählt`)
        return target
    end
    return result
end)

acnh.actions.SelectMysteryTour.run:replace(function(original, event, place)
    if event:get("TourSelectType") ~= 0 or not ride or not isAirport(place) or place.entry:text() ~= "Event100" then
        return original(event, place)
    end
    local target = if ride.spent then ride.target else nil
    closeMenu()
    if target ~= nil then
        return selecting:with(target, original, event, place)
    end
    return original(event, place)
end)

print(PREFIX .. "Geladen")
