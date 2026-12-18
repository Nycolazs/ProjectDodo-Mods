-- Natural River Jump v1.0.0
-- Route an unused native A press to the ACNH 3.0.3 vault action and display its prop.

local base = game.base
local function log(message)
    print("[NaturalRiverJump 1.0.0] " .. message)
end

assert(game.version == "3.0.3" and game.api == 2, "Natural River Jump requires ACNH 3.0.3 and Modkit API 2")
assert(mem.string(base + 0x3F928DC, 32) == "mJumpValleyMaxDist_Water"
    and mem.string(base + 0x3FF02C0, 32) == "LogStickJumpDistanceCm"
    and mem.string(base + 0x3FF559B, 32) == "JumpWithPoleCount", "Unrecognized ACNH 3.0.3 main module")

local address = {
    chooseAction = base + 0x2222950,
    firstActionFallback = base + 0x2225670,
    heldTool = base + 0x15F5C40,
    stageChecksToolBlock = base + 0x15E60DC,
    lookBlocksTool = base + 0x15F62FC,
    playerParameters = base + 0x241E98C,
    tryVault = base + 0x239A340,
    tryHop = base + 0x230B8D0,
    landProbe = base + 0x15ED290,
    clearance = base + 0x241FAD0,
    isWaterAt = base + 0x15EBC50,
    groundHeight = base + 0x15E026C,
    prepareVault = base + 0x239AFF4,
    changeState = base + 0x3DBB160,
    enterVaultFlight = base + 0x239C0DC,
    incrementAchievement = base + 0x202944C,
}

local PLAYER_VTABLE = base + 0x497F520
local POLE_COUNTER_NAME = base + 0x3FF559B
local POLE_READY, POLE_CANCEL = 0xB4, 0xB7
local WAIT, MOVE = 5, 12
local BODY, STATE_OWNER, STATE_MACHINE = 0x68, 0x70, 0x278
local CURRENT_STATE, HANDLE = 0x08, 0x230
local POSITION = 0x278
local PRESSED_ACTIONS, ACT = 0xED0, 1
local CONTROLLED_BY, STICK_ENABLED, INPUT_LOCKED, TOOL_BLOCKED = 0x178, 0x12F8, 0x17AC, 0x2264
local WATER_DISTANCE, PARAM_VALUE = 0xDE0, 0xF0
local STOCK_WATER_DISTANCE = 35.0

local dispatching = game.scope()
local tryingUnarmed = game.scope()
local suppressingPoleCount = game.scope()
local pendingVault
local faulted = false

local function isPointer(value)
    return type(value) == "number" and value >= 0x10000 and value < 2 ^ 53 and value % 1 == 0
end

local function isPlayer(player)
    return isPointer(player) and mem.read("u64", player) == PLAYER_VTABLE
end

local function getMachine(player)
    local owner = mem.read("u64", player + STATE_OWNER)
    return if isPointer(owner) then owner + STATE_MACHINE else nil
end

local function getState(machine)
    return mem.read("s32", machine + CURRENT_STATE)
end

-- The normal equipment callback also changes the player's tool slots. Use
-- its ActorMgr request directly so the pole exists only as a model actor.
local POLE_PROFILE, POLE_ITEM = 0xA0, 0x125F
local POLE_ACTOR, POLE_LOOK, BONE_BODY = base + 0x48C1410, base + 0x48C1EE0, base + 0x47FD128
local LOOK, PAYLOAD, PARENT, ACTOR_FLAGS, LOAD_STATE = 0x60, 0x228, 0x234, 0x248, 0x150
local VISIBILITY, ANIM_PLAYER, MODEL = 0x11A0, 0x1138, 0x1150
local ACTOR_MANAGER, PROFILE_TABLE = base + 0x4AB27C0, base + 0x4B969C8
local FIXED_STRING, SAFE_STRING = base + 0x4AB2D88, base + 0x4AB2020
local SPAWN_ACTOR, DELETE_ACTOR, PLAY_PROP = base + 0x6402E0, base + 0x5FB3D0, base + 0x1652FD8
local PLAYER_JUMP, PLAYER_LAND = base + 0x3F826F6, base + 0x3FD0406
local PROP_JUMP, PROP_LAND = base + 0x3FF586A, base + 0x3FA726F
local descriptor, visualPole
local visualsEnabled = false

local function actorManager()
    local global = mem.read("u64", ACTOR_MANAGER)
    return if isPointer(global) then mem.read("u64", global) else nil
end

local function resolveActor(manager, handle)
    if not handle or handle == 0 or handle == 0xFFFFFFFF then return nil end
    local actors = mem.read("u64", manager + 0x1C0)
    if not isPointer(actors) then return nil end
    local index = bit32.rshift(handle, 20)
    if index >= mem.read("u32", actors) then return nil end
    local slots = mem.read("u64", actors + 8)
    if not isPointer(slots) then return nil end
    local actor = mem.read("u64", slots + index * 8)
    if not isPointer(actor) or mem.read("u32", actor + HANDLE) ~= handle
        or bit32.band(mem.read("u32", actor + ACTOR_FLAGS), 2) ~= 0 then return nil end
    return actor
end

local function isVisualActor(actor)
    return descriptor ~= nil and isPointer(actor) and mem.read("u64", actor) == POLE_ACTOR
        and mem.read("u32", actor + 0x15C) == POLE_PROFILE and mem.read("u64", actor + PAYLOAD) == descriptor
end

local function poleLook(actor)
    local look = mem.read("u64", actor + LOOK)
    return if isPointer(look) and mem.read("u64", look) == POLE_LOOK then look else nil
end

local function setVisible(look, visible)
    local flags = mem.read("u32", look + VISIBILITY)
    local updated = bit32.replace(flags, if visible then 1 else 0, 0)
    if updated ~= flags then mem.write("u32", look + VISIBILITY, updated) end
end

local function protectVisual(action, ...)
    local ok, err = pcall(action, ...)
    if not ok and visualsEnabled then
        visualsEnabled = false
        log("pole visual disabled for this session: " .. tostring(err))
    end
    return ok
end

local function removeVisual()
    local pole = visualPole
    if not pole or pole.removing then return end
    pole.ending = true
    local manager = actorManager()
    local actor = if manager == pole.manager then resolveActor(manager, pole.handle) else nil
    if isVisualActor(actor) and mem.read("u32", actor + PARENT) == pole.owner then
        -- A loading actor can be retired using the same native request as a
        -- finished actor. Avoid touching a Look which is still loading.
        local look = if mem.read("u32", actor + LOAD_STATE) == 1 then poleLook(actor) else nil
        if look then pcall(setVisible, look, false) end
        pole.removing = true
        local ok, err = pcall(game.call, DELETE_ACTOR, "v(p)", actor)
        pole.removing = false
        if not ok then error(err, 0) end
    end
    if visualPole == pole then visualPole = nil end
end

local function showVisual(attempt)
    if not visualsEnabled or visualPole then return end
    local manager = actorManager()
    local fixedVtable = mem.read("u64", FIXED_STRING)
    if not isPointer(manager) or not isPointer(fixedVtable)
        or not isPointer(mem.read("u64", PROFILE_TABLE + POLE_PROFILE * 8))
        or resolveActor(manager, attempt.handle) ~= attempt.player then return end

    if not descriptor then
        local storage = mem.alloc(0x20)
        mem.write("u16", storage, POLE_ITEM)
        descriptor = storage
    end

    -- The request itself is copied by ActorMgr. Its payload is retained by
    -- ActorLoad, so that one immutable model descriptor uses mem.alloc.
    local request = mem.temp(0xE0)
    mem.write("u32", request, attempt.handle)
    mem.write("u32", request + 4, POLE_PROFILE)
    for offset = 0, 8, 4 do
        mem.write("f32", request + 8 + offset, mem.read("f32", attempt.body + POSITION + offset))
    end
    mem.write("f32", request + 0x14, 1.0)
    mem.write("u64", request + 0x30, fixedVtable + 0x10)
    mem.write("u64", request + 0x38, request + 0x44)
    mem.write("u32", request + 0x40, 0x80)
    mem.write("u32", request + 0xC8, 7)
    mem.write("u64", request + 0xD0, descriptor)

    local handle = game.call(SPAWN_ACTOR, "u(ppuu)", manager, request, attempt.handle, 1)
    if handle == 0 or handle == 0xFFFFFFFF then
        log("pole visual unavailable: native ActorMgr returned no handle")
        return
    end
    visualPole = {manager = manager, handle = handle, owner = attempt.handle, machine = attempt.machine}
end

local function updateVisual()
    local pole = visualPole
    if not pole or pole.removing then return end
    local manager = actorManager()
    local player = if manager == pole.manager then resolveActor(manager, pole.owner) else nil
    if pole.ending or not visualsEnabled or not isPlayer(player) or getMachine(player) ~= pole.machine then
        removeVisual()
        return
    end
    local state = getState(pole.machine)
    if state < POLE_READY or state >= POLE_CANCEL or game.call(address.heldTool, "u(p)", player) ~= 0 then
        removeVisual()
        return
    end

    if visualPole ~= pole or pole.ending then return end
    local actor = resolveActor(manager, pole.handle)
    if not isVisualActor(actor) or mem.read("u32", actor + PARENT) ~= pole.owner then
        visualPole = nil
        return
    end
    if mem.read("u32", actor + LOAD_STATE) ~= 1 then return end
    local look = poleLook(actor)
    if not look then return end
    local attachment = mem.read("u64", actor + BODY)
    if not isPointer(attachment) or mem.read("u64", attachment) ~= BONE_BODY
        or mem.read("u16", attachment + 0x340) == 0xFFFF or mem.read("u16", attachment + 0x342) == 0xFFFF
        or not isPointer(mem.read("u64", look + ANIM_PLAYER)) or not isPointer(mem.read("u64", look + MODEL)) then
        setVisible(look, false)
        pole.visible = false
        return
    end
    if pole.clip and pole.playing ~= pole.clip then
        local vtable = mem.read("u64", SAFE_STRING)
        if not isPointer(vtable) then error("missing animation SafeString vtable", 0) end
        local name = mem.temp(0x10)
        mem.write("u64", name, vtable + 0x10)
        mem.write("u64", name + 8, pole.clip)
        local clip = pole.clip
        local played = game.call(PLAY_PROP, "b(ppuuu)", look, name, 10, 0, 0)
        if visualPole ~= pole or pole.ending then return end
        if not played then
            removeVisual()
            return
        end
        pole.playing = clip
    end
    if not pole.visible then
        setVisible(look, true)
        pole.visible = true
    end
end

local function notePropClip(look, name)
    local pole = visualPole
    if not pole or pole.ending or not isPointer(name) then return end
    local animation = mem.read("u64", name + 8)
    if animation ~= PLAYER_JUMP and animation ~= PLAYER_LAND then return end
    local manager = actorManager()
    local player = if manager == pole.manager then resolveActor(manager, pole.owner) else nil
    if isPlayer(player) and getMachine(player) == pole.machine and mem.read("u64", player + LOOK) == look then
        pole.clip = if animation == PLAYER_JUMP then PROP_JUMP else PROP_LAND
    end
end

local function watchVisuals()
    assert(mem.string(PLAYER_JUMP, 32) == "PlayerLongStick"
        and mem.string(PLAYER_LAND, 32) == "PlayerLongStickLand"
        and mem.string(PROP_JUMP, 32) == "ToolLongStick_Jump"
        and mem.string(PROP_LAND, 32) == "ToolLongStick_Land", "unrecognized pole animation addresses")
    game.onUnload(function() protectVisual(removeVisual) end)
    game.onFrame(function()
        if visualPole and not protectVisual(updateVisual) then protectVisual(removeVisual) end
    end)
    game.hook(base + 0x16029BC, "b(ppulu)", function(original, look, name, layer, variant, flags)
        local result = original(look, name, layer, variant, flags)
        if visualPole then protectVisual(notePropClip, look, name) end
        return result
    end)
    -- Runs during ActorLoad, before this pole can render. Unrelated pole
    -- actors have native payloads and keep their original visibility.
    game.hook(base + 0x1646BA0, "v(p)", function(original, actor)
        original(actor)
        if descriptor then
            protectVisual(function()
                if not isVisualActor(actor) then return end
                local look = poleLook(actor)
                if look then setVisible(look, false) end
            end)
        end
    end)
end

local visualsAvailable, visualSetupError = pcall(watchVisuals)
visualsEnabled = visualsAvailable
if not visualsAvailable then log("pole visual unavailable: " .. tostring(visualSetupError)) end

local function context(player, checkPress)
    if not isPlayer(player) or mem.read("u32", player + CONTROLLED_BY) ~= 0
        or mem.read("bool", player + INPUT_LOCKED) or mem.read("bool", player + TOOL_BLOCKED)
        or not mem.read("bool", player + STICK_ENABLED)
        or (checkPress and bit32.band(mem.read("u32", player + PRESSED_ACTIONS), ACT) == 0) then
        return nil
    end
    local body = mem.read("u64", player + BODY)
    local machine = getMachine(player)
    if not isPointer(body) or not machine then return nil end
    local state = getState(machine)
    if state ~= WAIT and state ~= MOVE then return nil end
    if game.call(address.heldTool, "u(p)", player) ~= 0 then return nil end
    return {player = player, body = body, machine = machine, state = state, handle = mem.read("u32", player + HANDLE)}
end

local function waterDistance()
    local params = game.call(address.playerParameters, "p(u)", 1)
    if not isPointer(params) then return nil end
    local field = params + WATER_DISTANCE
    local vtable = mem.read("u64", field)
    if not isPointer(vtable) then return nil end
    local getter = mem.read("u64", vtable + PARAM_VALUE)
    if not isPointer(getter) then return nil end
    local value = game.call(getter, "p(p)", field)
    return if isPointer(value) then mem.read("f32", value) else nil
end

local function register(name, signature, callback, optional)
    local ok, err = pcall(game.hook, address[name], signature, callback)
    if not ok then
        if not optional then error(("hook %s failed: %s"):format(name, tostring(err)), 0) end
        log(("optional hook %s unavailable: %s"):format(name, tostring(err)))
    end
end

-- The only direct guest caller is chooseAction at 0x22233E4. Mark arrival at
-- its native fallback and still let the entire vanilla dispatcher finish.
register("firstActionFallback", "b(p)", function(original, player)
    local attempt = dispatching:get()
    if attempt and attempt.player == player then attempt.reachedFallback = true end
    return original(player)
end)

register("changeState", "v(pi)", function(original, machine, state)
    local attempt = tryingUnarmed:get()
    if attempt and attempt.machine == machine and state == POLE_READY then
        pendingVault = attempt
    elseif pendingVault and pendingVault.machine == machine and (state < POLE_READY or state > POLE_CANCEL) then
        pendingVault = nil
    end
    if visualPole and visualPole.machine == machine and (state < POLE_READY or state >= POLE_CANCEL) then
        protectVisual(removeVisual)
    end
    original(machine, state)
end)

register("incrementAchievement", "v(pup)", function(original, key, amount, owner)
    if suppressingPoleCount:get() and amount == 1 and isPointer(key)
        and mem.read("u64", key + 8) == POLE_COUNTER_NAME then
        return
    end
    original(key, amount, owner)
end)

register("enterVaultFlight", "v(pp)", function(original, player, request)
    local attempt = pendingVault
    if not attempt or attempt.player ~= player then
        original(player, request)
        return
    end
    pendingVault = nil
    if isPlayer(player) and mem.read("u32", player + HANDLE) == attempt.handle
        and getMachine(player) == attempt.machine and request == player + 0x18E0
        and game.call(address.heldTool, "u(p)", player) == 0 then
        suppressingPoleCount:with(true, original, player, request)
        return
    end
    original(player, request)
end)

local function executeAction(attempt)
    local player = attempt.player
    local after = context(player, false)
    if not after or after.body ~= attempt.body or after.machine ~= attempt.machine
        or after.state ~= attempt.state or after.handle ~= attempt.handle then
        return false
    end
    if game.call(address.stageChecksToolBlock, "b()") and game.call(address.lookBlocksTool, "b(p)", player) then
        return false
    end
    local limit = waterDistance()
    if limit ~= STOCK_WATER_DISTANCE then
        log(("A declined. Active water limit=%s. Disable integrated River Jump and other water overrides."):format(tostring(limit)))
        return false
    end
    local accepted = tryingUnarmed:with(attempt, game.call, address.tryVault, "b(pb)", player, false)
    local state = getState(attempt.machine)
    if not accepted and pendingVault == attempt then pendingVault = nil end
    if accepted and state == POLE_READY and pendingVault == attempt then protectVisual(showVisual, attempt) end
    return accepted
end

register("chooseAction", "b(p)", function(original, player)
    if faulted or dispatching:get() or tryingUnarmed:get() then return original(player) end
    local ok, attempt = pcall(context, player, true)
    if not ok or not attempt then return original(player) end
    local handled = dispatching:with(attempt, original, player)
    if handled then return true end
    if not attempt.reachedFallback then return false end
    local success, accepted = pcall(executeAction, attempt)
    if success then return accepted end
    faulted = true
    log("unarmed A disabled for this session: " .. tostring(accepted))
    return handled
end)

-- Keep the optional native hook registrations with transparent forwarding.
local function forwardOriginal(original, ...)
    return original(...)
end

register("tryHop", "i(pbb)", forwardOriginal, true)
register("landProbe", "u(pppp)", forwardOriginal, true)
register("clearance", "b(pp)", forwardOriginal, true)
register("isWaterAt", "b(pf)", forwardOriginal, true)
register("groundHeight", "f(ppuf)", forwardOriginal, true)
register("prepareVault", "b(ppb)", forwardOriginal, true)
register("tryVault", "b(pb)", forwardOriginal, true)

log(("initialized game=%s api=%s poleVisual=%s. Integrated River Jump must be disabled."):format(
    tostring(game.version), tostring(game.api), tostring(visualsEnabled)))
