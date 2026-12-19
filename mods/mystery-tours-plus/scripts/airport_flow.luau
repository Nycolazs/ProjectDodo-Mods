local flow = {}

flow.name = "SNPC_dod_01_Airport_NormalSeq"
flow.confirm = 74 -- Mysterytour_Confirm (vanilla free-ticket flag or inventory deletion)
flow.cancel = 28 -- Event56, the normal cancellation message
flow.first = 77 -- Event20, reused to go back from the paid confirmation
flow.second = 76 -- Event14, reached by the second answer on the main menu
flow.checkTicket = 78 -- Event21, reused for the final paid-ticket check

local RELOCATE = 0x590DF0
local UNRELOCATE = 0x590E30
local CHOICE = 26 -- Event30, GeneralTalkChoice3
local ORIGINAL_TICKET_CHECK = 11 -- Event39, HasTargetItem(5851, 1)
local DELETE_TICKET = 75 -- Event13, DeleteTargetItem(5851, 1)
local EVENT_SIZE = 0x28
local EVENT_COUNT = 348
local PICK_COUNT = 6
local EVENT_BYTES = (EVENT_COUNT + PICK_COUNT) * EVENT_SIZE
local PICK_NAME_BYTES = 0x10
local CASES_OFFSET = EVENT_BYTES + PICK_COUNT * PICK_NAME_BYTES

local function writeName(address, name)
    mem.write("u16", address, #name)
    for i = 1, #name do
        mem.write("u8", address + 1 + i, string.byte(name, i))
    end
    mem.write("u8", address + 2 + #name, 0)
end

local free = game.keep("airportListBuffers", {})

function flow.pick(index)
    return EVENT_COUNT + index - 1
end

local function lookup(base)
    if mem.string(base, 8) ~= "BFEVFL" then
        return nil
    end
    local size = mem.read("u32", base + 0x1C)
    local name = mem.read("u32", base + 0x10)
    if size ~= 0xF260 or name + #flow.name >= size or mem.string(base + name, #flow.name + 1) ~= flow.name then
        return nil
    end

    local function contains(at, bytes)
        return at >= base and at + bytes <= base + size
    end
    local charts = mem.read("u64", base + 0x28)
    if not contains(charts, 8) or mem.read("u16", base + 0x20) ~= 1 then
        return nil
    end
    local chart = mem.read("u64", charts)
    if not contains(chart, 0x48) or mem.read("u16", chart + 0x16) ~= EVENT_COUNT
        or mem.read("u16", chart + 0x10) ~= 3 then
        return nil
    end
    local events = mem.read("u64", chart + 0x30)
    if not contains(events, EVENT_COUNT * EVENT_SIZE) then
        return nil
    end

    local function isEvent(index, expectedName, kind)
        local event = events + index * EVENT_SIZE
        local label = mem.read("u64", event)
        return contains(label, #expectedName + 3)
            and mem.string(label + 2, #expectedName + 1) == expectedName
            and mem.read("u8", event + 8) == kind
    end
    if not (isEvent(CHOICE, "Event30", 1) and isEvent(ORIGINAL_TICKET_CHECK, "Event39", 1)
        and isEvent(flow.first, "Event20", 0) and isEvent(flow.second, "Event14", 0)
        and isEvent(flow.checkTicket, "Event21", 1) and isEvent(DELETE_TICKET, "Event13", 0)
        and isEvent(flow.confirm, "Event12", 1) and isEvent(flow.cancel, "Event56", 0)) then
        return nil
    end

    local choice = events + CHOICE * EVENT_SIZE
    local check = events + flow.checkTicket * EVENT_SIZE
    local original = events + ORIGINAL_TICKET_CHECK * EVENT_SIZE
    local first = events + flow.first * EVENT_SIZE
    local second = events + flow.second * EVENT_SIZE
    local choiceCases = mem.read("u64", choice + 0x18)
    local checkCases = mem.read("u64", check + 0x18)
    local ticketParams = mem.read("u64", original + 0x10)
    if not (contains(choiceCases, 24) and contains(checkCases, 16) and contains(ticketParams, 0x18)
        and mem.read("u16", choice + 0xA) == 3 and mem.read("u16", check + 0xA) == 2
        and mem.read("u32", choice + 0xC) == 0x00010001
        and mem.read("u32", original + 0xC) == 0x00040001 and mem.read("u32", check + 0xC) == 0x00030001
        and mem.read("u64", check + 0x10) == 0
        and mem.read("u64", choiceCases) == 74 * 2^32 and mem.read("u64", choiceCases + 8) == 76 * 2^32 + 1
        and mem.read("u64", choiceCases + 16) == 28 * 2^32 + 2
        and mem.read("u64", checkCases) == 81 * 2^32 and mem.read("u64", checkCases + 8) == 80 * 2^32 + 1
        and mem.read("u16", first + 0xA) == 79 and mem.read("u16", second + 0xA) == 77) then
        return nil
    end

    local storage = table.remove(free) or mem.alloc(CASES_OFFSET + 9 * 8)
    mem.copy(storage, events, EVENT_COUNT * EVENT_SIZE)
    for i = 1, PICK_COUNT do
        local event = storage + flow.pick(i) * EVENT_SIZE
        local name = storage + EVENT_BYTES + (i - 1) * PICK_NAME_BYTES
        writeName(name, `BodoTourPick{i}`)
        mem.copy(event, second, EVENT_SIZE)
        mem.write("u64", event, name)
        mem.write("u16", event + 0xA, CHOICE)
    end

    -- Install the added nodes before evfl builds its context.
    mem.write("u64", chart + 0x30, storage)
    mem.write("u16", chart + 0x16, EVENT_COUNT + PICK_COUNT)
    return { storage = storage, chart = chart, events = events, originalCases = checkCases, ticketParams = ticketParams,
        choiceCases = storage + CASES_OFFSET, checkCases = storage + CASES_OFFSET + 7 * 8 }
end

local function restore(resource)
    for _, index in { CHOICE, flow.first, flow.second, flow.checkTicket } do
        local offset = index * EVENT_SIZE
        mem.copy(resource.storage + offset, resource.events + offset, EVENT_SIZE)
    end
end

local resources = game.keep("airportListResources", {})
local route

local function apply(resource, edges)
    local events = resource.storage
    local choice = events + CHOICE * EVENT_SIZE
    local check = events + flow.checkTicket * EVENT_SIZE
    mem.write("u16", events + flow.first * EVENT_SIZE + 0xA, CHOICE)
    mem.write("u16", events + flow.second * EVENT_SIZE + 0xA, CHOICE)
    -- Execute the game's original HasTargetItem query immediately before the vanilla DeleteTargetItem node.
    mem.write("u32", check + 0xC, 0x00040001)
    mem.write("u64", check + 0x10, resource.ticketParams)
    mem.copy(resource.checkCases, resource.originalCases, 16)
    mem.write("u64", check + 0x18, resource.checkCases)
    mem.write("u16", resource.checkCases + 4, DELETE_TICKET)
    mem.write("u16", resource.checkCases + 12, flow.second)
    -- The bound GeneralTalkChoice3 query returns the selected row on seven-option pages too.
    for i, edge in edges do
        local case = resource.choiceCases + (i - 1) * 8
        mem.write("u32", case, i - 1)
        mem.write("u32", case + 4, edge)
    end
    mem.write("u16", choice + 0xA, #edges)
    mem.write("u64", choice + 0x18, resource.choiceCases)
end

function flow.available()
    return next(resources) ~= nil
end

function flow.route(edges)
    route = edges
    for _, resource in resources do
        apply(resource, edges)
    end
end

function flow.restore()
    if route then
        for _, resource in resources do
            restore(resource)
        end
        route = nil
    end
end

function flow.install(log)
    game.hook(game.base + RELOCATE, "p(p)", function(original, file)
        local result = original(file)
        if result ~= 0 and not resources[result] then
            local resource = lookup(result)
            if resource then
                resources[result] = resource
                if route then
                    apply(resource, route)
                end
                log("Flughafen-EventFlow erkannt")
            end
        end
        return result
    end)

    game.hook(game.base + UNRELOCATE, "v(p)", function(original, file)
        local resource = resources[file]
        if resource then
            mem.write("u64", resource.chart + 0x30, resource.events)
            mem.write("u16", resource.chart + 0x16, EVENT_COUNT)
            resources[file] = nil
            table.insert(free, resource.storage)
        end
        return original(file)
    end)

    game.onUnload(flow.restore)
end

return flow
